/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.vm

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.canforge.app.data.BusInfo
import com.canforge.app.data.CanRepository
import com.canforge.app.data.Frame
import com.canforge.app.data.Statistics
import com.canforge.app.data.api.CanEvent
import com.canforge.app.data.api.ConnectionState
import com.canforge.app.data.toUserMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/** Number of recent frames shown on the dashboard. */
internal const val RECENT_FRAME_LIMIT = 8

data class DashboardUiState(
    val connected: Boolean = false,
    val connecting: Boolean = false,
    val engineMode: String = "",
    val simulationRunning: Boolean? = null,
    val stats: Statistics? = null,
    val recentFrames: List<Frame> = emptyList(),
    val buses: List<BusInfo> = emptyList(),
    val loading: Boolean = false,
    val busy: Boolean = false,
    val error: String? = null,
    val notice: String? = null
)

/**
 * Dashboard screen state holder: KPIs from live statistics, recent frames
 * from the WebSocket and simulation start/stop actions.
 */
class DashboardViewModel(private val repository: CanRepository) : ViewModel() {

    private val _uiState = MutableStateFlow(DashboardUiState())
    val uiState: StateFlow<DashboardUiState> = _uiState.asStateFlow()

    init {
        repository.connect()
        viewModelScope.launch {
            repository.connectionState.collect { state ->
                _uiState.update {
                    it.copy(
                        connected = state == ConnectionState.CONNECTED,
                        connecting = state == ConnectionState.CONNECTING
                    )
                }
            }
        }
        viewModelScope.launch {
            repository.events.collect { event -> onEvent(event) }
        }
        refresh()
    }

    private fun onEvent(event: CanEvent) {
        when (event) {
            is CanEvent.StatisticsUpdate -> _uiState.update { it.copy(stats = event.stats) }
            is CanEvent.FramesBatch -> _uiState.update { state ->
                val merged = event.frames.reversed() + state.recentFrames
                state.copy(recentFrames = merged.take(RECENT_FRAME_LIMIT))
            }
            is CanEvent.ServerStatus -> _uiState.update { state ->
                state.copy(
                    engineMode = event.engineMode.ifBlank { state.engineMode },
                    simulationRunning = event.simulationRunning
                )
            }
            is CanEvent.EcuStatusUpdate, CanEvent.Pong -> Unit
        }
    }

    /** Reloads health, statistics and buses; keeps stale values on failure. */
    fun refresh() {
        if (_uiState.value.loading) return
        viewModelScope.launch {
            _uiState.update { it.copy(loading = true, error = null) }
            val health = repository.health()
            val stats = repository.statistics()
            val buses = repository.buses()
            val firstError = listOfNotNull(
                health.exceptionOrNull(),
                stats.exceptionOrNull(),
                buses.exceptionOrNull()
            ).firstOrNull()
            _uiState.update { state ->
                state.copy(
                    loading = false,
                    error = firstError?.toUserMessage(),
                    stats = stats.getOrNull() ?: state.stats,
                    buses = buses.getOrNull()?.buses ?: state.buses,
                    engineMode = health.getOrNull()?.engine?.mode
                        ?.takeIf { it.isNotBlank() } ?: state.engineMode
                )
            }
        }
    }

    fun startSimulation() {
        if (_uiState.value.busy) return
        viewModelScope.launch {
            _uiState.update { it.copy(busy = true, error = null) }
            repository.startSimulation()
                .onSuccess { response ->
                    _uiState.update {
                        it.copy(
                            busy = false,
                            simulationRunning = true,
                            notice = "Simulation started (engine: " +
                                response.engineMode.ifBlank { "unknown" } + ")"
                        )
                    }
                }
                .onFailure { throwable ->
                    _uiState.update { it.copy(busy = false, error = throwable.toUserMessage()) }
                }
        }
    }

    fun stopSimulation() {
        if (_uiState.value.busy) return
        viewModelScope.launch {
            _uiState.update { it.copy(busy = true, error = null) }
            repository.stopSimulation()
                .onSuccess { response ->
                    val summary = response.summary
                    val notice = if (summary != null) {
                        "Simulation stopped — ${summary.totalFrames} frames " +
                            "in ${summary.durationS}s"
                    } else {
                        "Simulation stopped"
                    }
                    _uiState.update {
                        it.copy(busy = false, simulationRunning = false, notice = notice)
                    }
                }
                .onFailure { throwable ->
                    _uiState.update { it.copy(busy = false, error = throwable.toUserMessage()) }
                }
        }
    }

    fun consumeNotice() {
        _uiState.update { it.copy(notice = null) }
    }

    fun dismissError() {
        _uiState.update { it.copy(error = null) }
    }
}
