/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.data.api

import com.canforge.app.data.BusesResponse
import com.canforge.app.data.ConfigResponse
import com.canforge.app.data.DecodeResponse
import com.canforge.app.data.DiagnosticsClearResponse
import com.canforge.app.data.DiagnosticsReadResponse
import com.canforge.app.data.EcusResponse
import com.canforge.app.data.ExportResponse
import com.canforge.app.data.FramesResponse
import com.canforge.app.data.HealthResponse
import com.canforge.app.data.InjectFrameResponse
import com.canforge.app.data.LogsResponse
import com.canforge.app.data.ReplayStartResponse
import com.canforge.app.data.ReplayStatus
import com.canforge.app.data.SimulationStartResponse
import com.canforge.app.data.SimulationStopResponse
import com.canforge.app.data.Statistics
import com.canforge.app.data.SignalsResponse
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Query

/**
 * Retrofit declaration of every REST endpoint in the CANForge backend
 * contract. Paths are relative so the base URL stays injectable at runtime.
 */
interface ApiService {

    @GET("api/v1/health")
    suspend fun health(): HealthResponse

    @GET("api/v1/buses")
    suspend fun buses(): BusesResponse

    @GET("api/v1/ecus")
    suspend fun ecus(): EcusResponse

    /** Lists frames, newest first. `limit` 1..1000 (default 200). */
    @GET("api/v1/frames")
    suspend fun frames(
        @Query("limit") limit: Int,
        @Query("can_id") canId: Long?,
        @Query("direction") direction: String?
    ): FramesResponse

    @POST("api/v1/frames")
    suspend fun injectFrame(@Body body: InjectFrameRequest): InjectFrameResponse

    @GET("api/v1/signals")
    suspend fun signals(): SignalsResponse

    @POST("api/v1/signals/decode")
    suspend fun decode(@Body body: DecodeRequest): DecodeResponse

    @GET("api/v1/statistics")
    suspend fun statistics(): Statistics

    @GET("api/v1/logs")
    suspend fun logs(): LogsResponse

    @GET("api/v1/logs/export")
    suspend fun exportLogs(
        @Query("format") format: String,
        @Query("session") session: String
    ): ExportResponse

    @POST("api/v1/simulation/start")
    suspend fun startSimulation(@Body body: StartRequest): SimulationStartResponse

    @POST("api/v1/simulation/stop")
    suspend fun stopSimulation(): SimulationStopResponse

    @POST("api/v1/simulation/replay")
    suspend fun replay(@Body body: ReplayRequest): ReplayStartResponse

    @POST("api/v1/simulation/replay/control")
    suspend fun replayControl(@Body body: ReplayControlRequest): ReplayStatus

    @POST("api/v1/diagnostics/read")
    suspend fun diagnosticsRead(@Body body: DiagnosticsReadRequest): DiagnosticsReadResponse

    @POST("api/v1/diagnostics/clear")
    suspend fun diagnosticsClear(@Body body: DiagnosticsClearRequest): DiagnosticsClearResponse

    @GET("api/v1/config")
    suspend fun config(): ConfigResponse
}
