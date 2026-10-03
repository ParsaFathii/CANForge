/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.ui.screens

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Pause
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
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
import com.canforge.app.data.Direction
import com.canforge.app.data.Frame
import com.canforge.app.ui.components.ConnectionChip
import com.canforge.app.ui.components.FrameRow
import com.canforge.app.ui.components.MessageBanner
import com.canforge.app.ui.rememberRepository
import com.canforge.app.vm.MonitorUiState
import com.canforge.app.vm.MonitorViewModel

@Composable
fun MonitorRoute(onFrameClick: (Frame) -> Unit) {
    val repository = rememberRepository()
    val viewModel: MonitorViewModel = viewModel(
        factory = viewModelFactory {
            initializer { MonitorViewModel(repository) }
        }
    )
    val state by viewModel.uiState.collectAsState()
    LiveMonitorScreen(
        state = state,
        onTogglePause = viewModel::togglePause,
        onCanIdFilterChange = viewModel::setCanIdFilter,
        onDirectionFilterChange = viewModel::setDirectionFilter,
        onFrameClick = onFrameClick,
        onDismissError = viewModel::dismissError
    )
}

@Composable
fun LiveMonitorScreen(
    state: MonitorUiState,
    onTogglePause: () -> Unit,
    onCanIdFilterChange: (String) -> Unit,
    onDirectionFilterChange: (Direction?) -> Unit,
    onFrameClick: (Frame) -> Unit,
    onDismissError: () -> Unit,
    modifier: Modifier = Modifier
) {
    Column(modifier = modifier.fillMaxSize()) {
        // Title + connection + pause toggle
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = stringResource(R.string.monitor_title),
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.weight(1f)
            )
            ConnectionChip(connected = state.connected)
            IconButton(onClick = onTogglePause) {
                if (state.paused) {
                    Icon(
                        imageVector = Icons.Filled.PlayArrow,
                        contentDescription = stringResource(R.string.nav_monitor)
                    )
                } else {
                    Icon(
                        imageVector = Icons.Filled.Pause,
                        contentDescription = stringResource(R.string.nav_monitor)
                    )
                }
            }
        }

        // CAN-ID filter
        OutlinedTextField(
            value = state.canIdFilterText,
            onValueChange = onCanIdFilterChange,
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp),
            singleLine = true,
            label = { Text(text = stringResource(R.string.monitor_filter_label)) },
            isError = state.canIdFilterInvalid,
            supportingText = {
                if (state.canIdFilterInvalid) {
                    Text(text = stringResource(R.string.monitor_filter_invalid))
                } else {
                    Text(text = stringResource(R.string.monitor_filter_support))
                }
            }
        )

        // Direction filter chips
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .horizontalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            FilterChip(
                selected = state.directionFilter == null,
                onClick = { onDirectionFilterChange(null) },
                label = { Text(text = stringResource(R.string.monitor_filter_all)) }
            )
            FilterChip(
                selected = state.directionFilter == Direction.TX,
                onClick = { onDirectionFilterChange(Direction.TX) },
                label = { Text(text = Direction.TX.name) }
            )
            FilterChip(
                selected = state.directionFilter == Direction.RX,
                onClick = { onDirectionFilterChange(Direction.RX) },
                label = { Text(text = Direction.RX.name) }
            )
        }

        if (!state.connected) {
            MessageBanner(
                text = stringResource(R.string.monitor_offline_banner),
                isError = true
            )
        }
        if (state.error != null) {
            MessageBanner(
                text = state.error!!,
                isError = true,
                actionLabel = stringResource(R.string.action_dismiss),
                onAction = onDismissError
            )
        }

        Text(
            text = stringResource(
                R.string.monitor_showing_counts,
                state.visibleFrames.size,
                state.bufferedCount
            ),
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp)
        )

        if (state.visibleFrames.isEmpty()) {
            Text(
                text = stringResource(R.string.monitor_empty),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 24.dp)
            )
        } else {
            LazyColumn(modifier = Modifier.weight(1f)) {
                itemsIndexed(state.visibleFrames) { _, frame ->
                    FrameRow(frame = frame, onClick = { onFrameClick(frame) })
                }
            }
        }
    }
}
