/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.vm

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.canforge.app.data.CanRepository
import com.canforge.app.data.DecodeResponse
import com.canforge.app.data.Direction
import com.canforge.app.data.toUserMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.util.Locale

data class FrameDetailUiState(
    val canId: Long = 0L,
    val canIdHex: String = "",
    val dlc: Int = 0,
    val dataHex: String = "",
    val dataBytes: List<Int> = emptyList(),
    val direction: Direction = Direction.TX,
    val timestamp: Double = 0.0,
    val loading: Boolean = false,
    val decode: DecodeResponse? = null,
    val error: String? = null
)

/**
 * Frame detail state holder: renders the raw frame passed via navigation and
 * decodes its payload through `POST /api/v1/signals/decode`.
 */
class FrameDetailViewModel(
    private val repository: CanRepository,
    canId: Long,
    dataArg: String,
    dlc: Int,
    direction: Direction,
    timestamp: Double
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        FrameDetailUiState(
            canId = canId,
            canIdHex = formatCanIdHex(canId),
            dlc = dlc,
            dataHex = formatDataHex(dataArg),
            dataBytes = parseHexBytes(dataArg),
            direction = direction,
            timestamp = timestamp
        )
    )
    val uiState: StateFlow<FrameDetailUiState> = _uiState.asStateFlow()

    init {
        decode()
    }

    fun decode() {
        viewModelScope.launch {
            _uiState.update { it.copy(loading = true, error = null) }
            repository.decode(
                canId = _uiState.value.canId,
                data = _uiState.value.dataBytes
            )
                .onSuccess { response ->
                    _uiState.update { it.copy(loading = false, decode = response) }
                }
                .onFailure { throwable ->
                    _uiState.update { it.copy(loading = false, error = throwable.toUserMessage()) }
                }
        }
    }
}

/** Renders a CAN id as uppercase `0x`-prefixed hex with at least 3 digits. */
internal fun formatCanIdHex(canId: Long): String =
    "0x" + canId.toString(16).uppercase().padStart(3, '0')

/** Parses a hex-without-spaces navigation argument into byte values. */
internal fun parseHexBytes(dataArg: String): List<Int> =
    if (dataArg.isBlank() || dataArg == "-") {
        emptyList()
    } else {
        dataArg.chunked(2).mapNotNull { it.toIntOrNull(16) }
    }

/** Renders byte values as space-separated uppercase hex. */
internal fun formatDataHex(dataArg: String): String =
    parseHexBytes(dataArg).joinToString(" ") { byte ->
        String.format(Locale.US, "%02X", byte)
    }
