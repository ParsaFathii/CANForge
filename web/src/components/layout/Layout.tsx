// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { useState } from 'react'
import { Outlet } from 'react-router-dom'
import Sidebar from '@/components/layout/Sidebar'
import Topbar from '@/components/layout/Topbar'

/**
 * App shell: fixed (collapsible) sidebar + sticky topbar + content area.
 * Responsive down to 375 px (sidebar becomes a drawer below the lg break).
 */
export function Layout(): React.JSX.Element {
  const [mobileOpen, setMobileOpen] = useState(false)
  const [collapsed, setCollapsed] = useState(false)

  return (
    <div className="min-h-screen">
      <Sidebar
        mobileOpen={mobileOpen}
        collapsed={collapsed}
        onMobileClose={() => {
          setMobileOpen(false)
        }}
        onToggleCollapse={() => {
          setCollapsed((value) => !value)
        }}
      />
      <div
        className={`flex min-h-screen flex-col transition-[padding] duration-200 ${
          collapsed ? 'lg:pl-[4.75rem]' : 'lg:pl-64'
        }`}
      >
        <Topbar
          onMenu={() => {
            setMobileOpen(true)
          }}
        />
        <main className="mx-auto w-full max-w-[1500px] flex-1 px-3 py-5 sm:px-5 lg:px-7">
          <Outlet />
        </main>
        <footer className="border-t border-line px-4 py-3 text-center text-[11px] leading-4 text-muted">
          CANForge — educational CAN bus simulator. Synthetic data only, not
          connected to a real vehicle. Apache-2.0 © 2026 Parsa Fathi.
        </footer>
      </div>
    </div>
  )
}

export default Layout
