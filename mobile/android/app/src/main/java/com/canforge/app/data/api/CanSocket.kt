/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.data.api

import com.canforge.app.data.CanForgeJson
import com.canforge.app.data.EcuStatus
import com.canforge.app.data.Frame
import com.canforge.app.data.Statistics
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.channels.BufferOverflow
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import kotlin.math.pow

/** Lifecycle of the WebSocket connection. */
enum class ConnectionState { DISCONNECTED, CONNECTING, CONNECTED }

/** Events emitted by [CanSocket], one per supported server message. */
sealed interface CanEvent {

    /** Batch of live frames (channel `frames`, batched roughly every 100 ms). */
    data class FramesBatch(val frames: List<Frame>) : CanEvent

    /** Live statistics snapshot (channel `statistics`, pushed every second). */
    data class StatisticsUpdate(val stats: Statistics) : CanEvent

    /** Live ECU status list (channel `ecu_status`, pushed every second). */
    data class EcuStatusUpdate(val ecus: List<EcuStatus>) : CanEvent

    /** Server lifecycle status (channel `status`). */
    data class ServerStatus(
        val connected: Boolean,
        val engineMode: String,
        val simulationRunning: Boolean
    ) : CanEvent

    /** Reply to a client-initiated ping. */
    data object Pong : CanEvent
}

/** Payload of the `status` channel. */
@Serializable
internal data class WsStatus(
    val connected: Boolean = false,
    @SerialName("engine_mode") val engineMode: String = "",
    @SerialName("simulation_running") val simulationRunning: Boolean = false
)

/** Client → server subscribe message. */
@Serializable
internal data class SubscribeMessage(
    val type: String = "subscribe",
    val channels: List<String> = listOf("frames", "statistics", "ecu_status")
)

/** Client → server ping message. */
@Serializable
internal data class PingMessage(val type: String = "ping")

/** Client → server unsubscribe message. */
@Serializable
internal data class UnsubscribeMessage(
    val type: String = "unsubscribe",
    val channels: List<String>
)

/**
 * Parses a single server → client WebSocket text message.
 *
 * Returns `null` for messages that are not part of the contract or that are
 * malformed — a bad payload must never take the whole live feed down, so it
 * is deliberately dropped instead of propagated as an exception.
 */
internal fun parseServerMessage(json: Json, text: String): CanEvent? {
    return try {
        parseServerMessageOrThrow(json, text)
    } catch (e: SerializationException) {
        null
    } catch (e: IllegalArgumentException) {
        null
    }
}

private fun parseServerMessageOrThrow(json: Json, text: String): CanEvent? {
    val root = json.parseToJsonElement(text).jsonObject
    val data = root["data"]
    return when (root["channel"]?.jsonPrimitive?.contentOrNull) {
        "frames" -> data?.let {
            CanEvent.FramesBatch(json.decodeFromJsonElement(ListSerializer(Frame.serializer()), it))
        }
        "statistics" -> data?.let {
            CanEvent.StatisticsUpdate(json.decodeFromJsonElement(Statistics.serializer(), it))
        }
        "ecu_status" -> data?.let {
            CanEvent.EcuStatusUpdate(json.decodeFromJsonElement(ListSerializer(EcuStatus.serializer()), it))
        }
        "status" -> data?.let {
            val status = json.decodeFromJsonElement(WsStatus.serializer(), it)
            CanEvent.ServerStatus(
                connected = status.connected,
                engineMode = status.engineMode,
                simulationRunning = status.simulationRunning
            )
        }
        else -> when (root["type"]?.jsonPrimitive?.contentOrNull) {
            "pong" -> CanEvent.Pong
            else -> null
        }
    }
}

/** Converts a REST base URL into the matching WebSocket endpoint URL. */
internal fun toWebSocketUrl(baseUrl: String): String {
    val trimmed = baseUrl.trim().trimEnd('/')
    val withScheme = when {
        trimmed.startsWith("ws://", ignoreCase = true) ||
            trimmed.startsWith("wss://", ignoreCase = true) -> trimmed
        trimmed.startsWith("https://", ignoreCase = true) ->
            "wss://" + trimmed.substringAfter("://")
        else -> "ws://" + trimmed.substringAfter("://")
    }
    return "$withScheme/ws"
}

/** Reconnect delay strategy. */
interface Backoff {
    /** Delay before reconnect attempt [attempt] (0-based). */
    fun delayMs(attempt: Int): Long
}

/** Exponential backoff: 1s, 2s, 4s, … capped at [maxMs]. */
class ExponentialBackoff(
    private val baseMs: Long = 1_000L,
    private val factor: Double = 2.0,
    private val maxMs: Long = 30_000L
) : Backoff {
    override fun delayMs(attempt: Int): Long {
        if (attempt <= 0) return baseMs
        val value = baseMs * factor.pow(attempt)
        return value.toLong().coerceAtMost(maxMs)
    }
}

/**
 * OkHttp WebSocket client for `ws://<host>/ws`.
 *
 * Subscribes to `frames`, `statistics` and `ecu_status` on connect, emits
 * parsed [CanEvent]s on [events], tracks [ConnectionState] and reconnects
 * with exponential backoff until [close] is called.
 */
class CanSocket(
    baseUrl: String,
    private val client: OkHttpClient = OkHttpClient(),
    private val json: Json = CanForgeJson,
    private val scope: CoroutineScope = CoroutineScope(SupervisorJob() + Dispatchers.IO),
    private val backoff: Backoff = ExponentialBackoff()
) {
    private val socketUrl: String = toWebSocketUrl(baseUrl)

    private val _events = MutableSharedFlow<CanEvent>(
        extraBufferCapacity = 512,
        onBufferOverflow = BufferOverflow.DROP_OLDEST
    )
    val events: SharedFlow<CanEvent> = _events.asSharedFlow()

    private val _state = MutableStateFlow(ConnectionState.DISCONNECTED)
    val state: StateFlow<ConnectionState> = _state.asStateFlow()

    @Volatile private var closed = false
    @Volatile private var webSocket: WebSocket? = null
    @Volatile private var reconnectAttempt = 0
    private var reconnectJob: Job? = null
    private var pingJob: Job? = null

    private val listener = object : WebSocketListener() {

        override fun onOpen(ws: WebSocket, response: Response) {
            reconnectAttempt = 0
            reconnectJob?.cancel()
            _state.value = ConnectionState.CONNECTED
            ws.send(json.encodeToString(SubscribeMessage.serializer(), SubscribeMessage()))
            startPingLoop(ws)
        }

        override fun onMessage(ws: WebSocket, text: String) {
            val event = parseServerMessage(json, text) ?: return
            _events.tryEmit(event)
        }

        override fun onClosed(ws: WebSocket, code: Int, reason: String) {
            handleDisconnect(ws)
        }

        override fun onFailure(ws: WebSocket, t: Throwable, response: Response?) {
            handleDisconnect(ws)
        }
    }

    /** Opens the connection (no-op when already connecting/connected). */
    fun connect() {
        if (closed) return
        synchronized(this) {
            val current = _state.value
            if (current == ConnectionState.CONNECTED || current == ConnectionState.CONNECTING) return
            _state.value = ConnectionState.CONNECTING
            val request = Request.Builder().url(socketUrl).build()
            webSocket = client.newWebSocket(request, listener)
        }
    }

    /** Sends an application-level ping; the server replies with a pong. */
    fun ping() {
        webSocket?.send(json.encodeToString(PingMessage.serializer(), PingMessage()))
    }

    /** Stops receiving the given live channels (server may still send `status`). */
    fun unsubscribe(channels: List<String> = DEFAULT_CHANNELS) {
        webSocket?.send(
            json.encodeToString(
                UnsubscribeMessage.serializer(),
                UnsubscribeMessage(channels = channels)
            )
        )
    }

    /** Closes permanently. Reconnect attempts stop. */
    fun close() {
        closed = true
        reconnectJob?.cancel()
        pingJob?.cancel()
        webSocket?.close(NORMAL_CLOSE_CODE, "Client closed")
        webSocket = null
        _state.value = ConnectionState.DISCONNECTED
    }

    private fun handleDisconnect(ws: WebSocket) {
        pingJob?.cancel()
        // Ignore callbacks from sockets that were already replaced.
        if (ws !== webSocket) return
        _state.value = ConnectionState.DISCONNECTED
        scheduleReconnect()
    }

    private fun scheduleReconnect() {
        if (closed) return
        if (reconnectJob?.isActive == true) return
        val delayMs = backoff.delayMs(reconnectAttempt)
        reconnectAttempt++
        reconnectJob = scope.launch {
            delay(delayMs)
            connect()
        }
    }

    private fun startPingLoop(ws: WebSocket) {
        pingJob?.cancel()
        pingJob = scope.launch {
            while (isActive) {
                delay(PING_INTERVAL_MS)
                ws.send(json.encodeToString(PingMessage.serializer(), PingMessage()))
            }
        }
    }

    private companion object {
        const val NORMAL_CLOSE_CODE = 1000
        const val PING_INTERVAL_MS = 25_000L
        val DEFAULT_CHANNELS = listOf("frames", "statistics", "ecu_status")
    }
}
