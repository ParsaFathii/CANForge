/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.vm

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.canforge.app.data.CanRepository
import com.canforge.app.data.HealthResponse
import com.canforge.app.data.api.ConnectionState
import com.canforge.app.data.toUserMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.net.URI

data class SettingsUiState(
    val baseUrlInput: String = "",
    val currentBaseUrl: String = "",
    val connected: Boolean = false,
    val checking: Boolean = false,
    val health: HealthResponse? = null,
    val healthError: String? = null,
    val saveError: String? = null,
    val savedNotice: String? = null
)

/**
 * Validates base-URL input. Adds `http://` when the scheme is missing and
 * rejects values without a parseable host. Returns the normalized URL.
 */
internal fun validateBaseUrl(input: String): String? {
    val trimmed = input.trim()
    if (trimmed.isEmpty()) return null
    val candidate = if (
        trimmed.startsWith("http://") || trimmed.startsWith("https://")
    ) {
        trimmed
    } else {
        "http://$trimmed"
    }
    val normalized = candidate.trimEnd('/')
    val host = try {
        URI(normalized).host
    } catch (e: Exception) {
        null
    }
    return if (host.isNullOrBlank()) null else normalized
}

/** Settings state holder: base URL editing, persistence and health check. */
class SettingsViewModel(private val repository: CanRepository) : ViewModel() {

    private val _uiState = MutableStateFlow(SettingsUiState())
    val uiState: StateFlow<SettingsUiState> = _uiState.asStateFlow()

    init {
        repository.connect()
        _uiState.update {
            it.copy(
                baseUrlInput = repository.baseUrl.value,
                currentBaseUrl = repository.baseUrl.value
            )
        }
        viewModelScope.launch {
            repository.connectionState.collect { state ->
                _uiState.update { it.copy(connected = state == ConnectionState.CONNECTED) }
            }
        }
    }

    fun setBaseUrlInput(text: String) {
        _uiState.update { it.copy(baseUrlInput = text, saveError = null) }
    }

    fun saveBaseUrl() {
        val url = validateBaseUrl(_uiState.value.baseUrlInput)
        if (url == null) {
            _uiState.update {
                it.copy(saveError = "Enter a valid URL such as http://10.0.2.2:8000")
            }
            return
        }
        viewModelScope.launch {
            repository.setBaseUrl(url)
            _uiState.update {
                it.copy(
                    currentBaseUrl = url,
                    savedNotice = "Base URL saved: $url",
                    saveError = null
                )
            }
        }
    }

    fun testConnection() {
        if (_uiState.value.checking) return
        viewModelScope.launch {
            _uiState.update { it.copy(checking = true, healthError = null) }
            repository.health()
                .onSuccess { health ->
                    _uiState.update { it.copy(checking = false, health = health) }
                }
                .onFailure { throwable ->
                    _uiState.update {
                        it.copy(
                            checking = false,
                            health = null,
                            healthError = throwable.toUserMessage()
                        )
                    }
                }
        }
    }

    fun dismissNotice() {
        _uiState.update { it.copy(savedNotice = null) }
    }
}
