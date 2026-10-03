/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.ui.components

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import com.canforge.app.ui.theme.CodeStyle

/** Monospace rendering of a raw hex payload (e.g. "10 27 00 00 …"). */
@Composable
fun HexPayload(
    dataHex: String,
    modifier: Modifier = Modifier
) {
    Text(
        text = dataHex.ifBlank { "—" },
        style = CodeStyle,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = modifier
    )
}
