/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.vm

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.canforge.app.data.CanRepository
import com.canforge.app.data.EcuInfo
import com.canforge.app.data.EcuStatus
import com.canforge.app.data.api.CanEvent
import com.canforge.app.data.api.ConnectionState
import com.canforge.app.data.toUserMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class EcuUiState(
    val loading: Boolean = true,
    val connected: Boolean = false,
    val ecus: List<EcuInfo> = emptyList(),
    val error: String? = null
)

/**
 * Merges the full REST ECU list with the compact live status pushed on the
 * `ecu_status` channel (name, status, tx/rx counters).
 */
internal fun mergeEcuStatus(
    base: List<EcuInfo>,
    updates: List<EcuStatus>
): List<EcuInfo> {
    if (updates.isEmpty()) return base
    val byName = updates.associateBy { it.name }
    val merged = base.map { info ->
        byName[info.name]?.let { status ->
            info.copy(
                bus = status.bus.ifBlank { info.bus },
                status = status.status,
                txCount = status.txCount,
                rxCount = status.rxCount
            )
        } ?: info
    }
    val known = base.map { it.name }.toSet()
    return merged + updates
        .filter { it.name !in known }
        .map { status ->
            EcuInfo(
                name = status.name,
                bus = status.bus,
                baseCanId = "",
                txCount = status.txCount,
                rxCount = status.rxCount,
                status = status.status
            )
        }
}

/** ECU monitor state holder with live tx/rx/status updates. */
class EcuViewModel(private val repository: CanRepository) : ViewModel() {

    private val _uiState = MutableStateFlow(EcuUiState())
    val uiState: StateFlow<EcuUiState> = _uiState.asStateFlow()

    init {
        repository.connect()
        viewModelScope.launch {
            repository.connectionState.collect { state ->
                _uiState.update { it.copy(connected = state == ConnectionState.CONNECTED) }
            }
        }
        viewModelScope.launch {
            repository.events.collect { event ->
                if (event is CanEvent.EcuStatusUpdate) {
                    _uiState.update { state ->
                        state.copy(ecus = mergeEcuStatus(state.ecus, event.ecus))
                    }
                }
            }
        }
        refresh()
    }

    fun refresh() {
        viewModelScope.launch {
            _uiState.update { it.copy(loading = true, error = null) }
            repository.ecus()
                .onSuccess { ecus -> _uiState.update { it.copy(loading = false, ecus = ecus) } }
                .onFailure { throwable ->
                    _uiState.update { it.copy(loading = false, error = throwable.toUserMessage()) }
                }
        }
    }
}
