/*
 * CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
 * Copyright © 2026 Parsa Fathi
 * SPDX-License-Identifier: Apache-2.0
 */
package com.canforge.app.ui

import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Build
import androidx.compose.material.icons.filled.Dashboard
import androidx.compose.material.icons.filled.Memory
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.ShowChart
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.canforge.app.CanForgeApp
import com.canforge.app.R
import com.canforge.app.data.CanRepository
import com.canforge.app.data.Direction
import com.canforge.app.data.Frame
import com.canforge.app.ui.screens.DashboardRoute
import com.canforge.app.ui.screens.DiagnosticsRoute
import com.canforge.app.ui.screens.EcuRoute
import com.canforge.app.ui.screens.FrameDetailRoute
import com.canforge.app.ui.screens.MonitorRoute
import com.canforge.app.ui.screens.SettingsRoute

/** Route names used across the app. */
object Routes {
    const val DASHBOARD = "dashboard"
    const val MONITOR = "monitor"
    const val ECU = "ecu"
    const val DIAGNOSTICS = "diagnostics"
    const val SETTINGS = "settings"
    const val FRAME_DETAIL = "frame/{canId}/{data}/{dlc}/{direction}/{timestamp}"
}

private data class BottomNavItem(
    val route: String,
    val labelRes: Int,
    val icon: ImageVector
)

private val bottomNavItems = listOf(
    BottomNavItem(Routes.DASHBOARD, R.string.nav_dashboard, Icons.Filled.Dashboard),
    BottomNavItem(Routes.MONITOR, R.string.nav_monitor, Icons.Filled.ShowChart),
    BottomNavItem(Routes.ECU, R.string.nav_ecus, Icons.Filled.Memory),
    BottomNavItem(Routes.DIAGNOSTICS, R.string.nav_diagnostics, Icons.Filled.Build),
    BottomNavItem(Routes.SETTINGS, R.string.nav_settings, Icons.Filled.Settings)
)

private val bottomRoutes: Set<String> = bottomNavItems.map { it.route }.toSet()

/** Returns the process-wide repository owned by [CanForgeApp]. */
@Composable
fun rememberRepository(): CanRepository {
    val context = LocalContext.current
    return remember { (context.applicationContext as CanForgeApp).repository }
}

/** App scaffold: bottom navigation for top-level destinations plus a
 *  detail route (frame detail) shown without the bottom bar. */
@Composable
fun AppNavHost(navController: NavHostController = rememberNavController()) {
    val backStackEntry by navController.currentBackStackEntryAsState()
    val currentRoute = backStackEntry?.destination?.route
    val showBottomBar = currentRoute in bottomRoutes

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        bottomBar = {
            if (showBottomBar) {
                NavigationBar {
                    bottomNavItems.forEach { item ->
                        NavigationBarItem(
                            selected = currentRoute == item.route,
                            onClick = {
                                navController.navigate(item.route) {
                                    popUpTo(navController.graph.findStartDestination().id) {
                                        saveState = true
                                    }
                                    launchSingleTop = true
                                    restoreState = true
                                }
                            },
                            icon = {
                                Icon(
                                    imageVector = item.icon,
                                    contentDescription = stringResource(item.labelRes)
                                )
                            },
                            label = { Text(text = stringResource(item.labelRes)) }
                        )
                    }
                }
            }
        }
    ) { padding ->
        NavHost(
            navController = navController,
            startDestination = Routes.DASHBOARD,
            modifier = Modifier.padding(padding)
        ) {
            composable(Routes.DASHBOARD) {
                DashboardRoute(
                    onFrameClick = { frame -> navController.navigateToFrame(frame) }
                )
            }
            composable(Routes.MONITOR) {
                MonitorRoute(
                    onFrameClick = { frame -> navController.navigateToFrame(frame) }
                )
            }
            composable(Routes.FRAME_DETAIL) { entry ->
                val args = entry.arguments
                FrameDetailRoute(
                    canId = args?.getString("canId")?.toLongOrNull() ?: 0L,
                    dataArg = args?.getString("data") ?: "-",
                    dlc = args?.getString("dlc")?.toIntOrNull() ?: 0,
                    direction = args?.getString("direction")
                        ?.let { value ->
                            runCatching { Direction.valueOf(value.uppercase()) }.getOrNull()
                        }
                        ?: Direction.TX,
                    timestamp = args?.getString("timestamp")?.toDoubleOrNull() ?: 0.0
                )
            }
            composable(Routes.ECU) { EcuRoute() }
            composable(Routes.DIAGNOSTICS) { DiagnosticsRoute() }
            composable(Routes.SETTINGS) { SettingsRoute() }
        }
    }
}

/** Navigates to the frame detail route, carrying the raw frame payload. */
private fun NavHostController.navigateToFrame(frame: Frame) {
    val data = frame.dataHex.replace(" ", "").ifEmpty { "-" }
    navigate(
        "frame/${frame.canId}/$data/${frame.dlc}/" +
            "${frame.direction.name.lowercase()}/${frame.timestamp}"
    )
}
