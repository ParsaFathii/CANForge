/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.data.api

import com.canforge.app.data.CanForgeJson
import com.canforge.app.data.Direction
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** TX frame from the shared contract. */
private const val FRAME_TX_JSON =
    """{"can_id":256,"can_id_hex":"0x100","extended":false,"dlc":8,""" +
        """"data":[16,39,0,0,0,0,0,0],"data_hex":"10 27 00 00 00 00 00 00",""" +
        """"timestamp":1234567890.123,"channel":0,"direction":"tx",""" +
        """"flags":{"rtr":false,"error":false}}"""

/** RX frame variant used for batches and direction assertions. */
private const val FRAME_RX_JSON =
    """{"can_id":512,"can_id_hex":"0x200","extended":false,"dlc":8,""" +
        """"data":[1,2,3,4,5,6,7,8],"data_hex":"01 02 03 04 05 06 07 08",""" +
        """"timestamp":1234567890.5,"channel":0,"direction":"rx",""" +
        """"flags":{"rtr":false,"error":false}}"""

class CanSocketParsingTest {

    @Test
    fun `frames batch message parses into event`() {
        val text = """{"channel":"frames","data":[$FRAME_TX_JSON,$FRAME_RX_JSON]}"""
        val event = parseServerMessage(CanForgeJson, text)
        assertTrue(event is CanEvent.FramesBatch)
        val batch = event as CanEvent.FramesBatch
        assertEquals(2, batch.frames.size)
        assertEquals(256L, batch.frames[0].canId)
        assertEquals(Direction.TX, batch.frames[0].direction)
        assertEquals(512L, batch.frames[1].canId)
        assertEquals(Direction.RX, batch.frames[1].direction)
    }

    @Test
    fun `statistics message parses into event`() {
        val text =
            """{"channel":"statistics","data":{"total_frames":1234,""" +
                """"frames_per_second":98.7,"bytes_per_second":987.0,""" +
                """"bus_utilization_pct":0.16,"error_frames":0,"active_ecu_count":4,""" +
                """"uptime_s":12.5,"per_id_counts":{"0x100":310},""" +
                """"history":[{"t":1.0,"fps":99.1,"bytes_per_second":991.0}]}}"""
        val event = parseServerMessage(CanForgeJson, text)
        assertTrue(event is CanEvent.StatisticsUpdate)
        val stats = (event as CanEvent.StatisticsUpdate).stats
        assertEquals(1234L, stats.totalFrames)
        assertEquals(98.7, stats.framesPerSecond, 1e-9)
        assertEquals(4, stats.activeEcuCount)
    }

    @Test
    fun `ecu_status message parses into event`() {
        val text =
            """{"channel":"ecu_status","data":[{"name":"EngineECU","bus":"sim_bus_1",""" +
                """"status":"online","tx_count":10,"rx_count":0}]}"""
        val event = parseServerMessage(CanForgeJson, text)
        assertTrue(event is CanEvent.EcuStatusUpdate)
        val ecus = (event as CanEvent.EcuStatusUpdate).ecus
        assertEquals(1, ecus.size)
        assertEquals("EngineECU", ecus[0].name)
        assertEquals("online", ecus[0].status)
        assertEquals(10L, ecus[0].txCount)
    }

    @Test
    fun `status message parses into event`() {
        val text =
            """{"channel":"status","data":{"connected":true,"engine_mode":"native",""" +
                """"simulation_running":true}}"""
        val event = parseServerMessage(CanForgeJson, text)
        val status = event as CanEvent.ServerStatus
        assertEquals(true, status.connected)
        assertEquals("native", status.engineMode)
        assertEquals(true, status.simulationRunning)
    }

    @Test
    fun `pong message parses`() {
        assertEquals(CanEvent.Pong, parseServerMessage(CanForgeJson, """{"type":"pong"}"""))
    }

    @Test
    fun `malformed and unknown messages return null`() {
        assertNull(parseServerMessage(CanForgeJson, "not json"))
        assertNull(parseServerMessage(CanForgeJson, """{"channel":"future_channel","data":{}}"""))
        assertNull(parseServerMessage(CanForgeJson, """{"channel":"frames","data":"oops"}"""))
        assertNull(parseServerMessage(CanForgeJson, """{"something":"else"}"""))
    }

    @Test
    fun `webSocket url conversion handles all scheme variants`() {
        assertEquals("ws://10.0.2.2:8000/ws", toWebSocketUrl("http://10.0.2.2:8000"))
        assertEquals("ws://10.0.2.2:8000/ws", toWebSocketUrl("http://10.0.2.2:8000/"))
        assertEquals("wss://example.com/ws", toWebSocketUrl("https://example.com"))
        assertEquals("ws://10.0.2.2:8000/ws", toWebSocketUrl("ws://10.0.2.2:8000"))
        assertEquals("wss://example.com/ws", toWebSocketUrl("wss://example.com"))
        assertEquals("ws://10.0.2.2:8000/ws", toWebSocketUrl("10.0.2.2:8000"))
    }

    @Test
    fun `subscribe message encodes exactly per contract`() {
        assertEquals(
            """{"type":"subscribe","channels":["frames","statistics","ecu_status"]}""",
            CanForgeJson.encodeToString(SubscribeMessage.serializer(), SubscribeMessage())
        )
    }

    @Test
    fun `unsubscribe message encodes exactly per contract`() {
        assertEquals(
            """{"type":"unsubscribe","channels":["frames","statistics","ecu_status"]}""",
            CanForgeJson.encodeToString(
                UnsubscribeMessage.serializer(),
                UnsubscribeMessage(channels = listOf("frames", "statistics", "ecu_status"))
            )
        )
        assertEquals(
            """{"type":"unsubscribe","channels":["frames"]}""",
            CanForgeJson.encodeToString(
                UnsubscribeMessage.serializer(),
                UnsubscribeMessage(channels = listOf("frames"))
            )
        )
    }

    @Test
    fun `ping message encodes exactly per contract`() {
        assertEquals(
            """{"type":"ping"}""",
            CanForgeJson.encodeToString(PingMessage.serializer(), PingMessage())
        )
    }

    @Test
    fun `exponential backoff grows and is capped`() {
        val backoff = ExponentialBackoff(baseMs = 1_000L, factor = 2.0, maxMs = 30_000L)
        assertEquals(1_000L, backoff.delayMs(0))
        assertEquals(2_000L, backoff.delayMs(1))
        assertEquals(4_000L, backoff.delayMs(2))
        assertEquals(8_000L, backoff.delayMs(3))
        assertEquals(16_000L, backoff.delayMs(4))
        assertEquals(30_000L, backoff.delayMs(5))
        assertEquals(30_000L, backoff.delayMs(50))
    }
}
