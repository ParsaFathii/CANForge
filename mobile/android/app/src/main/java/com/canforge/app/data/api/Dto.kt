/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.data.api

import com.canforge.app.data.Direction
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** UDS-style services supported by the (simulated) diagnostics endpoint. */
@Serializable
enum class DiagnosticsService {
    @SerialName("identify") IDENTIFY,
    @SerialName("read_data") READ_DATA,
    @SerialName("read_dtc") READ_DTC
}

/** Replay source selector. */
@Serializable
enum class ReplaySource {
    @SerialName("sample") SAMPLE,
    @SerialName("session") SESSION
}

/** Replay control action. */
@Serializable
enum class ReplayAction {
    @SerialName("pause") PAUSE,
    @SerialName("resume") RESUME,
    @SerialName("stop") STOP
}

/** POST /api/v1/simulation/start — an empty body starts the default preset. */
@Serializable
data class StartRequest(val preset: String? = null)

/** POST /api/v1/frames — validates can_id 0..0x1FFFFFFF, dlc 0..8, data==dlc. */
@Serializable
data class InjectFrameRequest(
    val bus: String,
    @SerialName("can_id") val canId: Long,
    val dlc: Int,
    val data: List<Int>,
    val extended: Boolean = false,
    val direction: Direction = Direction.TX
)

/** POST /api/v1/signals/decode — unknown ids produce HTTP 400 `{"detail":…}`. */
@Serializable
data class DecodeRequest(
    @SerialName("can_id") val canId: Long,
    val data: List<Int>
)

/** POST /api/v1/diagnostics/read — [did] is required for READ_DATA. */
@Serializable
data class DiagnosticsReadRequest(
    val ecu: String,
    val service: DiagnosticsService,
    val did: String? = null
)

/** POST /api/v1/diagnostics/clear */
@Serializable
data class DiagnosticsClearRequest(val ecu: String)

/** POST /api/v1/simulation/replay — speed must be within 0.1..10. */
@Serializable
data class ReplayRequest(
    val source: ReplaySource,
    val speed: Double = 1.0
)

/** POST /api/v1/simulation/replay/control — [speed] is optional. */
@Serializable
data class ReplayControlRequest(
    val action: ReplayAction,
    val speed: Double? = null
)
