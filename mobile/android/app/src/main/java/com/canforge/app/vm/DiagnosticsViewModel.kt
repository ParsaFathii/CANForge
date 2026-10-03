/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.vm

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.canforge.app.data.CanRepository
import com.canforge.app.data.Dtc
import com.canforge.app.data.EcuInfo
import com.canforge.app.data.IdentifyResult
import com.canforge.app.data.api.ConnectionState
import com.canforge.app.data.api.DiagnosticsService
import com.canforge.app.data.toUserMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/** Rendered result of the last diagnostics operation. */
data class DiagnosticsResult(
    val ecu: String,
    val service: DiagnosticsService,
    val identify: IdentifyResult? = null,
    val did: String? = null,
    val value: String? = null,
    val unit: String? = null,
    val dtcs: List<Dtc> = emptyList()
)

data class DiagnosticsUiState(
    val ecus: List<EcuInfo> = emptyList(),
    val selectedEcu: String? = null,
    val didInput: String = "0xF190",
    val loadingEcus: Boolean = true,
    val connected: Boolean = false,
    val busy: Boolean = false,
    val result: DiagnosticsResult? = null,
    val clearedInfo: String? = null,
    val error: String? = null
)

/**
 * Normalizes DID input such as `F190`, `f190` or `0xF190` into `0xF190`.
 * Returns null when the input is not a 1–4 digit hex value.
 */
internal fun normalizeDid(input: String): String? {
    val body = input.trim().removePrefix("0x").removePrefix("0X")
    if (body.isEmpty() || body.length > 4) return null
    val isHex = body.all { char ->
        char.isDigit() || (char.lowercaseChar() in 'a'..'f')
    }
    if (!isHex) return null
    return "0x" + body.uppercase()
}

/**
 * Diagnostics state holder — identify, read-data and read/clear-DTC actions
 * against the simulated backend. All data is synthetic by design.
 */
class DiagnosticsViewModel(private val repository: CanRepository) : ViewModel() {

    private val _uiState = MutableStateFlow(DiagnosticsUiState())
    val uiState: StateFlow<DiagnosticsUiState> = _uiState.asStateFlow()

    init {
        repository.connect()
        viewModelScope.launch {
            repository.connectionState.collect { state ->
                _uiState.update { it.copy(connected = state == ConnectionState.CONNECTED) }
            }
        }
        loadEcus()
    }

    private fun loadEcus() {
        viewModelScope.launch {
            repository.ecus()
                .onSuccess { ecus ->
                    _uiState.update { state ->
                        val selected = state.selectedEcu
                            ?.takeIf { name -> ecus.any { it.name == name } }
                            ?: ecus.firstOrNull()?.name
                        state.copy(ecus = ecus, loadingEcus = false, selectedEcu = selected)
                    }
                }
                .onFailure { throwable ->
                    _uiState.update { it.copy(loadingEcus = false, error = throwable.toUserMessage()) }
                }
        }
    }

    fun selectEcu(name: String) {
        _uiState.update { it.copy(selectedEcu = name) }
    }

    fun setDid(text: String) {
        _uiState.update { it.copy(didInput = text) }
    }

    fun identify() {
        performRead(DiagnosticsService.IDENTIFY, did = null)
    }

    fun readData() {
        val did = normalizeDid(_uiState.value.didInput)
        if (did == null) {
            _uiState.update { it.copy(error = "Enter a valid DID such as 0xF190") }
            return
        }
        performRead(DiagnosticsService.READ_DATA, did = did)
    }

    fun readDtcs() {
        performRead(DiagnosticsService.READ_DTC, did = null)
    }

    fun clearDtcs() {
        val ecu = _uiState.value.selectedEcu
        if (ecu == null) {
            _uiState.update { it.copy(error = "Select an ECU first") }
            return
        }
        if (_uiState.value.busy) return
        viewModelScope.launch {
            _uiState.update { it.copy(busy = true, error = null) }
            repository.diagnosticsClear(ecu)
                .onSuccess { response ->
                    _uiState.update {
                        it.copy(
                            busy = false,
                            clearedInfo = "Cleared ${response.cleared} DTC(s), " +
                                "${response.remaining} remaining"
                        )
                    }
                    readDtcs()
                }
                .onFailure { throwable ->
                    _uiState.update { it.copy(busy = false, error = throwable.toUserMessage()) }
                }
        }
    }

    private fun performRead(service: DiagnosticsService, did: String?) {
        val ecu = _uiState.value.selectedEcu
        if (ecu == null) {
            _uiState.update { it.copy(error = "Select an ECU first") }
            return
        }
        if (_uiState.value.busy) return
        viewModelScope.launch {
            _uiState.update { it.copy(busy = true, error = null) }
            repository.diagnosticsRead(ecu = ecu, service = service, did = did)
                .onSuccess { response ->
                    _uiState.update {
                        it.copy(
                            busy = false,
                            result = DiagnosticsResult(
                                ecu = response.ecu.ifBlank { ecu },
                                service = service,
                                identify = response.result,
                                did = response.did,
                                value = response.value,
                                unit = response.unit,
                                dtcs = response.dtcs
                            )
                        )
                    }
                }
                .onFailure { throwable ->
                    _uiState.update { it.copy(busy = false, error = throwable.toUserMessage()) }
                }
        }
    }

    fun dismissError() {
        _uiState.update { it.copy(error = null) }
    }

    fun dismissClearedInfo() {
        _uiState.update { it.copy(clearedInfo = null) }
    }
}
