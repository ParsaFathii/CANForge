/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app

import android.app.Application
import com.canforge.app.data.CanRepository
import com.canforge.app.data.LiveCanRepository

/**
 * Application entry point. Kept intentionally light: it only exposes the
 * process-wide [CanRepository] which is created lazily on first access.
 */
class CanForgeApp : Application() {

    val repository: CanRepository by lazy {
        LiveCanRepository(PrefsBaseUrlStore(this))
    }
}
