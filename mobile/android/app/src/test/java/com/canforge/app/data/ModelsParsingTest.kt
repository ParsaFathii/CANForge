/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.data

import com.canforge.app.data.api.ApiService
import com.canforge.app.data.api.DecodeRequest
import com.canforge.app.data.api.DiagnosticsReadRequest
import com.canforge.app.data.api.DiagnosticsService
import com.canforge.app.data.api.InjectFrameRequest
import com.canforge.app.data.api.ReplayAction
import com.canforge.app.data.api.ReplayControlRequest
import com.canforge.app.data.api.StartRequest
import kotlinx.coroutines.runBlocking
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.After
import org.junit.Before
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory

/** Exact frame payload from the shared REST contract. */
private const val FRAME_JSON =
    """{"can_id":256,"can_id_hex":"0x100","extended":false,"dlc":8,""" +
        """"data":[16,39,0,0,0,0,0,0],"data_hex":"10 27 00 00 00 00 00 00",""" +
        """"timestamp":1234567890.123,"channel":0,"direction":"tx",""" +
        """"flags":{"rtr":false,"error":false}}"""

/** Exact statistics payload from the shared REST contract. */
private const val STATS_JSON =
    """{"total_frames":1234,"frames_per_second":98.7,"bytes_per_second":987.0,""" +
        """"bus_utilization_pct":0.16,"error_frames":0,"active_ecu_count":4,""" +
        """"uptime_s":12.5,"per_id_counts":{"0x100":310},""" +
        """"history":[{"t":1.0,"fps":99.1,"bytes_per_second":991.0}]}"""

class ModelsParsingTest {

    @Test
    fun `frame parses full contract payload`() {
        val frame = CanForgeJson.decodeFromString(Frame.serializer(), FRAME_JSON)
        assertEquals(256L, frame.canId)
        assertEquals("0x100", frame.canIdHex)
        assertFalse(frame.extended)
        assertEquals(8, frame.dlc)
        assertEquals(listOf(16, 39, 0, 0, 0, 0, 0, 0), frame.data)
        assertEquals("10 27 00 00 00 00 00 00", frame.dataHex)
        assertEquals(1234567890.123, frame.timestamp, 1e-9)
        assertEquals(0, frame.channel)
        assertEquals(Direction.TX, frame.direction)
        assertFalse(frame.flags.rtr)
        assertFalse(frame.flags.error)
    }

    @Test
    fun `frame tolerates unknown fields`() {
        val json =
            """{"can_id":512,"can_id_hex":"0x200","extended":true,"dlc":2,""" +
                """"data":[1,2],"data_hex":"01 02","timestamp":5.5,"channel":1,""" +
                """"direction":"rx","flags":{"rtr":true,"error":false,"future_flag":7},""" +
                """"future_field":true}"""
        val frame = CanForgeJson.decodeFromString(Frame.serializer(), json)
        assertEquals(512L, frame.canId)
        assertEquals(Direction.RX, frame.direction)
        assertTrue(frame.flags.rtr)
    }

    @Test
    fun `statistics parses contract payload with history and per-id counts`() {
        val stats = CanForgeJson.decodeFromString(Statistics.serializer(), STATS_JSON)
        assertEquals(1234L, stats.totalFrames)
        assertEquals(98.7, stats.framesPerSecond, 1e-9)
        assertEquals(987.0, stats.bytesPerSecond, 1e-9)
        assertEquals(0.16, stats.busUtilizationPct, 1e-9)
        assertEquals(0L, stats.errorFrames)
        assertEquals(4, stats.activeEcuCount)
        assertEquals(12.5, stats.uptimeS, 1e-9)
        assertEquals(mapOf("0x100" to 310L), stats.perIdCounts)
        assertEquals(1, stats.history.size)
        assertEquals(1.0, stats.history[0].t, 1e-9)
        assertEquals(99.1, stats.history[0].fps, 1e-9)
        assertEquals(991.0, stats.history[0].bytesPerSecond, 1e-9)
    }

    @Test
    fun `ecu info parses REST shape with periodic messages`() {
        val json =
            """{"name":"EngineECU","bus":"sim_bus_1","base_can_id":"0x100",""" +
                """"tx_count":10,"rx_count":0,"status":"online",""" +
                """"periodic_messages":[{"can_id":256,"dlc":8,"period_ms":10,""" +
                """"pattern":"rpm_sweep"}]}"""
        val info = CanForgeJson.decodeFromString(EcuInfo.serializer(), json)
        assertEquals("EngineECU", info.name)
        assertEquals("sim_bus_1", info.bus)
        assertEquals("0x100", info.baseCanId)
        assertEquals(10L, info.txCount)
        assertEquals(0L, info.rxCount)
        assertEquals("online", info.status)
        assertEquals(1, info.periodicMessages.size)
        val message = info.periodicMessages[0]
        assertEquals(256L, message.canId)
        assertEquals(8, message.dlc)
        assertEquals(10L, message.periodMs)
        assertEquals("rpm_sweep", message.pattern)
    }

    @Test
    fun `ecu status parses minimal websocket shape`() {
        val json =
            """{"name":"EngineECU","bus":"sim_bus_1","status":"online",""" +
                """"tx_count":10,"rx_count":0}"""
        val status = CanForgeJson.decodeFromString(EcuStatus.serializer(), json)
        assertEquals("EngineECU", status.name)
        assertEquals("sim_bus_1", status.bus)
        assertEquals("online", status.status)
        assertEquals(10L, status.txCount)
        assertEquals(0L, status.rxCount)
    }

    @Test
    fun `dtc parses read_dtc entry`() {
        val json =
            """{"code":"CF101","status":"active",""" +
                """"description":"Simulated: coolant temperature above threshold"}"""
        val dtc = CanForgeJson.decodeFromString(Dtc.serializer(), json)
        assertEquals("CF101", dtc.code)
        assertEquals("active", dtc.status)
        assertTrue(dtc.description.startsWith("Simulated:"))
    }

    @Test
    fun `decode response parses contract payload`() {
        val json =
            """{"message":"EngineStatus","signals":[{"name":"EngineRPM",""" +
                """"raw_value":4000,"physical_value":1000.0,"unit":"rpm",""" +
                """"in_range":true}]}"""
        val decoded = CanForgeJson.decodeFromString(DecodeResponse.serializer(), json)
        assertEquals("EngineStatus", decoded.message)
        assertEquals(1, decoded.signals.size)
        val signal = decoded.signals[0]
        assertEquals("EngineRPM", signal.name)
        assertEquals(4000.0, signal.rawValue, 1e-9)
        assertEquals(1000.0, signal.physicalValue, 1e-9)
        assertEquals("rpm", signal.unit)
        assertTrue(signal.inRange)
    }

    @Test
    fun `health parses engine mode`() {
        val json =
            """{"status":"ok","version":"1.0.0","engine":{"mode":"native"},"uptime_s":12.3}"""
        val health = CanForgeJson.decodeFromString(HealthResponse.serializer(), json)
        assertEquals("ok", health.status)
        assertEquals("1.0.0", health.version)
        assertEquals("native", health.engine.mode)
        assertEquals(12.3, health.uptimeS, 1e-9)
    }

    @Test
    fun `diagnostics responses parse all three service shapes`() {
        val identifyJson =
            """{"ecu":"EngineECU","service":"identify",""" +
                """"result":{"ecu_name":"EngineECU","part_number":"CFG-ENG-01",""" +
                """"serial_number":"CF-SIM-0001","synthetic_vin":"CFSIM2026ENG0001"}}"""
        val identify =
            CanForgeJson.decodeFromString(DiagnosticsReadResponse.serializer(), identifyJson)
        assertEquals("EngineECU", identify.ecu)
        assertEquals("identify", identify.service)
        assertEquals("CFG-ENG-01", identify.result?.partNumber)
        assertEquals("CFSIM2026ENG0001", identify.result?.syntheticVin)

        val readDataJson =
            """{"ecu":"EngineECU","service":"read_data","did":"0xF190",""" +
                """"value":"CFSIM2026ENG0001","unit":""}"""
        val readData =
            CanForgeJson.decodeFromString(DiagnosticsReadResponse.serializer(), readDataJson)
        assertEquals("0xF190", readData.did)
        assertEquals("CFSIM2026ENG0001", readData.value)
        assertEquals("", readData.unit)

        val readDtcJson =
            """{"ecu":"EngineECU","service":"read_dtc",""" +
                """"dtcs":[{"code":"CF101","status":"active",""" +
                """"description":"Simulated: coolant temperature above threshold"}]}"""
        val readDtc =
            CanForgeJson.decodeFromString(DiagnosticsReadResponse.serializer(), readDtcJson)
        assertEquals(1, readDtc.dtcs.size)
        assertEquals("CF101", readDtc.dtcs[0].code)

        val clearJson = """{"ecu":"EngineECU","cleared":2,"remaining":0}"""
        val clear =
            CanForgeJson.decodeFromString(DiagnosticsClearResponse.serializer(), clearJson)
        assertEquals("EngineECU", clear.ecu)
        assertEquals(2, clear.cleared)
        assertEquals(0, clear.remaining)
    }

    @Test
    fun `simulation responses parse contract payloads`() {
        val startJson =
            """{"started":true,"session_id":"6f9619ff-8b86-d011-b42d-00c04fc964ff",""" +
                """"preset":"demo_vehicle","engine_mode":"native"}"""
        val start =
            CanForgeJson.decodeFromString(SimulationStartResponse.serializer(), startJson)
        assertTrue(start.started)
        assertEquals("6f9619ff-8b86-d011-b42d-00c04fc964ff", start.sessionId)
        assertEquals("demo_vehicle", start.preset)
        assertEquals("native", start.engineMode)

        val stopJson =
            """{"stopped":true,"summary":{"duration_s":10.0,"total_frames":987,""" +
                """"avg_frames_per_second":98.7}}"""
        val stop = CanForgeJson.decodeFromString(SimulationStopResponse.serializer(), stopJson)
        assertTrue(stop.stopped)
        assertNotNull(stop.summary)
        assertEquals(987L, stop.summary?.totalFrames)
        assertEquals(98.7, stop.summary?.avgFramesPerSecond ?: 0.0, 1e-9)
    }

    @Test
    fun `request bodies encode exactly per contract`() {
        assertEquals(
            """{"can_id":256,"data":[16,39]}""",
            CanForgeJson.encodeToString(
                DecodeRequest.serializer(),
                DecodeRequest(canId = 256L, data = listOf(16, 39))
            )
        )
        assertEquals(
            "{}",
            CanForgeJson.encodeToString(StartRequest.serializer(), StartRequest())
        )
        assertEquals(
            """{"preset":"demo_vehicle"}""",
            CanForgeJson.encodeToString(
                StartRequest.serializer(),
                StartRequest(preset = "demo_vehicle")
            )
        )
        assertEquals(
            """{"ecu":"EngineECU","service":"identify"}""",
            CanForgeJson.encodeToString(
                DiagnosticsReadRequest.serializer(),
                DiagnosticsReadRequest(ecu = "EngineECU", service = DiagnosticsService.IDENTIFY)
            )
        )
        assertEquals(
            """{"ecu":"EngineECU","service":"read_data","did":"0xF190"}""",
            CanForgeJson.encodeToString(
                DiagnosticsReadRequest.serializer(),
                DiagnosticsReadRequest(
                    ecu = "EngineECU",
                    service = DiagnosticsService.READ_DATA,
                    did = "0xF190"
                )
            )
        )
        assertEquals(
            """{"action":"pause"}""",
            CanForgeJson.encodeToString(
                ReplayControlRequest.serializer(),
                ReplayControlRequest(action = ReplayAction.PAUSE)
            )
        )
        assertEquals(
            """{"bus":"sim_bus_1","can_id":256,"dlc":3,"data":[1,2,3],""" +
                """"extended":false,"direction":"tx"}""",
            CanForgeJson.encodeToString(
                InjectFrameRequest.serializer(),
                InjectFrameRequest(
                    bus = "sim_bus_1",
                    canId = 256L,
                    dlc = 3,
                    data = listOf(1, 2, 3),
                    extended = false,
                    direction = Direction.TX
                )
            )
        )
    }
}

/**
 * Exercises the full Retrofit + kotlinx-serialization stack against a real
 * local HTTP server (MockWebServer), including request bodies and queries.
 */
class ApiServiceParsingTest {

    private lateinit var server: MockWebServer
    private lateinit var api: ApiService

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        api = Retrofit.Builder()
            .baseUrl(server.url("/"))
            .addConverterFactory(CanForgeJson.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(ApiService::class.java)
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    @Test
    fun `statistics endpoint parses response`() = runBlocking {
        server.enqueue(
            MockResponse()
                .setBody(STATS_JSON)
                .setHeader("Content-Type", "application/json")
        )
        val stats = api.statistics()
        assertEquals(1234L, stats.totalFrames)
        assertEquals("/api/v1/statistics", server.takeRequest().path)
    }

    @Test
    fun `decode endpoint sends exact contract body`() = runBlocking {
        server.enqueue(
            MockResponse()
                .setBody("""{"message":"EngineStatus","signals":[]}""")
                .setHeader("Content-Type", "application/json")
        )
        val decoded = api.decode(DecodeRequest(canId = 256L, data = listOf(16, 39)))
        assertEquals("EngineStatus", decoded.message)
        val recorded = server.takeRequest()
        assertEquals("/api/v1/signals/decode", recorded.path)
        assertEquals("""{"can_id":256,"data":[16,39]}""", recorded.body.readUtf8())
    }

    @Test
    fun `frames endpoint appends query parameters`() = runBlocking {
        server.enqueue(
            MockResponse()
                .setBody("""{"frames":[],"total":0,"returned":0}""")
                .setHeader("Content-Type", "application/json")
        )
        val response = api.frames(limit = 50, canId = 256L, direction = "rx")
        assertEquals(0, response.returned)
        val path = server.takeRequest().path ?: ""
        assertTrue(path.startsWith("/api/v1/frames?"))
        assertTrue(path.contains("limit=50"))
        assertTrue(path.contains("can_id=256"))
        assertTrue(path.contains("direction=rx"))
    }

    @Test
    fun `simulation start sends empty body by default`() = runBlocking {
        server.enqueue(
            MockResponse()
                .setBody("""{"started":true,"session_id":"u1","preset":"demo_vehicle","engine_mode":"native"}""")
                .setHeader("Content-Type", "application/json")
        )
        val started = api.startSimulation(StartRequest())
        assertTrue(started.started)
        val recorded = server.takeRequest()
        assertEquals("/api/v1/simulation/start", recorded.path)
        assertEquals("{}", recorded.body.readUtf8())
    }
}
