/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.vm

import com.canforge.app.data.Direction
import com.canforge.app.data.FramesResponse
import com.canforge.app.data.api.CanEvent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class MonitorViewModelTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `initial history is loaded from the REST endpoint`() = runTest {
        val fake = FakeCanRepository()
        fake.framesResult = Result.success(
            FramesResponse(
                frames = listOf(testFrame(2L), testFrame(1L)), // newest first
                total = 2,
                returned = 2
            )
        )
        val viewModel = MonitorViewModel(fake)
        assertEquals(2, viewModel.uiState.value.bufferedCount)
        assertEquals(2, viewModel.uiState.value.visibleFrames.size)
        // Visible list is newest first: id 2 before id 1.
        assertEquals(2L, viewModel.uiState.value.visibleFrames.first().canId)
        assertEquals(1L, viewModel.uiState.value.visibleFrames.last().canId)
        assertEquals(Triple(200, null, null), fake.lastFramesQuery)
    }

    @Test
    fun `failed history load surfaces an error`() = runTest {
        val fake = FakeCanRepository()
        fake.framesResult = Result.failure(java.io.IOException("backend down"))
        val viewModel = MonitorViewModel(fake)
        assertTrue(viewModel.uiState.value.error != null)
        assertEquals(0, viewModel.uiState.value.bufferedCount)
    }

    @Test
    fun `ring buffer caps at capacity keeping newest frames`() = runTest {
        val fake = FakeCanRepository()
        val viewModel = MonitorViewModel(fake)
        val frames = (1L..350L).map { testFrame(it) }
        fake.eventFlow.emit(CanEvent.FramesBatch(frames))
        val state = viewModel.uiState.value
        assertEquals(FRAME_BUFFER_CAPACITY, state.bufferedCount)
        assertEquals(FRAME_BUFFER_CAPACITY, state.visibleFrames.size)
        assertEquals(350L, state.visibleFrames.first().canId)
        assertEquals(51L, state.visibleFrames.last().canId)
    }

    @Test
    fun `can id filter narrows visible frames`() = runTest {
        val fake = FakeCanRepository()
        val viewModel = MonitorViewModel(fake)
        fake.eventFlow.emit(
            CanEvent.FramesBatch(
                listOf(
                    testFrame(0x100),
                    testFrame(0x200),
                    testFrame(0x100, direction = Direction.RX)
                )
            )
        )
        assertEquals(3, viewModel.uiState.value.visibleFrames.size)

        viewModel.setCanIdFilter("0x100")
        assertEquals(2, viewModel.uiState.value.visibleFrames.size)
        assertTrue(viewModel.uiState.value.visibleFrames.all { it.canId == 0x100L })

        // Decimal notation of 0x100 is 256.
        viewModel.setCanIdFilter("256")
        assertEquals(2, viewModel.uiState.value.visibleFrames.size)

        viewModel.setCanIdFilter("0x200")
        assertEquals(1, viewModel.uiState.value.visibleFrames.size)
        assertEquals(0x200L, viewModel.uiState.value.visibleFrames[0].canId)
    }

    @Test
    fun `direction filter combines with the can id filter`() = runTest {
        val fake = FakeCanRepository()
        val viewModel = MonitorViewModel(fake)
        fake.eventFlow.emit(
            CanEvent.FramesBatch(
                listOf(
                    testFrame(0x100, direction = Direction.TX),
                    testFrame(0x100, direction = Direction.RX),
                    testFrame(0x200, direction = Direction.RX)
                )
            )
        )

        viewModel.setDirectionFilter(Direction.RX)
        assertEquals(2, viewModel.uiState.value.visibleFrames.size)
        assertTrue(
            viewModel.uiState.value.visibleFrames.all { it.direction == Direction.RX }
        )

        viewModel.setCanIdFilter("0x100")
        assertEquals(1, viewModel.uiState.value.visibleFrames.size)
        assertEquals(Direction.RX, viewModel.uiState.value.visibleFrames[0].direction)

        viewModel.setDirectionFilter(null)
        assertEquals(2, viewModel.uiState.value.visibleFrames.size)
    }

    @Test
    fun `invalid filter is flagged and ignored`() = runTest {
        val fake = FakeCanRepository()
        val viewModel = MonitorViewModel(fake)
        fake.eventFlow.emit(
            CanEvent.FramesBatch(listOf(testFrame(1L), testFrame(2L)))
        )
        viewModel.setCanIdFilter("zzz")
        assertTrue(viewModel.uiState.value.canIdFilterInvalid)
        assertEquals(2, viewModel.uiState.value.visibleFrames.size)

        viewModel.setCanIdFilter("")
        assertFalse(viewModel.uiState.value.canIdFilterInvalid)
        assertEquals(2, viewModel.uiState.value.visibleFrames.size)
    }

    @Test
    fun `pause stops buffering and resume continues`() = runTest {
        val fake = FakeCanRepository()
        val viewModel = MonitorViewModel(fake)

        fake.eventFlow.emit(CanEvent.FramesBatch(listOf(testFrame(1L))))
        assertEquals(1, viewModel.uiState.value.bufferedCount)

        viewModel.togglePause()
        assertTrue(viewModel.uiState.value.paused)
        fake.eventFlow.emit(CanEvent.FramesBatch(listOf(testFrame(2L))))
        assertEquals(1, viewModel.uiState.value.bufferedCount)

        viewModel.togglePause()
        assertFalse(viewModel.uiState.value.paused)
        fake.eventFlow.emit(CanEvent.FramesBatch(listOf(testFrame(3L))))
        assertEquals(2, viewModel.uiState.value.bufferedCount)
        assertEquals(3L, viewModel.uiState.value.visibleFrames.first().canId)
    }

    @Test
    fun `can id filter parsing handles hex decimal and invalid input`() {
        assertEquals(CanIdFilter.None, parseCanIdFilter(""))
        assertEquals(CanIdFilter.None, parseCanIdFilter("   "))
        assertEquals(CanIdFilter.Value(256L), parseCanIdFilter("0x100"))
        assertEquals(CanIdFilter.Value(256L), parseCanIdFilter("0X100"))
        assertEquals(CanIdFilter.Value(256L), parseCanIdFilter("256"))
        assertEquals(CanIdFilter.Value(416L), parseCanIdFilter("1A0"))
        assertEquals(CanIdFilter.Invalid, parseCanIdFilter("xyz"))
        assertEquals(CanIdFilter.Invalid, parseCanIdFilter("-5"))
        assertEquals(CanIdFilter.Invalid, parseCanIdFilter("0x"))
    }

    @Test
    fun `filter frames predicate applies both conditions`() {
        val frames = listOf(
            testFrame(1L, direction = Direction.TX),
            testFrame(1L, direction = Direction.RX),
            testFrame(2L, direction = Direction.RX)
        )
        assertEquals(3, filterFrames(frames, canId = null, direction = null).size)
        assertEquals(2, filterFrames(frames, canId = 1L, direction = null).size)
        assertEquals(2, filterFrames(frames, canId = null, direction = Direction.RX).size)
        assertEquals(1, filterFrames(frames, canId = 1L, direction = Direction.RX).size)
        assertEquals(0, filterFrames(frames, canId = 99L, direction = null).size)
    }
}
