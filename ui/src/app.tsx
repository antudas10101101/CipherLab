import { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Aperture,
  ArrowUpRight,
  BadgeCheck,
  BookOpen,
  ChevronRight,
  Cpu,
  FileLock2,
  FilePenLine,
  Gauge,
  Hash,
  KeyRound,
  LockKeyhole,
  Menu,
  MessagesSquare,
  Moon,
  NotebookPen,
  PanelLeft,
  Search,
  ShieldCheck,
  SquareTerminal,
  Sun,
  Trophy,
  X,
} from 'lucide-react'
import { Classical } from './Classical'
import { Modern, Signatures, Hashes, Files, emptyKeys } from './Modern'
import { Notes, Passwords } from './Tools'
import { Channel, Challenges, Benchmark, total } from './Learn'
import { Modal, CopyButton, api, pref, savePref } from './shared'
import './style.css'

const pages = [
  {
    id: 'classical',
    name: 'Classical ciphers',
    icon: Aperture,
    keywords: 'Caesar Vigenere Playfair rail fence Enigma wheel',
    group: 'Workspace',
  },
  {
    id: 'modern',
    name: 'Modern crypto',
    icon: LockKeyhole,
    keywords: 'AES RSA encryption decrypt',
    group: 'Workspace',
  },
  {
    id: 'hash',
    name: 'Hash functions',
    icon: Hash,
    keywords: 'checksum sha256 sha512 integrity',
    group: 'Workspace',
  },
  {
    id: 'signatures',
    name: 'Digital signatures',
    icon: FilePenLine,
    keywords: 'verify ed25519 key pair',
    group: 'Workspace',
  },
  {
    id: 'files',
    name: 'File encryption',
    icon: FileLock2,
    keywords: 'vault decryption',
    group: 'Tools',
  },
  {
    id: 'notes',
    name: 'Secure notes',
    icon: NotebookPen,
    keywords: 'encrypted notebook',
    group: 'Tools',
  },
  { id: 'passwords', name: 'Password generator', icon: KeyRound, keywords: 'random', group: 'Tools' },
  {
    id: 'channel',
    name: 'Secure channel',
    icon: MessagesSquare,
    keywords: 'Alice Bob message tampering',
    group: 'Learn',
  },
  { id: 'challenges', name: 'Challenges', icon: Trophy, keywords: 'quiz badges', group: 'Learn' },
  {
    id: 'benchmark',
    name: 'Benchmarks',
    icon: Gauge,
    keywords: 'speed performance timing',
    group: 'Learn',
  },
]
const commands = [
  ['Trace a Caesar message', 'classic caesar "HELLO WORLD" -k 3 --trace'],
  ['Show supported commands', '--help'],
  ['Hash a file', 'hash sample.txt --algorithm sha256'],
  ['Encrypt a file', 'seal sample.txt sample.clab'],
  ['Decrypt a file', 'open sample.clab restored.txt'],
  ['Create signing keys', 'keygen ed25519 alice'],
  ['Sign a file', 'sign alice.private.clab sample.txt sample.sig'],
  ['Verify a signature', 'verify alice.public.pem sample.txt sample.sig'],
  ['Generate a password', 'password --length 32'],
]
function CommandGuide() {
  return (
    <div className="prose">
      <p>
        Run these from your CipherLab folder after setup. File operations prompt for passphrases when
        needed. Replace sample filenames with your own.
      </p>
      {commands.map(([label, cmd]) => {
        const text = './cipherlab.sh ' + cmd
        return (
          <div className="cli" key={cmd}>
            <strong>{label}</strong>
            <div>
              <code>{text}</code>
              <CopyButton text={text} compact />
            </div>
          </div>
        )
      })}
    </div>
  )
}
function SearchTools({ select }: { select: (name: string) => void }) {
  const [query, type] = useState(''),
    [active, set] = useState(0)
  const list = pages.filter((p) =>
    (p.name + ' ' + p.keywords).toLowerCase().includes(query.trim().toLowerCase()),
  )
  const ref = useRef<HTMLInputElement>(null)
  useEffect(() => {
    ref.current?.focus()
  }, [])
  return (
    <div
      className="stack small"
      onKeyDown={(e) => {
        if (!list.length) return
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
          e.preventDefault()
          set((active + (e.key === 'ArrowDown' ? 1 : -1) + list.length) % list.length)
        }
        if (e.target === ref.current && e.key === 'Enter') select(list[active].id)
      }}
    >
      <input
        ref={ref}
        type="search"
        aria-label="Tool name"
        placeholder="Search by tool or algorithm…"
        value={query}
        onChange={(e) => {
          type(e.target.value)
          set(0)
        }}
      />
      {list.map((p, i) => (
        <button className="item" aria-pressed={i === active} key={p.id} onClick={() => select(p.id)}>
          <p.icon size={16} />
          {p.name}
          <small>{p.group}</small>
        </button>
      ))}
      {!list.length && <p>No tools match this search.</p>}
    </div>
  )
}
function Brand() {
  return (
    <span className="brand">
      <img src="/mark.svg" alt="" width="34" height="34" />
      CipherLab
    </span>
  )
}
function resolve() {
  return pages.find((p) => p.id === location.hash.slice(1)) || pages[0]
}
function progress(): number[] {
  try {
    const saved = JSON.parse(pref('solved', '[]'))
    if (Array.isArray(saved))
      return Array.from(new Set<number>(saved.filter((n) => Number.isInteger(n) && n >= 0 && n < total)))
  } catch {
    /* Ignore invalid preferences. */
  }
  return []
}
function App() {
  const [page, setPage] = useState(resolve),
    [modal, set] = useState(''),
    [keys, setKeys] = useState(emptyKeys)
  const [done, update] = useState(progress),
    [dark, theme] = useState(pref('theme') === 'dark'),
    [menu, toggle] = useState(false)
  const [collapsed, collapse] = useState(false),
    [version, online] = useState('')
  const close = () => set('')
  const go = (id: string) => {
    toggle(false)
    close()
    location.hash = id
  }
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
    savePref('theme', dark ? 'dark' : 'light')
  }, [dark])
  useEffect(() => {
    const sync = () => {
      setPage(resolve())
      window.scrollTo(0, 0)
      toggle(false)
      close()
    }
    const keys = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        set('search')
      }
      if (e.key === 'Escape') toggle(false)
    }
    const status = () =>
      api<{ version: string }>('status')
        .then((r) => online(r.version))
        .catch(() => online(''))
    status()
    const timer = setInterval(status, 30000)
    const clearKeys = () => setKeys(emptyKeys)
    window.addEventListener('pagehide', clearKeys)
    window.addEventListener('keydown', keys)
    window.addEventListener('hashchange', sync)
    return () => {
      clearInterval(timer)
      window.removeEventListener('pagehide', clearKeys)
      window.removeEventListener('keydown', keys)
      window.removeEventListener('hashchange', sync)
    }
  }, [])
  useEffect(() => {
    document.title = page.name + ' · CipherLab'
  }, [page])
  const content = () => {
    switch (page.id) {
      case 'modern':
        return <Modern keys={keys} setKeys={setKeys} />
      case 'signatures':
        return <Signatures keys={keys} setKeys={setKeys} />
      case 'hash':
        return <Hashes />
      case 'files':
        return <Files />
      case 'notes':
        return <Notes />
      case 'passwords':
        return <Passwords />
      case 'channel':
        return <Channel />
      case 'challenges':
        return (
          <Challenges
            done={done}
            update={(d) => {
              update(d)
              savePref('solved', JSON.stringify(d))
            }}
          />
        )
      case 'benchmark':
        return <Benchmark />
      default:
        return <Classical />
    }
  }
  return (
    <div className={'shell ' + (collapsed ? 'collapsed ' : '') + (menu ? 'menuOpen' : '')}>
      {menu && <button aria-label="Close navigation" className="scrim" onClick={() => toggle(false)} />}
      <aside className="sidebar">
        <div className="brandLine">
          <a href="#classical" onClick={() => toggle(false)} aria-label="CipherLab home">
            <Brand />
          </a>
          <button aria-label="Close menu" className="icon mobile" onClick={() => toggle(false)}>
            <X size={20} />
          </button>
        </div>
        <nav>
          {['Workspace', 'Tools', 'Learn'].map((g) => (
            <div className="group" key={g}>
              <div className="groupName">{g}</div>
              {pages
                .filter((p) => p.group === g)
                .map((p) => (
                  <a
                    href={'#' + p.id}
                    aria-current={page.id === p.id ? 'page' : undefined}
                    onClick={() => toggle(false)}
                    key={p.id}
                  >
                    <p.icon size={18} />
                    {p.name}
                  </a>
                ))}
            </div>
          ))}
        </nav>
        <div className="sidebarEnd">
          <a className="progress" href="#challenges" onClick={() => toggle(false)}>
            <div className="line">
              <strong>
                <BadgeCheck size={17} />
                Learning progress
              </strong>
              <ArrowUpRight size={14} />
            </div>
            <div className="bar">
              <span style={{ width: (100 * done.length) / total + '%' }} />
            </div>
            <small>
              {done.length} of {total} challenges solved
            </small>
          </a>
          <button
            className="plain reference"
            onClick={() => {
              toggle(false)
              set('cli')
            }}
          >
            <SquareTerminal size={18} />
            CLI reference
            <ChevronRight size={16} />
          </button>
        </div>
      </aside>
      <div className="workspace">
        <header>
          <div className="topLeft">
            <button
              className="icon desktop"
              onClick={() => collapse(!collapsed)}
              aria-label="Toggle sidebar"
              title="Toggle sidebar"
            >
              <PanelLeft size={19} />
            </button>
            <button className="icon mobile" onClick={() => toggle(true)} aria-label="Open menu">
              <Menu size={21} />
            </button>
            <div className="mobile">
              <Brand />
            </div>
            <span className="divider desktop" />
            <div className="crumb desktop">
              {page.group}
              <ChevronRight size={14} />
              <strong>{page.name}</strong>
            </div>
          </div>
          <div className="topRight">
            <button
              className="search"
              onClick={() => set('search')}
              title="Search tools"
              aria-keyshortcuts="Control+k Meta+k"
            >
              <Search size={16} />
              <span>Search tools</span>
              <kbd>Ctrl K</kbd>
            </button>
            <span className="divider" />
            <button
              className="plain local"
              onClick={() => set('info')}
              aria-label={(version ? 'Local only' : 'Offline') + ' — session details'}
            >
              <i className={version ? 'online' : ''} />
              <span>{version ? 'Local only' : 'Offline'}</span>
            </button>
            <button
              className="icon"
              aria-label={dark ? 'Use light mode' : 'Use dark mode'}
              onClick={() => theme(!dark)}
              title="Toggle theme"
            >
              {dark ? <Sun size={18} /> : <Moon size={18} />}
            </button>
          </div>
        </header>
        <main key={page.id}>{content()}</main>
      </div>
      {modal && (
        <Modal
          title={
            modal === 'search' ? 'Search tools' : modal === 'cli' ? 'CLI reference' : 'Local session'
          }
          close={close}
        >
          {modal === 'search' ? (
            <SearchTools select={go} />
          ) : modal === 'cli' ? (
            <CommandGuide />
          ) : (
            <div className="prose">
              <h3>
                <Cpu size={18} />
                CipherLab {version ? 'v' + version : 'is offline'}
              </h3>
              <p>
                Operations use this browser and the local Python service at {location.host}. CipherLab
                includes its scripts and fonts and makes no outgoing requests during use.
              </p>
              <h3>
                <ShieldCheck size={18} />
                What gets stored?
              </h3>
              <p>
                Encrypted notes, timestamps and IDs are stored on your computer. Theme and challenge
                progress are stored in this browser. Key pairs live in the active tab unless you save
                them.
              </p>
              <h3>
                <BookOpen size={18} />
                Learning software
              </h3>
              <p>
                Use a trusted computer and practice data. This project has not undergone an independent
                security audit.
              </p>
              <a href="/notices.txt" target="_blank" rel="noreferrer">
                Third-party notices
              </a>
            </div>
          )}
        </Modal>
      )}
    </div>
  )
}
createRoot(document.getElementById('root')!).render(<App />)
