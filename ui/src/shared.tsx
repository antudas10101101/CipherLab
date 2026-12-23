import { useState, useRef, useEffect, type ReactNode, type ComponentType } from 'react'
import {
  Check,
  Copy,
  Eye,
  EyeOff,
  X,
  CircleAlert,
  LoaderCircle,
  FileUp,
  FileCheck2,
  BookOpen,
  CheckCircle2,
} from 'lucide-react'

export type Icon = ComponentType<{ size?: number; className?: string; strokeWidth?: number }>
export type Pair = { public: string; private: string }
export type Result = { text: string; match?: boolean | null }
export const MiB = 1024 * 1024
export const message = (error: unknown) => (error instanceof Error ? error.message : 'Unexpected error.')
export const bytes = (s: string) => new TextEncoder().encode(s)
export function to64(raw: Uint8Array) {
  let s = ''
  for (let i = 0; i < raw.length; i += 0x4000) s += String.fromCharCode(...raw.subarray(i, i + 0x4000))
  return btoa(s)
}
export function from64(str: string) {
  const raw = atob(str)
  const data = new Uint8Array(raw.length)
  for (let i = 0; i < raw.length; i++) data[i] = raw.charCodeAt(i)
  return data
}
export function download(data: BlobPart, filename: string) {
  const url = URL.createObjectURL(new Blob([data], { type: 'application/octet-stream' }))
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 30000)
}
export async function api<T = Result>(name: string, body?: object, signal?: AbortSignal): Promise<T> {
  if (
    body &&
    'password' in body &&
    typeof body.password === 'string' &&
    bytes(body.password).length > 1024
  ) {
    throw new Error('Use a passphrase of at most 1,024 UTF-8 bytes.')
  }
  const res = await fetch('/api/' + name, {
    method: body ? 'POST' : 'GET',
    cache: 'no-store',
    signal,
    headers: body ? { 'X-CipherLab': '1', 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  }).catch((e) => {
    if (e.name === 'AbortError') throw e
    throw new Error('Cannot reach CipherLab. Check that the local server is running.')
  })
  if (!res.ok) {
    const data = await res.json().catch(() => ({}))
    throw new Error(data.error || 'Could not complete the request. Check your inputs.')
  }
  return res.json()
}
export function useTask() {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState('')
  async function run(action: () => Promise<void>) {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      await action()
    } catch (e) {
      setError(message(e))
    } finally {
      setBusy(false)
    }
  }
  return { busy, error, run, clear: () => setError('') }
}
export function CopyButton({
  text,
  compact = false,
  label = 'Copy',
}: {
  text: string
  compact?: boolean
  label?: string
}) {
  const [status, set] = useState('')
  useEffect(() => {
    if (status) {
      const id = setTimeout(() => set(''), 1800)
      return () => clearTimeout(id)
    }
  }, [status])
  return (
    <button
      type="button"
      className={'plain copy ' + (compact ? 'icon' : '')}
      disabled={!text}
      aria-label={status || label}
      title={status || label}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text)
          set('Copied')
        } catch {
          set('Select to copy')
        }
      }}
    >
      {status === 'Copied' ? <Check size={16} /> : <Copy size={16} />}
      {(!compact || status === 'Select to copy') && (status || label)}
    </button>
  )
}
export function Modal({
  title,
  children,
  close,
}: {
  title: string
  children: ReactNode
  close: () => void
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const m = ref.current!
    m.showModal()
    return () => m.close()
  }, [])
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(event) => {
        event.preventDefault()
        close()
      }}
      onClick={(e) => {
        if (e.target === ref.current) close()
      }}
    >
      <div className="dialogBody">
        <div className="line">
          <h2>{title}</h2>
          <button className="icon" aria-label="Close dialog" onClick={close}>
            <X size={19} />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  )
}
export function Head({
  title,
  sub,
  guide,
  action,
}: {
  title: string
  sub: string
  guide?: ReactNode
  action?: ReactNode
}) {
  const [show, set] = useState(false)
  return (
    <div className="heading">
      <div>
        <h1>{title}</h1>
        <p>{sub}</p>
      </div>
      {guide ? (
        <button className="secondary guide" onClick={() => set(true)}>
          <BookOpen size={17} />
          How it works
        </button>
      ) : (
        action
      )}
      {show && (
        <Modal title={title} close={() => set(false)}>
          {guide}
        </Modal>
      )}
    </div>
  )
}
export function Alert({ children, success = false }: { children: ReactNode; success?: boolean }) {
  return children ? (
    <div className={'alert ' + (success ? 'success' : 'error')} role={success ? 'status' : 'alert'}>
      {success ? <CheckCircle2 size={17} /> : <CircleAlert size={17} />}
      {children}
    </div>
  ) : null
}
export function Run({
  onClick,
  busy = false,
  disabled = false,
  children,
}: {
  onClick: () => void
  busy?: boolean
  disabled?: boolean
  children: ReactNode
}) {
  return (
    <button type="button" className="primary" onClick={onClick} disabled={disabled || busy}>
      {busy ? (
        <>
          <LoaderCircle className="spin" size={18} />
          Working…
        </>
      ) : (
        children
      )}
    </button>
  )
}
export function Secret({
  value,
  set,
  label = 'Passphrase',
  hint = 'At least 12 characters',
  disabled = false,
}: {
  value: string
  set: (v: string) => void
  label?: string
  hint?: string
  disabled?: boolean
}) {
  const [show, toggle] = useState(false)
  useEffect(() => {
    if (!value || disabled) toggle(false)
  }, [value, disabled])
  useEffect(() => {
    const hide = () => toggle(false)
    document.addEventListener('visibilitychange', hide)
    window.addEventListener('pagehide', hide)
    return () => {
      document.removeEventListener('visibilitychange', hide)
      window.removeEventListener('pagehide', hide)
    }
  }, [])
  return (
    <div className="field">
      <label>
        {label}
        <input
          type={show ? 'text' : 'password'}
          placeholder={hint}
          value={value}
          disabled={disabled}
          onChange={(e) => set(e.target.value)}
          autoComplete="off"
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          aria-invalid={bytes(value).length > 1024}
        />
      </label>
      <button
        className="icon"
        aria-label={show ? 'Hide passphrase' : 'Show passphrase'}
        disabled={disabled || !value}
        onClick={() => toggle(!show)}
      >
        {show ? <EyeOff size={17} /> : <Eye size={17} />}
      </button>
    </div>
  )
}
export function FileBox({
  file,
  set,
  accept,
  maxSize = '16 MiB',
  disabled,
}: {
  file: File | null
  set: (f: File | null) => void
  accept?: string
  maxSize?: string
  disabled?: boolean
}) {
  return (
    <label
      className="filebox"
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => {
        e.preventDefault()
        if (!disabled) set(e.dataTransfer.files[0] || null)
      }}
    >
      {file ? <FileCheck2 size={26} /> : <FileUp size={26} />}
      <strong>{file ? file.name : 'Choose a file or drop it here'}</strong>
      <small>{file ? file.size.toLocaleString() + ' bytes · Choose another' : 'Up to ' + maxSize}</small>
      <input
        type="file"
        accept={accept}
        disabled={disabled}
        onChange={(e) => {
          set(e.target.files?.[0] || null)
          e.target.value = ''
        }}
      />
    </label>
  )
}
export async function read64(file: File | null, offset = 0) {
  if (!file) throw new Error('Choose a file first.')
  if (file.size > 16 * MiB + offset) throw new Error('The maximum file size is 16 MiB.')
  return to64(new Uint8Array(await file.arrayBuffer()))
}
export function Switch({
  value,
  set,
  options,
  disabled = false,
}: {
  value: boolean
  set: (b: boolean) => void
  options: [ReactNode, ReactNode]
  disabled?: boolean
}) {
  return (
    <div className="switch">
      {options.map((op, i) => (
        <button
          type="button"
          key={i}
          aria-pressed={value === !!i}
          disabled={disabled}
          onClick={() => set(!!i)}
        >
          {op}
        </button>
      ))}
    </div>
  )
}
export function Output({
  value,
  label = 'Result',
  empty = 'Your result will appear here.',
}: {
  value: string
  label?: string
  empty?: string
}) {
  return (
    <div className="stack small">
      <div className="line">
        <strong>{label}</strong>
        <CopyButton text={value} />
      </div>
      <div className={'result mono ' + (!value ? 'muted' : '')} aria-live="polite">
        {value || empty}
      </div>
    </div>
  )
}
export function Panel({
  title,
  icon: Glyph,
  children,
}: {
  title: string
  icon: Icon
  children: ReactNode
}) {
  return (
    <section className="card stack">
      <h2 className="paneltitle">
        <Glyph size={19} />
        {title}
      </h2>
      {children}
    </section>
  )
}
export function pref(key: string, fallback = '') {
  try {
    return localStorage.getItem('cipherlab.' + key) ?? fallback
  } catch {
    return fallback
  }
}
export function savePref(key: string, value: string) {
  try {
    localStorage.setItem('cipherlab.' + key, value)
  } catch {
    /* Allow a memory-only session. */
  }
}
