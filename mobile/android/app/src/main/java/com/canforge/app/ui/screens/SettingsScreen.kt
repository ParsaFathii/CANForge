/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.canforge.app.R
import com.canforge.app.ui.components.ConnectionChip
import com.canforge.app.ui.components.MessageBanner
import com.canforge.app.ui.components.SectionHeader
import com.canforge.app.ui.components.StatusChip
import com.canforge.app.ui.rememberRepository
import com.canforge.app.vm.SettingsUiState
import com.canforge.app.vm.SettingsViewModel
import java.util.Locale

@Composable
fun SettingsRoute() {
    val repository = rememberRepository()
    val viewModel: SettingsViewModel = viewModel(
        factory = viewModelFactory {
            initializer { SettingsViewModel(repository) }
        }
    )
    val state by viewModel.uiState.collectAsState()
    SettingsScreen(
        state = state,
        onBaseUrlChange = viewModel::setBaseUrlInput,
        onSave = viewModel::saveBaseUrl,
        onTestConnection = viewModel::testConnection,
        onDismissNotice = viewModel::dismissNotice
    )
}

@Composable
fun SettingsScreen(
    state: SettingsUiState,
    onBaseUrlChange: (String) -> Unit,
    onSave: () -> Unit,
    onTestConnection: () -> Unit,
    onDismissNotice: () -> Unit,
    modifier: Modifier = Modifier
) {
    LazyColumn(
        modifier = modifier.fillMaxSize(),
        contentPadding = PaddingValues(bottom = 16.dp)
    ) {
        item {
            Text(
                text = stringResource(R.string.settings_title),
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp)
            )
        }

        if (state.savedNotice != null) {
            item {
                MessageBanner(
                    text = state.savedNotice!!,
                    isError = false,
                    actionLabel = stringResource(R.string.action_dismiss),
                    onAction = onDismissNotice
                )
            }
        }

        // Server settings
        item { SectionHeader(title = stringResource(R.string.section_server)) }
        item {
            Card(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 4.dp),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.surfaceVariant
                )
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    OutlinedTextField(
                        value = state.baseUrlInput,
                        onValueChange = onBaseUrlChange,
                        modifier = Modifier.fillMaxWidth(),
                        singleLine = true,
                        label = { Text(text = stringResource(R.string.settings_base_url_label)) },
                        isError = state.saveError != null,
                        supportingText = {
                            if (state.saveError != null) {
                                Text(text = state.saveError!!)
                            } else {
                                Text(text = stringResource(R.string.settings_base_url_support))
                            }
                        }
                    )
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Button(onClick = onSave) {
                            Text(text = stringResource(R.string.action_save_reconnect))
                        }
                        OutlinedButton(
                            onClick = onTestConnection,
                            enabled = !state.checking
                        ) {
                            Text(
                                text = if (state.checking) {
                                    stringResource(R.string.settings_checking)
                                } else {
                                    stringResource(R.string.action_test_connection)
                                }
                            )
                        }
                    }
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Text(
                            text = stringResource(R.string.settings_websocket),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        ConnectionChip(connected = state.connected)
                    }
                    if (state.checking) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            CircularProgressIndicator(
                                modifier = Modifier.padding(2.dp)
                            )
                        }
                    }
                    when {
                        state.health != null -> {
                            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                DetailLine(
                                    label = "Status",
                                    value = state.health!!.status
                                )
                                DetailLine(
                                    label = "Version",
                                    value = state.health!!.version
                                )
                                DetailLine(
                                    label = "Engine",
                                    value = state.health!!.engine.mode
                                )
                                DetailLine(
                                    label = "Uptime",
                                    value = String.format(
                                        Locale.US,
                                        "%.1f s",
                                        state.health!!.uptimeS
                                    )
                                )
                            }
                        }

                        state.healthError != null -> {
                            Text(
                                text = state.healthError,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.error
                            )
                        }

                        else -> Unit
                    }
                }
            }
        }

        // About
        item { SectionHeader(title = stringResource(R.string.section_about)) }
        item {
            Card(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 4.dp),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.surfaceVariant
                )
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text(
                        text = stringResource(R.string.app_name),
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        text = stringResource(R.string.about_body),
                        style = MaterialTheme.typography.bodyMedium
                    )
                    Text(
                        text = stringResource(R.string.about_flutter_note),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = stringResource(R.string.about_license),
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }
    }
}

@Composable
private fun DetailLine(label: String, value: String) {
    Row(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(end = 16.dp)
        )
        Text(
            text = value,
            style = MaterialTheme.typography.bodyMedium
        )
    }
}
