/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.ui.components

import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import com.canforge.app.R

/** Visual tone of a [StatusChip]. */
enum class ChipTone { POSITIVE, NEUTRAL, NEGATIVE, WARNING }

/** Compact pill used for connection, ECU, DTC and range states. */
@Composable
fun StatusChip(
    text: String,
    tone: ChipTone = ChipTone.NEUTRAL,
    modifier: Modifier = Modifier
) {
    val colorScheme = MaterialTheme.colorScheme
    val amber = if (colorScheme.background.luminance() > 0.5f) {
        Color(0xFFB45309)
    } else {
        Color(0xFFFBBF24)
    }
    val (container, content) = when (tone) {
        ChipTone.POSITIVE ->
            colorScheme.primary.copy(alpha = 0.18f) to colorScheme.primary
        ChipTone.NEGATIVE ->
            colorScheme.error.copy(alpha = 0.18f) to colorScheme.error
        ChipTone.WARNING ->
            amber.copy(alpha = 0.18f) to amber
        ChipTone.NEUTRAL ->
            colorScheme.surfaceVariant to colorScheme.onSurfaceVariant
    }
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(percent = 50),
        color = container,
        contentColor = content
    ) {
        Text(
            text = text,
            style = MaterialTheme.typography.labelSmall,
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 3.dp)
        )
    }
}

/** Connection indicator derived from the WebSocket state. */
@Composable
fun ConnectionChip(
    connected: Boolean,
    connecting: Boolean = false,
    modifier: Modifier = Modifier
) {
    when {
        connected -> StatusChip(
            text = stringResource(R.string.status_connected),
            tone = ChipTone.POSITIVE,
            modifier = modifier
        )
        connecting -> StatusChip(
            text = stringResource(R.string.status_connecting),
            tone = ChipTone.WARNING,
            modifier = modifier
        )
        else -> StatusChip(
            text = stringResource(R.string.status_offline),
            tone = ChipTone.NEGATIVE,
            modifier = modifier
        )
    }
}
