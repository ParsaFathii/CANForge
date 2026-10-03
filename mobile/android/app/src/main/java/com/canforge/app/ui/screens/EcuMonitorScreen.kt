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
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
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
import com.canforge.app.data.EcuInfo
import com.canforge.app.ui.components.ChipTone
import com.canforge.app.ui.components.ConnectionChip
import com.canforge.app.ui.components.MessageBanner
import com.canforge.app.ui.components.StatusChip
import com.canforge.app.ui.rememberRepository
import com.canforge.app.ui.theme.CodeStyle
import com.canforge.app.vm.EcuUiState
import com.canforge.app.vm.EcuViewModel
import java.util.Locale

@Composable
fun EcuRoute() {
    val repository = rememberRepository()
    val viewModel: EcuViewModel = viewModel(
        factory = viewModelFactory {
            initializer { EcuViewModel(repository) }
        }
    )
    val state by viewModel.uiState.collectAsState()
    EcuMonitorScreen(state = state, onRefresh = viewModel::refresh)
}

@Composable
fun EcuMonitorScreen(
    state: EcuUiState,
    onRefresh: () -> Unit,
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
                    text = stringResource(R.string.ecu_title),
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.weight(1f)
                )
                ConnectionChip(connected = state.connected)
                IconButton(onClick = onRefresh) {
                    Icon(
                        imageVector = Icons.Filled.Refresh,
                        contentDescription = stringResource(R.string.action_refresh)
                    )
                }
            }
        }

        if (state.error != null) {
            item {
                MessageBanner(
                    text = state.error!!,
                    isError = true,
                    actionLabel = stringResource(R.string.action_retry),
                    onAction = onRefresh
                )
            }
        }

        if (state.loading && state.ecus.isEmpty()) {
            item {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(24.dp),
                    horizontalArrangement = Arrangement.Center,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    CircularProgressIndicator()
                }
            }
        } else if (state.ecus.isEmpty() && state.error == null) {
            item {
                Text(
                    text = stringResource(R.string.ecu_no_ecus),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp)
                )
            }
        } else {
            items(state.ecus) { ecu ->
                EcuCard(ecu = ecu)
            }
        }
    }
}

@Composable
private fun EcuCard(ecu: EcuInfo) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 6.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surfaceVariant
        )
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = ecu.name,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        text = "${ecu.bus} · base ${ecu.baseCanId.ifBlank { "—" }}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                StatusChip(text = ecu.status, tone = statusTone(ecu.status))
            }
            Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                Text(
                    text = String.format(Locale.US, "TX %,d", ecu.txCount),
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.secondary
                )
                Text(
                    text = String.format(Locale.US, "RX %,d", ecu.rxCount),
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.tertiary
                )
            }
            if (ecu.periodicMessages.isNotEmpty()) {
                Text(
                    text = "Periodic messages",
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                ecu.periodicMessages.forEach { message ->
                    Text(
                        text = "0x${message.canId.toString(16).uppercase()} · " +
                            "${message.dlc} B · ${message.periodMs} ms · ${message.pattern}",
                        style = CodeStyle,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }
    }
}

@Composable
private fun statusTone(status: String): ChipTone = when (status.lowercase()) {
    "online", "running" -> ChipTone.POSITIVE
    "offline", "error", "fault" -> ChipTone.NEGATIVE
    "idle", "stopped" -> ChipTone.NEUTRAL
    else -> ChipTone.NEUTRAL
}
