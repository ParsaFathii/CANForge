/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.ui.screens

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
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
import com.canforge.app.data.Dtc
import com.canforge.app.data.api.DiagnosticsService
import com.canforge.app.ui.components.ChipTone
import com.canforge.app.ui.components.ConnectionChip
import com.canforge.app.ui.components.MessageBanner
import com.canforge.app.ui.components.SectionHeader
import com.canforge.app.ui.components.StatusChip
import com.canforge.app.ui.rememberRepository
import com.canforge.app.vm.DiagnosticsUiState
import com.canforge.app.vm.DiagnosticsViewModel

@Composable
fun DiagnosticsRoute() {
    val repository = rememberRepository()
    val viewModel: DiagnosticsViewModel = viewModel(
        factory = viewModelFactory {
            initializer { DiagnosticsViewModel(repository) }
        }
    )
    val state by viewModel.uiState.collectAsState()
    DiagnosticsScreen(
        state = state,
        onSelectEcu = viewModel::selectEcu,
        onDidChange = viewModel::setDid,
        onIdentify = viewModel::identify,
        onReadData = viewModel::readData,
        onReadDtcs = viewModel::readDtcs,
        onClear = viewModel::clearDtcs,
        onDismissError = viewModel::dismissError,
        onDismissClearedInfo = viewModel::dismissClearedInfo
    )
}

@Composable
fun DiagnosticsScreen(
    state: DiagnosticsUiState,
    onSelectEcu: (String) -> Unit,
    onDidChange: (String) -> Unit,
    onIdentify: () -> Unit,
    onReadData: () -> Unit,
    onReadDtcs: () -> Unit,
    onClear: () -> Unit,
    onDismissError: () -> Unit,
    onDismissClearedInfo: () -> Unit,
    modifier: Modifier = Modifier
) {
    LazyColumn(
        modifier = modifier.fillMaxSize(),
        contentPadding = PaddingValues(bottom = 16.dp)
    ) {
        item {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = stringResource(R.string.diag_title),
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.weight(1f)
                )
                ConnectionChip(connected = state.connected)
            }
        }

        // Educational / simulation-only notice
        item {
            MessageBanner(
                text = stringResource(R.string.diag_notice),
                isError = false
            )
        }

        if (state.error != null) {
            item {
                MessageBanner(
                    text = state.error!!,
                    isError = true,
                    actionLabel = stringResource(R.string.action_dismiss),
                    onAction = onDismissError
                )
            }
        }
        if (state.clearedInfo != null) {
            item {
                MessageBanner(
                    text = state.clearedInfo!!,
                    isError = false,
                    actionLabel = stringResource(R.string.action_dismiss),
                    onAction = onDismissClearedInfo
                )
            }
        }

        // ECU picker
        item { SectionHeader(title = stringResource(R.string.section_ecus)) }
        item {
            if (state.ecus.isEmpty()) {
                Text(
                    text = stringResource(R.string.diag_no_ecus),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp)
                )
            } else {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .horizontalScroll(rememberScrollState())
                        .padding(horizontal = 16.dp, vertical = 4.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    state.ecus.forEach { ecu ->
                        FilterChip(
                            selected = state.selectedEcu == ecu.name,
                            onClick = { onSelectEcu(ecu.name) },
                            label = { Text(text = ecu.name) }
                        )
                    }
                }
            }
        }

        // Service actions
        item { SectionHeader(title = stringResource(R.string.section_services)) }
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
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(
                            onClick = onIdentify,
                            enabled = state.selectedEcu != null && !state.busy,
                            modifier = Modifier.weight(1f)
                        ) {
                            Text(text = stringResource(R.string.action_identify))
                        }
                        OutlinedButton(
                            onClick = onReadDtcs,
                            enabled = state.selectedEcu != null && !state.busy,
                            modifier = Modifier.weight(1f)
                        ) {
                            Text(text = stringResource(R.string.action_read_dtcs))
                        }
                    }
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        OutlinedTextField(
                            value = state.didInput,
                            onValueChange = onDidChange,
                            modifier = Modifier.weight(1f),
                            singleLine = true,
                            label = { Text(text = stringResource(R.string.diag_did_label)) },
                            supportingText = {
                                Text(text = stringResource(R.string.diag_did_hint))
                            }
                        )
                        Button(
                            onClick = onReadData,
                            enabled = state.selectedEcu != null && !state.busy
                        ) {
                            Text(text = stringResource(R.string.action_read_data))
                        }
                    }
                    if (state.busy) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            CircularProgressIndicator(
                                modifier = Modifier.padding(2.dp)
                            )
                            Text(
                                text = stringResource(R.string.diag_busy),
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }
            }
        }

        // Results
        val result = state.result
        if (result != null) {
            when (result.service) {
                DiagnosticsService.IDENTIFY -> {
                    item { SectionHeader(title = stringResource(R.string.section_identification)) }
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
                                verticalArrangement = Arrangement.spacedBy(6.dp)
                            ) {
                                DetailLine("ECU", result.ecu)
                                DetailLine("Part number", result.identify?.partNumber)
                                DetailLine("Serial number", result.identify?.serialNumber)
                                DetailLine("Synthetic VIN", result.identify?.syntheticVin)
                            }
                        }
                    }
                }

                DiagnosticsService.READ_DATA -> {
                    item { SectionHeader(title = stringResource(R.string.section_read_data)) }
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
                                verticalArrangement = Arrangement.spacedBy(6.dp)
                            ) {
                                DetailLine("ECU", result.ecu)
                                DetailLine("DID", result.did)
                                DetailLine(
                                    label = "Value",
                                    value = listOf(result.value, result.unit)
                                        .filterNotNull()
                                        .joinToString(" ")
                                        .ifBlank { null }
                                )
                            }
                        }
                    }
                }

                DiagnosticsService.READ_DTC -> {
                    item { SectionHeader(title = stringResource(R.string.section_dtcs)) }
                    if (result.dtcs.isEmpty()) {
                        item {
                            Text(
                                text = stringResource(R.string.diag_no_dtcs),
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp)
                            )
                        }
                    } else {
                        items(result.dtcs) { dtc ->
                            DtcRow(dtc = dtc)
                        }
                    }
                    item {
                        OutlinedButton(
                            onClick = onClear,
                            enabled = state.selectedEcu != null && !state.busy,
                            modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp)
                        ) {
                            Text(text = stringResource(R.string.action_clear_dtcs))
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun DetailLine(label: String, value: String?) {
    Row(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(end = 16.dp)
        )
        Text(
            text = value ?: "—",
            style = MaterialTheme.typography.bodyMedium
        )
    }
}

@Composable
private fun DtcRow(dtc: Dtc) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = dtc.code,
                style = MaterialTheme.typography.titleSmall
            )
            Text(
                text = dtc.description,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
        StatusChip(
            text = dtc.status,
            tone = if (dtc.status.equals("active", ignoreCase = true)) {
                ChipTone.NEGATIVE
            } else {
                ChipTone.WARNING
            }
        )
    }
}
