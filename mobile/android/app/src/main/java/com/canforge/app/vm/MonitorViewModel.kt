/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.vm

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.canforge.app.data.CanRepository
import com.canforge.app.data.Direction
import com.canforge.app.data.Frame
import com.canforge.app.data.api.CanEvent
import com.canforge.app.data.api.ConnectionState
import com.canforge.app.data.toUserMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/** Maximum number of frames kept in the live ring buffer. */
internal const val FRAME_BUFFER_CAPACITY = 300

data class MonitorUiState(
    val paused: Boolean = false,
    val visibleFrames: List<Frame> = emptyList(),
    val bufferedCount: Int = 0,
    val canIdFilterText: String = "",
    val canIdFilterInvalid: Boolean = false,
    val directionFilter: Direction? = null,
    val connected: Boolean = false,
    val error: String? = null
)

/** Parse result of the CAN-ID filter text field. */
internal sealed interface CanIdFilter {
    data object None : CanIdFilter
    data object Invalid : CanIdFilter
    data class Value(val id: Long) : CanIdFilter
}

/**
 * Parses CAN-ID filter input. A `0x` prefix forces hexadecimal; bare digits
 * are read as decimal first and hexadecimal as a fallback (so `1A0` works).
 */
internal fun parseCanIdFilter(text: String): CanIdFilter {
    val trimmed = text.trim()
    if (trimmed.isEmpty()) return CanIdFilter.None
    val isHex = trimmed.startsWith("0x", ignoreCase = true)
    val body = if (isHex) trimmed.drop(2) else trimmed
    if (body.isEmpty()) return CanIdFilter.Invalid
    val value = if (isHex) {
        body.toLongOrNull(16)
    } else {
        body.toLongOrNull(10) ?: body.toLongOrNull(16)
    }
    return if (value != null && value >= 0L) CanIdFilter.Value(value) else CanIdFilter.Invalid
}

/** Pure frame predicate used by the monitor list. */
internal fun filterFrames(
    frames: List<Frame>,
    canId: Long?,
    direction: Direction?
): List<Frame> = frames.filter { frame ->
    (canId == null || frame.canId == canId) &&
        (direction == null || frame.direction == direction)
}

/**
 * Live monitor state holder. Frames arrive on the WebSocket, land in a ring
 * buffer capped at [FRAME_BUFFER_CAPACITY] and are filtered for display.
 */
class MonitorViewModel(private val repository: CanRepository) : ViewModel() {

    private val buffer = ArrayDeque<Frame>()

    private val _uiState = MutableStateFlow(MonitorUiState())
    val uiState: StateFlow<MonitorUiState> = _uiState.asStateFlow()

    init {
        repository.connect()
        viewModelScope.launch {
            repository.connectionState.collect { state ->
                _uiState.update { it.copy(connected = state == ConnectionState.CONNECTED) }
            }
        }
        viewModelScope.launch {
            repository.events.collect { event ->
                if (event is CanEvent.FramesBatch && !_uiState.value.paused) {
                    appendFrames(event.frames, newestFirst = false)
                }
            }
        }
        loadInitialFrames()
    }

    /** Prefills the buffer with recent history so the list is never empty. */
    private fun loadInitialFrames() {
        viewModelScope.launch {
            repository.frames(limit = 200)
                .onSuccess { response -> appendFrames(response.frames, newestFirst = true) }
                .onFailure { throwable ->
                    _uiState.update { it.copy(error = throwable.toUserMessage()) }
                }
        }
    }

    private fun appendFrames(frames: List<Frame>, newestFirst: Boolean) {
        if (frames.isEmpty()) return
        val chronological = if (newestFirst) frames.reversed() else frames
        for (frame in chronological) {
            buffer.addLast(frame)
        }
        while (buffer.size > FRAME_BUFFER_CAPACITY) {
            buffer.removeFirst()
        }
        recompute()
    }

    private fun recompute() {
        val parsed = parseCanIdFilter(_uiState.value.canIdFilterText)
        val canId = (parsed as? CanIdFilter.Value)?.id
        _uiState.update { state ->
            state.copy(
                visibleFrames = filterFrames(
                    frames = buffer.toList().asReversed(),
                    canId = canId,
                    direction = state.directionFilter
                ),
                bufferedCount = buffer.size
            )
        }
    }

    fun togglePause() {
        _uiState.update { it.copy(paused = !it.paused) }
    }

    fun setCanIdFilter(text: String) {
        _uiState.update {
            it.copy(
                canIdFilterText = text,
                canIdFilterInvalid = parseCanIdFilter(text) is CanIdFilter.Invalid
            )
        }
        recompute()
    }

    fun setDirectionFilter(direction: Direction?) {
        _uiState.update { it.copy(directionFilter = direction) }
        recompute()
    }

    fun dismissError() {
        _uiState.update { it.copy(error = null) }
    }
}
