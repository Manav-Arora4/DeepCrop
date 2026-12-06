import { useEffect, useState, type FormEvent } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { AUTH_EVENT, getApiKey, setApiKey } from '../api/client'

/** Asks for the access key when the backend answers 401; otherwise renders nothing. */
export default function AccessKeyGate() {
  const [open, setOpen] = useState(false)
  const [value, setValue] = useState(getApiKey())
  const qc = useQueryClient()

  useEffect(() => {
    const show = () => setOpen(true)
    window.addEventListener(AUTH_EVENT, show)
    return () => window.removeEventListener(AUTH_EVENT, show)
  }, [])

  if (!open) return null

  const submit = (e: FormEvent) => {
    e.preventDefault()
    setApiKey(value)
    setOpen(false)
    qc.invalidateQueries()
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-2xl bg-white p-6 shadow-xl">
        <h2 className="text-lg font-semibold">Access key required</h2>
        <p className="text-sm text-gray-600">
          This DeepCrop server needs an access key. Enter the APP_API_KEY configured on the backend.
        </p>
        <input
          type="password"
          autoFocus
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder="Access key"
          className="w-full rounded-lg border border-gray-300 px-3 py-2"
        />
        <button type="submit" className="w-full rounded-lg bg-green-700 px-4 py-2 font-medium text-white">
          Save and retry
        </button>
      </form>
    </div>
  )
}
