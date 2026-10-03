/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement

/**
 * Shared JSON configuration used by the Retrofit converter and the WebSocket.
 *
 *  - [ignoreUnknownKeys] tolerates fields the backend may add later;
 *  - [encodeDefaults] keeps explicitly-defaulted request fields such as
 *    `"extended": false` in the injected-frame body;
 *  - [explicitNulls] omits null fields so optional request bodies stay minimal
 *    (e.g. `POST /simulation/start` sends `{}` when no preset is chosen);
 *  - [coerceInputValues] falls back to property defaults when the server
 *    transmits `null` for a non-nullable field.
 */
val CanForgeJson: Json = Json {
    ignoreUnknownKeys = true
    isLenient = true
    coerceInputValues = true
    encodeDefaults = true
    explicitNulls = false
}

/** Frame direction on the bus. Wire values are `tx` and `rx`. */
@Serializable
enum class Direction {
    @SerialName("tx") TX,
    @SerialName("rx") RX
}

/** CAN frame error/remote flags. */
@Serializable
data class FrameFlags(
    val rtr: Boolean = false,
    val error: Boolean = false
)

/**
 * A single CAN frame exactly as transmitted by the CANForge backend.
 *
 * `timestamp` is a float (unix epoch, millisecond precision), `data` holds
 * `dlc` byte values (0..255) and `dataHex` is the uppercase, space-separated
 * rendering of the same payload.
 */
@Serializable
data class Frame(
    @SerialName("can_id") val canId: Long,
    @SerialName("can_id_hex") val canIdHex: String = "",
    val extended: Boolean = false,
    val dlc: Int = 0,
    val data: List<Int> = emptyList(),
    @SerialName("data_hex") val dataHex: String = "",
    val timestamp: Double = 0.0,
    val channel: Int = 0,
    val direction: Direction = Direction.TX,
    val flags: FrameFlags = FrameFlags()
)

/** One point of the rolling 1-second statistics history. */
@Serializable
data class HistorySample(
    val t: Double = 0.0,
    val fps: Double = 0.0,
    @SerialName("bytes_per_second") val bytesPerSecond: Double = 0.0
)

/** Live bus statistics snapshot (GET /api/v1/statistics and WS channel). */
@Serializable
data class Statistics(
    @SerialName("total_frames") val totalFrames: Long = 0L,
    @SerialName("frames_per_second") val framesPerSecond: Double = 0.0,
    @SerialName("bytes_per_second") val bytesPerSecond: Double = 0.0,
    @SerialName("bus_utilization_pct") val busUtilizationPct: Double = 0.0,
    @SerialName("error_frames") val errorFrames: Long = 0L,
    @SerialName("active_ecu_count") val activeEcuCount: Int = 0,
    @SerialName("uptime_s") val uptimeS: Double = 0.0,
    @SerialName("per_id_counts") val perIdCounts: Map<String, Long> = emptyMap(),
    val history: List<HistorySample> = emptyList()
)

/** Bus description (GET /api/v1/buses). */
@Serializable
data class BusInfo(
    val name: String = "",
    val bitrate: Long = 0L,
    @SerialName("ecu_count") val ecuCount: Int = 0,
    @SerialName("frame_count") val frameCount: Long = 0L,
    val status: String = ""
)

@Serializable
data class BusesResponse(val buses: List<BusInfo> = emptyList())

/** Periodic message configured on an ECU. */
@Serializable
data class PeriodicMessage(
    @SerialName("can_id") val canId: Long = 0L,
    val dlc: Int = 0,
    @SerialName("period_ms") val periodMs: Long = 0L,
    val pattern: String = ""
)

/** Full ECU description (GET /api/v1/ecus). */
@Serializable
data class EcuInfo(
    val name: String = "",
    val bus: String = "",
    @SerialName("base_can_id") val baseCanId: String = "",
    @SerialName("tx_count") val txCount: Long = 0L,
    @SerialName("rx_count") val rxCount: Long = 0L,
    val status: String = "",
    @SerialName("periodic_messages") val periodicMessages: List<PeriodicMessage> = emptyList()
)

@Serializable
data class EcusResponse(val ecus: List<EcuInfo> = emptyList())

/** Compact ECU status pushed on the `ecu_status` WebSocket channel. */
@Serializable
data class EcuStatus(
    val name: String = "",
    val bus: String = "",
    val status: String = "",
    @SerialName("tx_count") val txCount: Long = 0L,
    @SerialName("rx_count") val rxCount: Long = 0L
)

/** DBC-like signal definition. */
@Serializable
data class SignalDefinition(
    val name: String = "",
    @SerialName("start_bit") val startBit: Int = 0,
    @SerialName("bit_length") val bitLength: Int = 0,
    @SerialName("byte_order") val byteOrder: String = "intel",
    @SerialName("is_signed") val isSigned: Boolean = false,
    val scale: Double = 1.0,
    val offset: Double = 0.0,
    val minimum: Double? = null,
    val maximum: Double? = null,
    val unit: String = ""
)

/** DBC-like message definition. */
@Serializable
data class MessageDefinition(
    @SerialName("can_id") val canId: Long = 0L,
    val name: String = "",
    val length: Int = 8,
    val signals: List<SignalDefinition> = emptyList()
)

/** Bundled signal database (GET /api/v1/signals). */
@Serializable
data class SignalDatabase(
    val namespace: String = "",
    val messages: List<MessageDefinition> = emptyList()
)

@Serializable
data class SignalsResponse(val database: SignalDatabase = SignalDatabase())

/** One decoded signal returned by POST /api/v1/signals/decode. */
@Serializable
data class DecodedSignal(
    val name: String = "",
    @SerialName("raw_value") val rawValue: Double = 0.0,
    @SerialName("physical_value") val physicalValue: Double = 0.0,
    val unit: String = "",
    @SerialName("in_range") val inRange: Boolean = true
)

@Serializable
data class DecodeResponse(
    val message: String = "",
    val signals: List<DecodedSignal> = emptyList()
)

/** Engine descriptor used by /health and /config. */
@Serializable
data class EngineInfo(val mode: String = "")

@Serializable
data class HealthResponse(
    val status: String = "",
    val version: String = "",
    val engine: EngineInfo = EngineInfo(),
    @SerialName("uptime_s") val uptimeS: Double = 0.0
)

/** GET /api/v1/frames response (newest first). */
@Serializable
data class FramesResponse(
    val frames: List<Frame> = emptyList(),
    val total: Long = 0L,
    val returned: Int = 0
)

/** 202 response for POST /api/v1/frames. */
@Serializable
data class InjectFrameResponse(
    val accepted: Boolean = false,
    val frame: Frame? = null
)

/** Session summary attached to the simulation stop response. */
@Serializable
data class SimulationSummary(
    @SerialName("duration_s") val durationS: Double = 0.0,
    @SerialName("total_frames") val totalFrames: Long = 0L,
    @SerialName("avg_frames_per_second") val avgFramesPerSecond: Double = 0.0
)

@Serializable
data class SimulationStartResponse(
    val started: Boolean = false,
    @SerialName("session_id") val sessionId: String = "",
    val preset: String = "",
    @SerialName("engine_mode") val engineMode: String = ""
)

@Serializable
data class SimulationStopResponse(
    val stopped: Boolean = false,
    val summary: SimulationSummary? = null
)

/** Replay start response (POST /api/v1/simulation/replay). */
@Serializable
data class ReplayStartResponse(
    val started: Boolean = false,
    @SerialName("replay_id") val replayId: String = "",
    @SerialName("frame_count") val frameCount: Long = 0L,
    val speed: Double = 1.0
)

/** Replay control response (POST /api/v1/simulation/replay/control). */
@Serializable
data class ReplayStatus(
    val ok: Boolean = false,
    val state: String = ""
)

/** Session record inside GET /api/v1/logs. `started_at` is kept as a raw
 *  element because the contract does not pin down its scalar type. */
@Serializable
data class LogSession(
    @SerialName("session_id") val sessionId: String = "",
    @SerialName("started_at") val startedAt: JsonElement? = null,
    @SerialName("duration_s") val durationS: Double = 0.0,
    @SerialName("total_frames") val totalFrames: Long = 0L
)

@Serializable
data class LogsResponse(
    @SerialName("current_buffer_frames") val currentBufferFrames: Long = 0L,
    val sessions: List<LogSession> = emptyList()
)

@Serializable
data class ExportResponse(
    val format: String = "",
    val filename: String = "",
    val content: String = ""
)

/** Identify payload of POST /api/v1/diagnostics/read (service `identify`). */
@Serializable
data class IdentifyResult(
    @SerialName("ecu_name") val ecuName: String = "",
    @SerialName("part_number") val partNumber: String = "",
    @SerialName("serial_number") val serialNumber: String = "",
    @SerialName("synthetic_vin") val syntheticVin: String = ""
)

/** One diagnostic trouble code (always synthetic, codes start with `CF`). */
@Serializable
data class Dtc(
    val code: String = "",
    val status: String = "",
    val description: String = ""
)

/** Diagnostics read response; the shape depends on the requested service. */
@Serializable
data class DiagnosticsReadResponse(
    val ecu: String = "",
    val service: String = "",
    val result: IdentifyResult? = null,
    val did: String? = null,
    val value: String? = null,
    val unit: String? = null,
    val dtcs: List<Dtc> = emptyList()
)

@Serializable
data class DiagnosticsClearResponse(
    val ecu: String = "",
    val cleared: Int = 0,
    val remaining: Int = 0
)

@Serializable
data class EngineConfig(
    @SerialName("mode_setting") val modeSetting: String = ""
)

@Serializable
data class ConfigDefaults(val preset: String = "")

@Serializable
data class ConfigLimits(
    @SerialName("frame_buffer") val frameBuffer: Int = 0,
    @SerialName("ws_batch_ms") val wsBatchMs: Int = 0
)

/** GET /api/v1/config response. */
@Serializable
data class ConfigResponse(
    val version: String = "",
    val engine: EngineConfig = EngineConfig(),
    val defaults: ConfigDefaults = ConfigDefaults(),
    val limits: ConfigLimits = ConfigLimits()
)
