import { useState } from 'react'
import { scaleLinear } from 'd3-scale'
import {
  ArrowRight,
  BadgeCheck,
  BookOpen,
  Check,
  ChevronRight,
  CircleCheck,
  CircleDashed,
  Gauge,
  LockKeyhole,
  Mail,
  MessageSquare,
  Play,
  RotateCcw,
  Send,
  ShieldCheck,
  Trophy,
  UserRound,
} from 'lucide-react'
import { Head, Alert, api, Panel, Run, bytes, to64, useTask } from './shared'

type Packet = { key: CryptoKey; iv: Uint8Array<ArrayBuffer>; data: Uint8Array<ArrayBuffer> }
export function Channel() {
  const [input, type] = useState('Meet me at the university at 10.'),
    [packet, send] = useState<Packet | null>(null)
  const [alter, change] = useState(false),
    [received, show] = useState<string | null>(null),
    task = useTask()
  const wire = packet?.data.slice()
  if (alter && wire) wire[0] ^= 1
  function reset() {
    send(null)
    change(false)
    show(null)
    task.clear()
  }
  async function encrypt() {
    reset()
    const key = await crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, [
      'encrypt',
      'decrypt',
    ])
    const iv = crypto.getRandomValues(new Uint8Array(12))
    const data = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, bytes(input)))
    send({ key, iv, data })
  }
  async function deliver() {
    if (!packet || !wire) return
    show(null)
    try {
      const data = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: packet.iv }, packet.key, wire)
      show(new TextDecoder().decode(data))
    } catch {
      throw new Error('Authentication failed. Bob rejected the message without displaying its contents.')
    }
  }
  return (
    <>
      <Head
        title="Secure channel"
        sub="Simulate a message crossing a channel between Alice and Bob."
        guide={
          <div className="prose">
            <p>
              This simulation assumes the two participants already share an AES key. Each send creates a
              new local, non-exportable key and nonce using Web Crypto.
            </p>
            <p>
              Deliver once unchanged. Next, enable the change in transit and deliver again. The
              authentication check rejects the edited packet. This demonstration skips key exchange,
              identity verification and replay protection.
            </p>
          </div>
        }
      />
      <section className="visual flow">
        <div>
          <UserRound />
          <strong>Alice</strong>
          <small>Sender</small>
        </div>
        <span className={packet ? 'flowing' : ''} />
        <div>
          <LockKeyhole />
          <strong>AES-GCM</strong>
          <small>{alter ? 'Modified' : packet ? 'Sealed' : 'Ready'}</small>
        </div>
        <span className={received ? 'flowing' : ''} />
        <div>
          <ShieldCheck />
          <strong>Bob</strong>
          <small>{received ? 'Accepted' : task.error ? 'Rejected' : 'Waiting'}</small>
        </div>
      </section>
      <div className="columns">
        <Panel title="Alice’s message" icon={MessageSquare}>
          <label>
            Plaintext
            <textarea
              autoCapitalize="none"
              autoCorrect="off"
              spellCheck={false}
              autoComplete="off"
              value={input}
              disabled={task.busy}
              maxLength={1000}
              onChange={(e) => {
                type(e.target.value)
                reset()
              }}
            />
          </label>
          <Run onClick={() => task.run(encrypt)} busy={task.busy} disabled={!input}>
            <Send size={16} />
            Encrypt and send
          </Run>
          <small>
            Both participants share a temporary key. This demonstration runs in your browser.
          </small>
        </Panel>
        <Panel title="In transit" icon={Mail}>
          <div className="result mono wire">{wire ? to64(wire) : 'Waiting for a message…'}</div>
          <label className="check">
            <input
              disabled={!packet || task.busy}
              checked={alter}
              type="checkbox"
              onChange={() => {
                show(null)
                task.clear()
                change(!alter)
              }}
            />
            Change one bit in transit
          </label>
          <Run disabled={!packet || task.busy} onClick={() => task.run(deliver)}>
            Deliver to Bob
            <ArrowRight size={16} />
          </Run>
          {received && <Alert success>Bob received “{received}”</Alert>}
          <Alert>{task.error}</Alert>
        </Panel>
      </div>
    </>
  )
}

const exercises = [
  {
    name: 'Alphabet shift',
    topic: 'Classical ciphers',
    q: 'What does Z become with a forward Caesar shift of 3?',
    choices: ['W', 'C', 'D'],
    answer: 1,
    why: 'Start at Z and count forward. The next three letters are A, B and C.',
  },
  {
    name: 'Changing keys',
    topic: 'Classical ciphers',
    q: 'Which setting determines the successive letter shifts in Vigenère?',
    choices: ['A repeating keyword', 'The message length', 'The number of rails'],
    answer: 0,
    why: 'Each successive key letter specifies a shift. After the last letter the keyword begins again.',
  },
  {
    name: 'Check a download',
    topic: 'Hash functions',
    q: 'You have a file and a SHA-256 digest from a trusted source. How do you check that the file matches?',
    choices: ['Encrypt the file', 'Compare the filenames', 'Compute and compare the SHA-256 digest'],
    answer: 2,
    why: 'Calculate the same hash over the downloaded bytes. A trusted reference is essential.',
  },
  {
    name: 'Verify a message',
    topic: 'Digital signatures',
    q: 'Which key should Bob use to verify Alice’s Ed25519 signature?',
    choices: ['Bob’s private key', 'Alice’s trusted public key', 'Alice’s private key'],
    answer: 1,
    why: 'Alice signs with her private key. Bob checks with a public key he knows belongs to Alice.',
  },
  {
    name: 'Changed in transit',
    topic: 'Secure channel',
    q: 'An AES-GCM message fails its authentication check. What should the receiver do?',
    choices: ['Reject the message', 'Show a partial preview', 'Treat it as verified'],
    answer: 0,
    why: 'Return no plaintext when authentication fails. A wrong key or a changed packet can both cause this outcome.',
  },
  {
    name: 'Recover a note',
    topic: 'Secure notes',
    q: 'Which information must you keep separately to reopen a CipherLab note from its database backup?',
    choices: ['Its creation time', 'The note number alone', 'Its original passphrase'],
    answer: 2,
    why: 'The envelope includes a random salt and nonce. Recovering the key still needs your original passphrase.',
  },
]
export const total = exercises.length
export function Challenges({ done, update }: { done: number[]; update: (d: number[]) => void }) {
  const [index, focus] = useState(() =>
    Math.max(
      0,
      exercises.findIndex((_, i) => !done.includes(i)),
    ),
  )
  const [choice, choose] = useState<number | null>(null),
    [checked, check] = useState(false)
  const q = exercises[index],
    correct = choice === q.answer
  function go(i: number) {
    choose(null)
    focus(i)
    check(false)
  }
  function test() {
    check(true)
    if (correct && !done.includes(index)) update([...done, index])
  }
  return (
    <>
      <Head
        title="Challenges"
        sub="Check your understanding and earn three learning badges."
        action={
          <button
            className="secondary"
            onClick={() => {
              if (window.confirm('Clear challenge progress on this browser?')) {
                update([])
                go(0)
              }
            }}
          >
            <RotateCcw size={15} />
            Start over
          </button>
        }
      />
      <div className="columns">
        <Panel title={q.name} icon={BookOpen}>
          <small>
            {q.topic} · {index + 1} of {total}
          </small>
          <h3>{q.q}</h3>
          {q.choices.map((c, i) => (
            <button
              className="item"
              key={i}
              aria-pressed={choice === i}
              onClick={() => {
                choose(i)
                check(false)
              }}
            >
              {choice === i ? <CircleCheck size={17} /> : <CircleDashed size={17} />}
              {c}
            </button>
          ))}
          {checked && (
            <Alert success={correct}>
              {correct ? q.why : 'Try again. Review ' + q.topic + ' for a hint.'}
            </Alert>
          )}
          {checked && correct ? (
            <button className="primary" onClick={() => go((index + 1) % total)}>
              {index === total - 1 ? 'Review first challenge' : 'Next challenge'}
              <ChevronRight size={16} />
            </button>
          ) : (
            <Run disabled={choice === null} onClick={test}>
              Check answer
            </Run>
          )}
        </Panel>
        <Panel title={'Your progress · ' + done.length + '/' + total} icon={Trophy}>
          <div className="stack small">
            {exercises.map((q, i) => (
              <button key={i} className="item" aria-pressed={i === index} onClick={() => go(i)}>
                {done.includes(i) ? <Check size={16} /> : <span className="mono">0{i + 1}</span>}
                {q.name}
              </button>
            ))}
          </div>
          <div className="badges">
            {['Explorer', 'Practitioner', 'Finisher'].map((name, i) => (
              <span key={i} className={done.length >= (i + 1) * 2 ? 'earned' : ''}>
                <BadgeCheck size={21} />
                {name}
                <small>{(i + 1) * 2} solved</small>
              </span>
            ))}
          </div>
          {done.length === total && (
            <Alert success>All challenges complete. You earned every badge.</Alert>
          )}
        </Panel>
      </div>
    </>
  )
}

type Timing = { name: string; us: number }
export function Benchmark() {
  const [size, select] = useState(64),
    [results, record] = useState<Timing[]>([]),
    task = useTask()
  const scale = scaleLinear()
    .domain([0, Math.max(...results.map((row) => row.us), 0.01)])
    .range([0, 100])
  return (
    <>
      <Head title="Benchmarks" sub="Compare local execution times on randomly generated data." />
      <div className="columns">
        <Panel title="Run settings" icon={Gauge}>
          <label>
            Input size
            <select
              value={size}
              disabled={task.busy}
              onChange={(e) => {
                select(+e.target.value)
                record([])
              }}
            >
              {[1, 64, 1024].map((n) => (
                <option key={n} value={n}>
                  {n} KiB
                </option>
              ))}
            </select>
          </label>
          <p>
            Each operation runs once to warm up, then 20 times on the same input. The chart shows the
            median in microseconds. Key generation, nonce generation and network time are excluded.
          </p>
          <Run
            busy={task.busy}
            onClick={() => task.run(async () => record(await api<Timing[]>('benchmark', { size })))}
          >
            <Play size={16} />
            Run benchmark
          </Run>
          <Alert>{task.error}</Alert>
          <aside>
            Hashes and authenticated encryption serve different purposes. Timing data says nothing about
            security strength.
          </aside>
        </Panel>
        <Panel title="Median time" icon={Gauge}>
          {results.length ? (
            results.map((r) => (
              <div key={r.name} className="timing">
                <div className="line">
                  <strong>{r.name}</strong>
                  <span className="mono">{r.us.toFixed(2)} µs</span>
                </div>
                <div className="bar">
                  <span style={{ width: scale(r.us) + '%' }} />
                </div>
              </div>
            ))
          ) : (
            <div className="emptyChart">
              <Gauge size={38} />
              <p>Run a benchmark to see measured times.</p>
            </div>
          )}
        </Panel>
      </div>
    </>
  )
}
