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
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.canforge.app.R
import com.canforge.app.data.DecodedSignal
import com.canforge.app.data.Direction
import com.canforge.app.ui.components.ChipTone
import com.canforge.app.ui.components.MessageBanner
import com.canforge.app.ui.components.SectionHeader
import com.canforge.app.ui.components.StatusChip
import com.canforge.app.ui.rememberRepository
import com.canforge.app.ui.theme.CodeStyle
import com.canforge.app.vm.FrameDetailUiState
import com.canforge.app.vm.FrameDetailViewModel
import java.util.Locale

@Composable
fun FrameDetailRoute(
    canId: Long,
    dataArg: String,
    dlc: Int,
    direction: Direction,
    timestamp: Double
) {
    val repository = rememberRepository()
    val viewModel: FrameDetailViewModel = viewModel(
        key = "frame_${canId}_$timestamp",
        factory = viewModelFactory {
            initializer {
                FrameDetailViewModel(
                    repository = repository,
                    canId = canId,
                    dataArg = dataArg,
                    dlc = dlc,
                    direction = direction,
                    timestamp = timestamp
                )
            }
        }
    )
    val state by viewModel.uiState.collectAsState()
    FrameDetailScreen(state = state, onRetry = viewModel::decode)
}

@Composable
fun FrameDetailScreen(
    state: FrameDetailUiState,
    onRetry: () -> Unit,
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
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = "Frame ${state.canIdHex}",
                        style = MaterialTheme.typography.headlineSmall,
                        fontWeight = FontWeight.Bold,
                        fontFamily = FontFamily.Monospace
                    )
                    Text(
                        text = "ID ${state.canId} · DLC ${state.dlc} · ${state.direction.name}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                StatusChip(
                    text = state.direction.name,
                    tone = if (state.direction == Direction.TX) {
                        ChipTone.POSITIVE
                    } else {
                        ChipTone.NEUTRAL
                    }
                )
            }
        }

        // Raw frame
        item { SectionHeader(title = stringResource(R.string.section_raw_frame)) }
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
                    LabeledValue(label = "CAN ID", value = "${state.canIdHex} (${state.canId})")
                    LabeledValue(label = "DLC", value = state.dlc.toString())
                    LabeledValue(
                        label = "Direction",
                        value = if (state.direction == Direction.TX) "tx (transmit)" else "rx (receive)"
                    )
                    LabeledValue(
                        label = "Timestamp",
                        value = String.format(Locale.US, "%.3f s", state.timestamp)
                    )
                    LabeledValue(
                        label = "Data (${state.dataBytes.size} bytes)",
                        value = state.dataHex.ifBlank { "—" }
                    )
                }
            }
        }

        // Decoded signals
        item { SectionHeader(title = stringResource(R.string.section_decoded_signals)) }
        when {
            state.loading -> {
                item {
                    Row(
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        CircularProgressIndicator(modifier = Modifier.padding(2.dp))
                        Text(
                            text = "Decoding…",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }

            state.error != null -> {
                item {
                    MessageBanner(
                        text = state.error!!,
                        isError = true,
                        actionLabel = stringResource(R.string.action_retry),
                        onAction = onRetry
                    )
                }
            }

            state.decode != null -> {
                item {
                    Text(
                        text = "Message: ${state.decode!!.message}",
                        style = MaterialTheme.typography.titleSmall,
                        color = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp)
                    )
                }
                if (state.decode!!.signals.isEmpty()) {
                    item {
                        Text(
                            text = "No signals decoded for this frame.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp)
                        )
                    }
                } else {
                    items(state.decode!!.signals) { signal ->
                        SignalRow(signal = signal)
                        HorizontalDivider(
                            modifier = Modifier.padding(horizontal = 16.dp),
                            color = MaterialTheme.colorScheme.surfaceVariant
                        )
                    }
                }
            }

            else -> {
                item {
                    Text(
                        text = "Not decoded yet.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp)
                    )
                }
            }
        }
    }
}

@Composable
private fun LabeledValue(label: String, value: String) {
    Row(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(end = 16.dp)
        )
        Text(
            text = value,
            style = CodeStyle,
            color = MaterialTheme.colorScheme.onSurface
        )
    }
}

@Composable
private fun SignalRow(signal: DecodedSignal) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(2.dp)
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                text = signal.name,
                style = MaterialTheme.typography.titleSmall,
                modifier = Modifier.weight(1f)
            )
            StatusChip(
                text = if (signal.inRange) "in range" else "out of range",
                tone = if (signal.inRange) ChipTone.POSITIVE else ChipTone.WARNING
            )
        }
        Text(
            text = "${formatValue(signal.physicalValue)} ${signal.unit}".trim(),
            style = MaterialTheme.typography.headlineSmall,
            color = MaterialTheme.colorScheme.primary
        )
        Text(
            text = "raw ${formatValue(signal.rawValue)}",
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

/** Renders doubles without a trailing ".0" when the value is integral. */
private fun formatValue(value: Double): String =
    if (value == value.toLong().toDouble()) {
        value.toLong().toString()
    } else {
        String.format(Locale.US, "%.3f", value)
    }
