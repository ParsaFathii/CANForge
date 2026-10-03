// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import { NavLink } from 'react-router-dom'
import { PanelLeftClose, PanelLeftOpen, X } from 'lucide-react'
import BrandMark from '@/components/layout/BrandMark'
import { NAV_ITEMS } from '@/components/layout/nav'

export interface SidebarProps {
  mobileOpen: boolean
  collapsed: boolean
  onMobileClose: () => void
  onToggleCollapse: () => void
}

/**
 * Fixed sidebar navigation. Collapses to an icon rail on desktop
 * (toggle button) and becomes an overlay drawer below the lg breakpoint.
 */
export function Sidebar({
  mobileOpen,
  collapsed,
  onMobileClose,
  onToggleCollapse,
}: SidebarProps): React.JSX.Element {
  const showLabels = !collapsed

  const nav = (
    <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4" aria-label="Main navigation">
      {NAV_ITEMS.map((item) => {
        const Icon = item.icon
        return (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            title={item.label}
            className={({ isActive }) =>
              `nav-item ${isActive ? 'nav-item-active' : ''} ${showLabels ? '' : 'justify-center px-2'}`
            }
            onClick={onMobileClose}
          >
            <Icon className="size-4.5 shrink-0" aria-hidden />
            {showLabels && <span className="truncate">{item.label}</span>}
          </NavLink>
        )
      })}
    </nav>
  )

  const brand = (
    <div className="flex items-center gap-2.5 border-b border-line px-4 py-4">
      <BrandMark className="size-9 shrink-0 text-accent" />
      {showLabels && (
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-bold tracking-tight">CANForge</p>
          <p className="truncate text-[11px] text-muted">CAN Bus Laboratory</p>
        </div>
      )}
      <button
        type="button"
        className="btn btn-ghost ml-auto hidden size-8 p-0 lg:inline-flex"
        onClick={onToggleCollapse}
        aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
      >
        {collapsed ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
      </button>
      <button
        type="button"
        className="btn btn-ghost ml-auto size-8 p-0 lg:hidden"
        onClick={onMobileClose}
        aria-label="Close navigation"
      >
        <X className="size-4" />
      </button>
    </div>
  )

  const footer = (
    <div className="border-t border-line px-4 py-3 text-[11px] leading-4 text-muted">
      {showLabels ? (
        <>
          <p className="mono">v1.0.0 · Apache-2.0</p>
          <p className="mt-1">© 2026 Parsa Fathi · educational simulator</p>
        </>
      ) : (
        <p className="mono text-center">v1.0</p>
      )}
    </div>
  )

  return (
    <>
      {/* Desktop rail */}
      <aside
        className={`fixed inset-y-0 left-0 z-30 hidden flex-col border-r border-line bg-panel transition-[width] duration-200 lg:flex ${
          collapsed ? 'w-[4.75rem]' : 'w-64'
        }`}
      >
        {brand}
        {nav}
        {footer}
      </aside>

      {/* Mobile drawer */}
      <div
        className={`fixed inset-0 z-40 lg:hidden ${mobileOpen ? '' : 'pointer-events-none'}`}
        aria-hidden={!mobileOpen}
      >
        <div
          className={`absolute inset-0 bg-black/50 backdrop-blur-[2px] transition-opacity duration-200 ${
            mobileOpen ? 'opacity-100' : 'opacity-0'
          }`}
          onClick={onMobileClose}
        />
        <aside
          className={`absolute inset-y-0 left-0 flex w-72 max-w-[85%] flex-col border-r border-line bg-panel transition-transform duration-200 ${
            mobileOpen ? 'translate-x-0' : '-translate-x-full'
          }`}
        >
          {brand}
          {nav}
          {footer}
        </aside>
      </div>
    </>
  )
}

export default Sidebar
