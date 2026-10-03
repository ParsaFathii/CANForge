/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.data

import com.canforge.app.data.api.ApiService
import com.canforge.app.data.api.CanEvent
import com.canforge.app.data.api.CanSocket
import com.canforge.app.data.api.ConnectionState
import com.canforge.app.data.api.DiagnosticsReadRequest
import com.canforge.app.data.api.DiagnosticsService
import com.canforge.app.data.api.DecodeRequest
import com.canforge.app.data.api.DiagnosticsClearRequest
import com.canforge.app.data.api.InjectFrameRequest
import com.canforge.app.data.api.ReplayAction
import com.canforge.app.data.api.ReplayControlRequest
import com.canforge.app.data.api.ReplayRequest
import com.canforge.app.data.api.ReplaySource
import com.canforge.app.data.api.StartRequest
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.stateIn
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.io.IOException
import java.util.concurrent.TimeUnit

/** Default base URL: Android emulator alias for the host machine loopback. */
const val DEFAULT_BASE_URL = "http://10.0.2.2:8000"

/**
 * Single source of data for the UI layer: REST via Retrofit, live traffic via
 * the WebSocket. All request methods return [Result] so screens can render
 * friendly error states without catching exceptions.
 */
interface CanRepository {

    /** Live stream of parsed WebSocket events. */
    val events: Flow<CanEvent>

    /** Current WebSocket connection state. */
    val connectionState: StateFlow<ConnectionState>

    /** Configured (and persisted) base URL of the backend. */
    val baseUrl: StateFlow<String>

    fun connect()
    fun disconnect()

    /** Validates, persists and switches to a new backend base URL. */
    suspend fun setBaseUrl(url: String)

    suspend fun health(): Result<HealthResponse>

    suspend fun buses(): Result<BusesResponse>

    suspend fun ecus(): Result<List<EcuInfo>>

    suspend fun frames(
        limit: Int = 200,
        canId: Long? = null,
        direction: Direction? = null
    ): Result<FramesResponse>

    suspend fun injectFrame(
        bus: String,
        canId: Long,
        dlc: Int,
        data: List<Int>,
        extended: Boolean,
        direction: Direction
    ): Result<InjectFrameResponse>

    suspend fun signalDatabase(): Result<SignalDatabase>

    suspend fun decode(canId: Long, data: List<Int>): Result<DecodeResponse>

    suspend fun statistics(): Result<Statistics>

    suspend fun logs(): Result<LogsResponse>

    suspend fun exportLogs(format: String, session: String): Result<ExportResponse>

    suspend fun startSimulation(preset: String? = null): Result<SimulationStartResponse>

    suspend fun stopSimulation(): Result<SimulationStopResponse>

    suspend fun replay(source: ReplaySource, speed: Double): Result<ReplayStartResponse>

    suspend fun replayControl(action: ReplayAction, speed: Double?): Result<ReplayStatus>

    suspend fun diagnosticsRead(
        ecu: String,
        service: DiagnosticsService,
        did: String?
    ): Result<DiagnosticsReadResponse>

    suspend fun diagnosticsClear(ecu: String): Result<DiagnosticsClearResponse>

    suspend fun config(): Result<ConfigResponse>
}

/**
 * Runs [block] and captures failures as [Result.failure] while letting
 * [CancellationException] propagate (cancellation is not an error).
 */
internal inline fun <T> safeCall(block: () -> T): Result<T> = try {
    Result.success(block())
} catch (e: CancellationException) {
    throw e
} catch (t: Throwable) {
    Result.failure(t)
}

/** Maps transport/HTTP failures to short, user-presentable messages. */
internal fun Throwable.toUserMessage(): String = when (this) {
    is HttpException -> {
        val detail = runCatching {
            response()?.errorBody()?.string()?.takeIf { it.isNotBlank() }?.let { body ->
                CanForgeJson.parseToJsonElement(body).jsonObject["detail"]
                    ?.jsonPrimitive?.contentOrNull
            }
        }.getOrNull()
        if (detail != null) {
            "Server error (HTTP ${code()}): $detail"
        } else {
            "Server error (HTTP ${code()})"
        }
    }
    is IOException -> "Cannot reach the server — check that the backend is running and the base URL is correct"
    is SerializationException -> "Received a malformed response from the server"
    else -> "Unexpected error: ${message ?: javaClass.simpleName}"
}

/** Persistence for the user-configured base URL. */
interface BaseUrlStore {
    fun load(): String
    fun save(url: String)
}

/** Pure in-memory [BaseUrlStore]; used by tests and platforms without
 *  Android `SharedPreferences` (the app supplies a prefs-backed store). */
class InMemoryBaseUrlStore(initial: String = DEFAULT_BASE_URL) : BaseUrlStore {

    @Volatile private var url: String = initial

    override fun load(): String = url

    override fun save(url: String) {
        this.url = url
    }
}

/** Normalizes user input into `scheme://host[:port]` without trailing slash. */
internal fun normalizeBaseUrl(input: String): String {
    val trimmed = input.trim()
    val withScheme = when {
        trimmed.isEmpty() -> DEFAULT_BASE_URL
        trimmed.startsWith("http://") ||
            trimmed.startsWith("https://") ||
            trimmed.startsWith("ws://") ||
            trimmed.startsWith("wss://") -> trimmed
        else -> "http://$trimmed"
    }
    return withScheme.trimEnd('/')
}

/**
 * Production [CanRepository]: owns one Retrofit API and one [CanSocket] per
 * base URL. When the base URL changes, both are rebuilt and the flows switch
 * over transparently, so already-created ViewModels keep working.
 */
@OptIn(ExperimentalCoroutinesApi::class)
class LiveCanRepository(
    private val store: BaseUrlStore,
    private val json: Json = CanForgeJson,
    private val scope: CoroutineScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
) : CanRepository {

    private val httpClient: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(5, TimeUnit.SECONDS)
        .readTimeout(15, TimeUnit.SECONDS)
        .writeTimeout(15, TimeUnit.SECONDS)
        .pingInterval(20, TimeUnit.SECONDS)
        .build()

    @Volatile
    private var endpoint: Endpoint = buildEndpoint(store.load())

    private val endpointFlow = MutableStateFlow(endpoint)

    private val _baseUrl = MutableStateFlow(store.load())
    override val baseUrl: StateFlow<String> = _baseUrl.asStateFlow()

    override val events: Flow<CanEvent> =
        endpointFlow.flatMapLatest { it.socket.events }

    override val connectionState: StateFlow<ConnectionState> =
        endpointFlow.flatMapLatest { it.socket.state }
            .stateIn(scope, SharingStarted.Eagerly, ConnectionState.DISCONNECTED)

    init {
        endpoint.socket.connect()
    }

    override fun connect() {
        endpoint.socket.connect()
    }

    override fun disconnect() {
        endpoint.socket.close()
    }

    override suspend fun setBaseUrl(url: String) {
        val normalized = normalizeBaseUrl(url)
        val previous = endpoint
        val fresh = buildEndpoint(normalized)
        endpoint = fresh
        endpointFlow.value = fresh
        _baseUrl.value = normalized
        store.save(normalized)
        previous.socket.close()
        fresh.socket.connect()
    }

    private fun buildEndpoint(url: String): Endpoint {
        val normalized = normalizeBaseUrl(url)
        val api: ApiService = Retrofit.Builder()
            .baseUrl("$normalized/")
            .client(httpClient)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(ApiService::class.java)
        val socket = CanSocket(baseUrl = normalized, client = httpClient, json = json, scope = scope)
        return Endpoint(api = api, socket = socket)
    }

    override suspend fun health(): Result<HealthResponse> = safeCall { endpoint.api.health() }

    override suspend fun buses(): Result<BusesResponse> = safeCall { endpoint.api.buses() }

    override suspend fun ecus(): Result<List<EcuInfo>> = safeCall { endpoint.api.ecus().ecus }

    override suspend fun frames(
        limit: Int,
        canId: Long?,
        direction: Direction?
    ): Result<FramesResponse> = safeCall {
        endpoint.api.frames(limit = limit, canId = canId, direction = direction?.name?.lowercase())
    }

    override suspend fun injectFrame(
        bus: String,
        canId: Long,
        dlc: Int,
        data: List<Int>,
        extended: Boolean,
        direction: Direction
    ): Result<InjectFrameResponse> = safeCall {
        endpoint.api.injectFrame(
            InjectFrameRequest(
                bus = bus,
                canId = canId,
                dlc = dlc,
                data = data,
                extended = extended,
                direction = direction
            )
        )
    }

    override suspend fun signalDatabase(): Result<SignalDatabase> =
        safeCall { endpoint.api.signals().database }

    override suspend fun decode(canId: Long, data: List<Int>): Result<DecodeResponse> =
        safeCall { endpoint.api.decode(DecodeRequest(canId = canId, data = data)) }

    override suspend fun statistics(): Result<Statistics> =
        safeCall { endpoint.api.statistics() }

    override suspend fun logs(): Result<LogsResponse> = safeCall { endpoint.api.logs() }

    override suspend fun exportLogs(format: String, session: String): Result<ExportResponse> =
        safeCall { endpoint.api.exportLogs(format = format, session = session) }

    override suspend fun startSimulation(preset: String?): Result<SimulationStartResponse> =
        safeCall { endpoint.api.startSimulation(StartRequest(preset = preset)) }

    override suspend fun stopSimulation(): Result<SimulationStopResponse> =
        safeCall { endpoint.api.stopSimulation() }

    override suspend fun replay(source: ReplaySource, speed: Double): Result<ReplayStartResponse> =
        safeCall { endpoint.api.replay(ReplayRequest(source = source, speed = speed)) }

    override suspend fun replayControl(
        action: ReplayAction,
        speed: Double?
    ): Result<ReplayStatus> = safeCall {
        endpoint.api.replayControl(ReplayControlRequest(action = action, speed = speed))
    }

    override suspend fun diagnosticsRead(
        ecu: String,
        service: DiagnosticsService,
        did: String?
    ): Result<DiagnosticsReadResponse> = safeCall {
        endpoint.api.diagnosticsRead(
            DiagnosticsReadRequest(ecu = ecu, service = service, did = did)
        )
    }

    override suspend fun diagnosticsClear(ecu: String): Result<DiagnosticsClearResponse> =
        safeCall { endpoint.api.diagnosticsClear(DiagnosticsClearRequest(ecu = ecu)) }

    override suspend fun config(): Result<ConfigResponse> = safeCall { endpoint.api.config() }

    /** One (api, socket) pair bound to a single base URL. */
    private data class Endpoint(val api: ApiService, val socket: CanSocket)
}
