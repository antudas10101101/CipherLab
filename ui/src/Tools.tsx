import { useEffect, useRef, useState } from 'react'
import {
  CheckCircle,
  FileLock2,
  KeyRound,
  List,
  Lock,
  LockOpen,
  Plus,
  RefreshCw,
  Shield,
  Trash2,
} from 'lucide-react'
import { Alert, api, Head, Panel, Secret, CopyButton, Run, useTask } from './shared'

type Entry = { created: string; id: number }
export function Notes() {
  const [list, setList] = useState<Entry[]>([]),
    [id, setId] = useState(0),
    [text, setText] = useState(''),
    [password, pwd] = useState('')
  const [check, setCheck] = useState(''),
    [open, unlock] = useState(false),
    [notice, setNotice] = useState(''),
    task = useTask()
  const lockVersion = useRef(0)
  const reload = async () => setList(await api<Entry[]>('notes'))
  useEffect(() => {
    task.run(reload)
  }, [])
  useEffect(() => {
    if (!id) return
    const lock = () => {
      lockVersion.current++
      unlock(false)
      setText('')
      pwd('')
    }
    const visibility = () => {
      if (document.hidden) lock()
    }
    document.addEventListener('visibilitychange', visibility)
    window.addEventListener('pagehide', lock)
    const timer = open ? window.setTimeout(lock, 5 * 60 * 1000) : undefined
    return () => {
      window.clearTimeout(timer)
      document.removeEventListener('visibilitychange', visibility)
      window.removeEventListener('pagehide', lock)
    }
  }, [id, open])
  function reset(next = 0) {
    unlock(false)
    setText('')
    setId(next)
    setCheck('')
    pwd('')
    setNotice('')
    task.clear()
  }
  function select(next: number) {
    if (!id && text && !window.confirm('Discard this unsaved draft?')) return
    reset(next)
  }
  async function act(op: 'save' | 'open' | 'delete') {
    setNotice('')
    if (op === 'save' && Array.from(text).length > 50000)
      throw new Error('Use up to 50,000 characters per note.')
    if (op === 'save' && password !== check) throw new Error('Passphrases must match.')
    if (op === 'delete' && !window.confirm('Permanently remove note #' + id + '?')) return
    const version = lockVersion.current
    const response = await api<{ text: string; id: number }>('notes', {
      op,
      id,
      text: op === 'save' ? text : '',
      password,
    })
    if (op === 'open') {
      if (version !== lockVersion.current || document.hidden) return
      setText(response.text)
      unlock(true)
      pwd('')
      return
    }
    reset()
    setNotice(op === 'save' ? 'Note #' + response.id + ' saved and locked.' : 'Note removed.')
    await reload()
  }
  return (
    <>
      <Head
        title="Secure notes"
        sub="Store encrypted notes on this computer. Each note has its own passphrase."
        guide={
          <div className="prose">
            <p>
              Notes are encrypted before they enter the local SQLite database. Only the creation time and
              note number appear in the list. The database also reveals approximate sizes.
            </p>
            <p>
              To delete a note, select it while locked and confirm its passphrase. Back up your data and
              remember your passphrases. Removing a record is not a secure disk wipe.
            </p>
            <p>Lock a note before leaving your laptop. Leaving this tool discards unsaved drafts.</p>
          </div>
        }
      />
      <div className="columns">
        <Panel title={id ? 'Note #' + id : 'New note'} icon={open ? LockOpen : FileLock2}>
          {(!id || open) && (
            <label>
              Note contents
              <textarea
                autoCapitalize="none"
                autoCorrect="off"
                disabled={task.busy}
                className="long"
                spellCheck={false}
                autoComplete="off"
                placeholder="Write a private note…"
                readOnly={open}
                value={text}
                onChange={(e) => {
                  setText(e.target.value)
                  setNotice('')
                }}
              />
            </label>
          )}
          {!open ? (
            <>
              <Secret
                disabled={task.busy}
                value={password}
                set={pwd}
                hint={id ? 'Note passphrase' : undefined}
              />
              {!id && (
                <Secret
                  disabled={task.busy}
                  value={check}
                  set={setCheck}
                  label="Confirm passphrase"
                  hint="Repeat your passphrase"
                />
              )}
              <Run
                busy={task.busy}
                disabled={!password || (!id && !text.trim())}
                onClick={() => task.run(() => act(id ? 'open' : 'save'))}
              >
                {id ? (
                  <>
                    <LockOpen size={16} />
                    Unlock note
                  </>
                ) : (
                  <>
                    <Lock size={16} />
                    Save and lock
                  </>
                )}
              </Run>
              {!!id && (
                <button
                  className="plain danger"
                  disabled={!password || task.busy}
                  onClick={() => task.run(() => act('delete'))}
                >
                  <Trash2 size={16} />
                  Delete with passphrase
                </button>
              )}
            </>
          ) : (
            <div className="line">
              <CopyButton text={text} />
              <button className="primary" onClick={() => reset(id)}>
                <Lock size={16} />
                Lock note
              </button>
            </div>
          )}
          <Alert>{task.error}</Alert>
          <Alert success>{notice}</Alert>
          {open && <small>This note locks after five minutes or when you hide this tab.</small>}
          {!id && (
            <small>
              Unsaved drafts are lost when you leave this tool. Forgotten passphrases cannot be
              recovered.
            </small>
          )}
        </Panel>
        <Panel title={'Saved notes · ' + list.length} icon={List}>
          <button className="secondary" disabled={task.busy} onClick={() => select(0)}>
            <Plus size={16} />
            New note
          </button>
          {!list.length && <p>No notes saved yet. Your first locked note will appear here.</p>}
          <div className="notes">
            {list.map((n) => (
              <button
                key={n.id}
                disabled={task.busy}
                aria-pressed={id === n.id}
                className="item"
                onClick={() => select(n.id)}
              >
                {id === n.id && open ? <LockOpen size={17} /> : <Lock size={17} />}Note #{n.id}
                <small>{new Date(n.created.replace(' ', 'T') + 'Z').toLocaleString()}</small>
              </button>
            ))}
          </div>
          <button className="plain" disabled={task.busy} onClick={() => task.run(reload)}>
            <RefreshCw size={15} />
            Refresh list
          </button>
        </Panel>
      </div>
    </>
  )
}
const groups = {
  upper: 'Uppercase (A–Z)',
  lower: 'Lowercase (a–z)',
  numbers: 'Numbers (0–9)',
  symbols: 'Symbols (!@#$…)',
}
export function Passwords() {
  const [length, size] = useState(24),
    [config, set] = useState({ upper: true, lower: true, numbers: true, symbols: true })
  const [value, setValue] = useState(''),
    task = useTask()
  async function generate() {
    setValue((await api('password', { length, ...config })).text)
  }
  useEffect(() => {
    task.run(generate)
  }, [])
  return (
    <>
      <Head
        title="Password generator"
        sub="Generate a fresh password with your operating system’s secure randomness."
      />
      <div className="columns">
        <Panel title="Password settings" icon={KeyRound}>
          <div className="line">
            <label htmlFor="length">Length</label>
            <span className="badge mono">{length}</span>
          </div>
          <input
            id="length"
            type="range"
            min={12}
            max={128}
            value={length}
            disabled={task.busy}
            onChange={(e) => {
              size(+e.target.value)
              setValue('')
            }}
          />
          {(Object.keys(groups) as (keyof typeof groups)[]).map((k) => (
            <label key={k} className="check">
              <input
                type="checkbox"
                checked={config[k]}
                disabled={task.busy}
                onChange={() => {
                  set({ ...config, [k]: !config[k] })
                  setValue('')
                }}
              />
              {groups[k]}
            </label>
          ))}
          <Alert>{task.error}</Alert>
          <Run busy={task.busy} onClick={() => task.run(generate)}>
            <RefreshCw size={17} />
            Generate password
          </Run>
        </Panel>
        <Panel title="Generated password" icon={Shield}>
          <div className="result password mono" aria-live="polite">
            {value || 'Generate with new settings'}
          </div>
          <div className="line">
            <button className="plain" onClick={() => setValue('')} disabled={!value}>
              Clear
            </button>
            <CopyButton text={value} label="Copy password" />
          </div>
          <div className="rule" />
          <h3>
            <CheckCircle size={16} /> No password history
          </h3>
          <p>
            Save your password in a trusted password manager. Clipboard managers may retain copies after
            you leave this page.
          </p>
        </Panel>
      </div>
    </>
  )
}
