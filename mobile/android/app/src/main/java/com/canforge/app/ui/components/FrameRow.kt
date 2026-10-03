/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.ui.components

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowDownward
import androidx.compose.material.icons.filled.ArrowUpward
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import com.canforge.app.data.Direction
import com.canforge.app.data.Frame
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** One row in a frame list: direction, id, payload and timestamp. */
@Composable
fun FrameRow(
    frame: Frame,
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null
) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .then(if (onClick != null) Modifier.clickable(onClick = onClick) else Modifier)
            .padding(horizontal = 16.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        val isTx = frame.direction == Direction.TX
        Icon(
            imageVector = if (isTx) Icons.Filled.ArrowUpward else Icons.Filled.ArrowDownward,
            contentDescription = if (isTx) "TX" else "RX",
            tint = if (isTx) {
                MaterialTheme.colorScheme.secondary
            } else {
                MaterialTheme.colorScheme.tertiary
            },
            modifier = Modifier.size(18.dp)
        )
        Spacer(modifier = Modifier.width(12.dp))
        Column(
            modifier = Modifier.weight(1f),
            verticalArrangement = Arrangement.spacedBy(2.dp)
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    text = frame.canIdHex.ifBlank {
                        String.format(Locale.US, "0x%03X", frame.canId)
                    },
                    style = MaterialTheme.typography.titleSmall,
                    fontFamily = FontFamily.Monospace
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text(
                    text = "DLC ${frame.dlc}",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            HexPayload(dataHex = frame.dataHex)
        }
        Spacer(modifier = Modifier.width(8.dp))
        Text(
            text = formatTimestamp(frame.timestamp),
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

/** Formats epoch seconds as local wall-clock time with milliseconds. */
internal fun formatTimestamp(timestampSeconds: Double): String {
    val millis = (timestampSeconds * 1000.0).toLong()
    return SimpleDateFormat("HH:mm:ss.SSS", Locale.US).format(Date(millis))
}
