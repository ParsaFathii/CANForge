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
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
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
import com.canforge.app.data.Frame
import com.canforge.app.ui.components.ChipTone
import com.canforge.app.ui.components.ConnectionChip
import com.canforge.app.ui.components.FrameRow
import com.canforge.app.ui.components.MessageBanner
import com.canforge.app.ui.components.SectionHeader
import com.canforge.app.ui.components.StatCard
import com.canforge.app.ui.components.StatusChip
import com.canforge.app.ui.rememberRepository
import com.canforge.app.vm.DashboardUiState
import com.canforge.app.vm.DashboardViewModel
import java.util.Locale

@Composable
fun DashboardRoute(onFrameClick: (Frame) -> Unit) {
    val repository = rememberRepository()
    val viewModel: DashboardViewModel = viewModel(
        factory = viewModelFactory {
            initializer { DashboardViewModel(repository) }
        }
    )
    val state by viewModel.uiState.collectAsState()
    DashboardScreen(
        state = state,
        onStart = viewModel::startSimulation,
        onStop = viewModel::stopSimulation,
        onRefresh = viewModel::refresh,
        onFrameClick = onFrameClick,
        onDismissNotice = viewModel::consumeNotice,
        onDismissError = viewModel::dismissError
    )
}

@Composable
fun DashboardScreen(
    state: DashboardUiState,
    onStart: () -> Unit,
    onStop: () -> Unit,
    onRefresh: () -> Unit,
    onFrameClick: (Frame) -> Unit,
    onDismissNotice: () -> Unit,
    onDismissError: () -> Unit,
    modifier: Modifier = Modifier
) {
    LazyColumn(
        modifier = modifier.fillMaxSize(),
        contentPadding = PaddingValues(bottom = 16.dp)
    ) {
        // Title + connection indicator
        item {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = stringResource(R.string.app_name),
                        style = MaterialTheme.typography.headlineSmall,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        text = stringResource(R.string.dashboard_subtitle),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                ConnectionChip(connected = state.connected, connecting = state.connecting)
            }
        }

        if (state.error != null) {
            item {
                MessageBanner(
                    text = state.error!!,
                    isError = true,
                    actionLabel = stringResource(R.string.action_retry),
                    onAction = {
                        onDismissError()
                        onRefresh()
                    }
                )
            }
        }
        if (state.notice != null) {
            item {
                MessageBanner(
                    text = state.notice!!,
                    isError = false,
                    actionLabel = stringResource(R.string.action_dismiss),
                    onAction = onDismissNotice
                )
            }
        }

        // Simulation controls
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
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            text = stringResource(R.string.section_simulation),
                            style = MaterialTheme.typography.titleMedium,
                            modifier = Modifier.weight(1f)
                        )
                        when (state.simulationRunning) {
                            true -> StatusChipRunning()
                            false -> StatusChipStopped()
                            null -> StatusChipUnknown()
                        }
                    }
                    if (state.engineMode.isNotBlank()) {
                        Text(
                            text = "Engine: ${state.engineMode}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        Button(
                            onClick = onStart,
                            enabled = !state.busy && state.simulationRunning != true,
                            modifier = Modifier.weight(1f)
                        ) {
                            Text(text = stringResource(R.string.action_start))
                        }
                        OutlinedButton(
                            onClick = onStop,
                            enabled = !state.busy && state.simulationRunning != false,
                            modifier = Modifier.weight(1f)
                        ) {
                            Text(text = stringResource(R.string.action_stop))
                        }
                    }
                    if (state.busy) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            CircularProgressIndicator(modifier = Modifier.size(20.dp))
                            Text(
                                text = stringResource(R.string.dashboard_working),
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }
            }
        }

        // KPI grid
        item {
            Column(
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    StatCard(
                        label = stringResource(R.string.kpi_fps),
                        value = formatDecimal(state.stats?.framesPerSecond),
                        modifier = Modifier.weight(1f)
                    )
                    StatCard(
                        label = stringResource(R.string.kpi_total_frames),
                        value = formatGrouped(state.stats?.totalFrames),
                        modifier = Modifier.weight(1f)
                    )
                }
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    StatCard(
                        label = stringResource(R.string.kpi_active_ecus),
                        value = state.stats?.activeEcuCount?.toString() ?: "—",
                        modifier = Modifier.weight(1f)
                    )
                    StatCard(
                        label = stringResource(R.string.kpi_utilization),
                        value = formatPercent(state.stats?.busUtilizationPct),
                        modifier = Modifier.weight(1f)
                    )
                }
            }
        }

        // Recent frames
        item {
            SectionHeader(title = stringResource(R.string.section_recent_frames))
        }
        if (state.recentFrames.isEmpty()) {
            item {
                Text(
                    text = stringResource(R.string.dashboard_waiting_frames),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp)
                )
            }
        } else {
            items(state.recentFrames) { frame ->
                FrameRow(frame = frame, onClick = { onFrameClick(frame) })
            }
        }
    }
}

@Composable
private fun StatusChipRunning() {
    StatusChip(
        text = stringResource(R.string.status_running),
        tone = ChipTone.POSITIVE
    )
}

@Composable
private fun StatusChipStopped() {
    StatusChip(
        text = stringResource(R.string.status_stopped),
        tone = ChipTone.NEUTRAL
    )
}

@Composable
private fun StatusChipUnknown() {
    StatusChip(
        text = stringResource(R.string.status_unknown),
        tone = ChipTone.WARNING
    )
}

private fun formatDecimal(value: Double?): String =
    if (value == null) "—" else String.format(Locale.US, "%.1f", value)

private fun formatGrouped(value: Long?): String =
    if (value == null) "—" else String.format(Locale.US, "%,d", value)

private fun formatPercent(value: Double?): String =
    if (value == null) "—" else String.format(Locale.US, "%.3f%%", value)
