import React from 'react'
import { Outlet, NavLink } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import clsx from 'clsx'
import { Cpu, Gauge, Leaf, Lightbulb, ScanLine, Sprout } from 'lucide-react'
import { apiClient } from '../api/client'
import { FeedProvider, FeedToggle } from './FeedMode'
import { isNative } from '../api/nativeCamera'

const allNavItems = [
  { to: '/dashboard', label: 'Overview', icon: Gauge },
  { to: '/sensors', label: 'Sensors', icon: Sprout },
  { to: '/cv', label: 'Leaf scan', icon: ScanLine },
  { to: '/recommendations', label: 'Advisor', icon: Lightbulb },
  { to: '/crops', label: 'Crops', icon: Leaf },
  { to: '/hardware', label: 'Hardware', icon: Cpu },
]

// The 3D hardware view is a desktop/demo page; the Android app leaves it out.
const navItems = isNative() ? allNavItems.filter((n) => n.to !== '/hardware') : allNavItems

export const PLANT_ID = 'plant_01'
export const CROP_ID = 'tomato'

function Wordmark() {
  return (
    <div className="flex items-center gap-2.5">
      {/* Three leaflets: the tomato compound leaf, drawn as geometry */}
      <svg width="30" height="30" viewBox="0 0 30 30" aria-hidden="true">
        <path d="M15 4c4 3 4.6 8 0 12-4.6-4-4-9 0-12z" fill="#141814" />
        <path d="M5 15c4.8-1 9 1.6 10 6.6-4.8 1.2-9.2-1.4-10-6.6z" fill="#141814" />
        <path d="M25 15c-4.8-1-9 1.6-10 6.6 4.8 1.2 9.2-1.4 10-6.6z" fill="#22C55E" />
        <path d="M15 16v10" stroke="#141814" strokeWidth="2" strokeLinecap="round" />
      </svg>
      <span className="text-[17px] font-bold tracking-display text-ink">DeepCrop</span>
    </div>
  )
}

function ApiStatus() {
  const { isSuccess, isError, isLoading } = useQuery({
    queryKey: ['health'],
    queryFn: async () => (await apiClient.get('/health')).data,
    refetchInterval: 15_000,
    retry: false,
  })
  const label = isLoading ? 'Connecting…' : isSuccess ? 'API online' : 'API offline'
  return (
    <span className={clsx('chip', isError ? 'bg-alert-field text-alert' : 'bg-card text-muted')}>
      <span className={clsx('h-1.5 w-1.5 rounded-full', isError ? 'bg-alert' : isSuccess ? 'bg-leaf' : 'bg-faint')} />
      {label}
    </span>
  )
}

export default function Layout() {
  return (
    <FeedProvider>
    <div className="min-h-screen bg-canvas">
      <header className="sticky top-0 z-20 bg-canvas/95 pt-[env(safe-area-inset-top)] backdrop-blur-sm">
        <div className="mx-auto flex max-w-[1520px] flex-wrap items-center justify-between gap-x-6 gap-y-3 px-4 py-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-4">
            <Wordmark />
            <FeedToggle />
          </div>

          <nav aria-label="Main" className="hidden md:block">
            <ul className="flex w-max gap-1 rounded-full bg-shell p-1">
              {navItems.map(({ to, label }) => (
                <li key={to}>
                  <NavLink
                    to={to}
                    className={({ isActive }) =>
                      clsx(
                        'block rounded-full px-2 py-2 text-[13px] font-medium transition-colors sm:px-4 sm:text-sm',
                        isActive ? 'bg-card text-ink shadow-card' : 'text-muted hover:text-ink'
                      )
                    }
                  >
                    {label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>

          <div className="flex items-center gap-2">
            <span className="chip bg-card text-ink">
              Tomato <span className="text-faint">·</span> <span className="num">{PLANT_ID}</span>
            </span>
            <ApiStatus />
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-[1520px] px-4 pb-24 sm:px-6 md:pb-10 lg:px-8">
        <Outlet />
      </main>

      {/* Phone navigation: bottom tab bar, clear of the system gesture area */}
      <nav
        aria-label="Main"
        className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-canvas/95 backdrop-blur-sm md:hidden"
        style={{ paddingBottom: 'env(safe-area-inset-bottom)' }}
      >
        <ul className="grid" style={{ gridTemplateColumns: `repeat(${navItems.length}, minmax(0, 1fr))` }}>
          {navItems.map(({ to, label, icon: Icon }) => (
            <li key={to}>
              <NavLink
                to={to}
                className={({ isActive }) =>
                  clsx('flex flex-col items-center gap-0.5 py-2 text-[10px] font-medium', isActive ? 'text-ink' : 'text-faint')
                }
              >
                <Icon size={20} aria-hidden="true" />
                {label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
    </div>
    </FeedProvider>
  )
}
