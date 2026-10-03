/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app

import android.content.Context
import com.canforge.app.data.BaseUrlStore
import com.canforge.app.data.DEFAULT_BASE_URL

/**
 * Android-backed [BaseUrlStore]: persists the user-configured backend base
 * URL in `SharedPreferences`. Lives outside the pure data layer so that the
 * data layer stays compilable without the Android SDK.
 */
class PrefsBaseUrlStore(context: Context) : BaseUrlStore {

    private val prefs =
        context.applicationContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    override fun load(): String =
        prefs.getString(KEY_BASE_URL, null)?.takeIf { it.isNotBlank() } ?: DEFAULT_BASE_URL

    override fun save(url: String) {
        prefs.edit().putString(KEY_BASE_URL, url).apply()
    }

    private companion object {
        const val PREFS_NAME = "canforge_settings"
        const val KEY_BASE_URL = "base_url"
    }
}
