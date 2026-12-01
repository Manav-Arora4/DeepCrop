import React, { createContext, useContext, useEffect, useState } from 'react'
import clsx from 'clsx'
import type { DataSource } from '../api/sensors'

// Which sensor feed every page shows: the ESP32's live data, or the simulator's.
// The two are stored apart (data_source) and never mixed on screen.
const FeedContext = createContext<{ source: DataSource; setSource: (s: DataSource) => void }>({
  source: 'real',
  setSource: () => {},
})

const STORAGE_KEY = 'deepcrop.feed'

export function FeedProvider({ children }: { children: React.ReactNode }) {
  const [source, setSource] = useState<DataSource>(() =>
    localStorage.getItem(STORAGE_KEY) === 'simulated' ? 'simulated' : 'real'
  )
  useEffect(() => localStorage.setItem(STORAGE_KEY, source), [source])
  return <FeedContext.Provider value={{ source, setSource }}>{children}</FeedContext.Provider>
}

export function useFeedSource() {
  return useContext(FeedContext).source
}

// Off = live ESP32 feed, on = simulated feed
export function FeedToggle() {
  const { source, setSource } = useContext(FeedContext)
  const on = source === 'simulated'
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      onClick={() => setSource(on ? 'real' : 'simulated')}
      className={clsx(
        'flex items-center gap-2 rounded-full py-1.5 pl-1.5 pr-3 text-[13px] font-semibold transition-colors',
        on ? 'bg-warn-field text-warn' : 'bg-shell text-muted hover:text-ink'
      )}
    >
      <span className={clsx('relative h-5 w-9 rounded-full transition-colors', on ? 'bg-warn' : 'bg-faint')}>
        <span
          className={clsx(
            'absolute left-0 top-0.5 h-4 w-4 rounded-full bg-white shadow transition-transform',
            on ? 'translate-x-[18px]' : 'translate-x-0.5'
          )}
        />
      </span>
      {on ? 'Simulated feed' : 'Live feed'}
    </button>
  )
}
