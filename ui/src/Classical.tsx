import { useEffect, useRef, useState } from 'react'
import {
  Aperture,
  Grid3X3,
  Waypoints,
  Settings2,
  LetterText,
  ArrowLeftRight,
  Minus,
  Plus,
  Lightbulb,
  LockKeyhole,
  LockKeyholeOpen,
  Dices,
  X,
  ArrowDown,
  ScanLine,
  RotateCcw,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react'
import { Head, Alert, api, CopyButton, Modal, Switch, message } from './shared'
import { Visual, visible, type Trace } from './Visual'
const names = [
  {
    id: 'caesar',
    name: 'Caesar',
    icon: Aperture,
    key: '3',
    label: 'Shift key',
    about:
      'Each letter moves the same number of places around the alphabet. With a shift of 3, A becomes D and Z wraps around to C. Decryption moves backwards.',
    view: 'The outer ring shows the input alphabet. Follow the orange segment inward to read the output. Click a letter in the trace to jump to that step.',
  },
  {
    id: 'vigenere',
    name: 'Vigenère',
    icon: LetterText,
    key: 'LEMON',
    label: 'Keyword',
    about:
      'Repeat the keyword over the letters in your message. Its letters set a changing shift, from A = 0 to Z = 25. For example, L shifts a letter by 11 positions.',
    view: 'The highlighted segment pairs each input letter with its output. The center displays the current key letter and signed shift. Punctuation passes through without advancing the key.',
  },
  {
    id: 'playfair',
    name: 'Playfair',
    icon: Grid3X3,
    key: 'MONARCHY',
    label: 'Keyword',
    about:
      'A keyword fills a 5 × 5 square without duplicate letters. I and J share a cell. In each pair, letters on one row move right, letters in one column move down, and rectangle corners exchange columns. Decryption reverses the movement.',
    view: 'The square marks input and output pairs. Only A–Z are retained. Repeated letters in a pair and an unmatched last letter need X padding (Q for X). Decryption preserves padding because original Xs cannot be distinguished reliably.',
  },
  {
    id: 'rail',
    name: 'Rail fence',
    icon: Waypoints,
    key: '3',
    label: 'Rails',
    about:
      'Write the message diagonally down and up across the rails. Read each rail from left to right, starting at the top. Decryption restores the original order.',
    view: 'The highlighted symbol moves from its original index to a new one. Spaces and punctuation travel with the text. The diagram follows a window of up to twelve symbols.',
  },
  {
    id: 'enigma',
    name: 'Enigma',
    icon: Settings2,
    key: 'AAA',
    label: 'Rotor positions',
    about:
      'Each letter advances the rotors before the signal passes through them, reflects, and travels back. The same operation decrypts a message when you restore the original starting positions.',
    view: 'This model uses rotors I, II, III, reflector B, ring settings AAA and no plugboard. The windows show positions after stepping. The row below follows the signal from input to output.',
  },
]
const samples = [
  'HELLO WORLD',
  'MEET AT DAWN',
  'SECRET MESSAGE',
  'ATTACK AT DAWN',
  'THE QUICK BROWN FOX',
  'SZEGED AT NIGHT',
]
const empty: Trace = { steps: [], text: '' }

function StepStrip({
  trace,
  index,
  change,
  algo,
}: {
  trace: Trace
  index: number
  change: (n: number) => void
  algo: string
}) {
  const track = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const box = track.current
    if (!box) return
    const node = box.children[index] as HTMLElement
    if (
      node &&
      (node.offsetLeft < box.scrollLeft ||
        node.offsetLeft + node.offsetWidth > box.scrollLeft + box.clientWidth)
    )
      box.scrollLeft = node.offsetLeft - box.clientWidth / 2 + node.offsetWidth / 2
  }, [index, trace])
  const s = trace.steps[index]
  const detail = s
    ? algo === 'rail'
      ? 'Position ' + (s.fromIndex + 1) + ' → ' + (s.toIndex + 1)
      : algo === 'playfair'
        ? s.rule
        : algo === 'enigma'
          ? 'Rotors ' + s.positions
          : s.src + ' ' + (s.delta < 0 ? '−' : '+') + ' ' + Math.abs(s.delta) + ' → ' + s.dst
    : ''
  return (
    <section className="card strip">
      <div className="line">
        <h2>
          <ScanLine size={18} />
          Transformation trace
        </h2>
        <div className="inline">
          <span className="traceDetail mono">{detail}</span>
          {trace.steps.length > 12 && (
            <>
              <button
                className="icon"
                aria-label="Scroll trace left"
                onClick={() => track.current?.scrollBy({ left: -250 })}
              >
                <ChevronLeft size={17} />
              </button>
              <button
                className="icon"
                aria-label="Scroll trace right"
                onClick={() => track.current?.scrollBy({ left: 250 })}
              >
                <ChevronRight size={17} />
              </button>
            </>
          )}
        </div>
      </div>
      {!s ? (
        <p className="muted">Enter a message to see its steps.</p>
      ) : (
        <div className="traceWrap">
          <div className="rowNames">
            <span>Input</span>
            <span>Output</span>
          </div>
          <div className="track" ref={track}>
            {trace.steps.map((v, i) => (
              <button
                key={i}
                className="pair"
                onClick={() => change(i)}
                aria-pressed={i === index}
                title={'Step ' + (i + 1)}
              >
                <b>{visible(v.src)}</b>
                {algo === 'rail' ? <small>#{v.toIndex + 1}</small> : <ArrowDown size={14} />}
                <b>{visible(v.dst)}</b>
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
  )
}

export function Classical() {
  const [algo, select] = useState(names[0]),
    [input, type] = useState(samples[0]),
    [key, setKey] = useState('3')
  const [decrypt, direction] = useState(false),
    [index, step] = useState(0),
    [speed, rate] = useState(1),
    [playing, toggle] = useState(false)
  const [trace, update] = useState<Trace>(empty),
    [error, setError] = useState(''),
    [expand, zoom] = useState(false),
    [ready, setReady] = useState(false)
  const id = algo.id,
    limit = id === 'playfair' && decrypt ? 4000 : 2000,
    number = id === 'caesar' || id === 'rail',
    min = id === 'rail' ? 2 : 0,
    max = id === 'rail' ? 8 : 25
  const swap = () => {
    type(trace.text)
    direction(!decrypt)
  }
  function reset() {
    direction(false)
    type(samples[0])
    setKey(algo.key)
    change(0)
  }
  function change(n: number) {
    step(n)
    toggle(false)
  }
  function sample() {
    direction(false)
    type(samples[(samples.indexOf(input) + 1) % samples.length])
    change(0)
  }
  useEffect(() => {
    change(0)
    setReady(false)
    setError('')
    const controller = new AbortController()
    if (Array.from(input).length > limit) {
      update(empty)
      setError('This input exceeds the ' + limit + ' character limit.')
      return
    }
    const timer = setTimeout(
      () =>
        api<Trace>('classic', { algorithm: id, text: input, key, decrypt }, controller.signal)
          .then((result) => {
            if (!controller.signal.aborted) {
              update(result)
              setReady(true)
            }
          })
          .catch((e) => {
            if (!controller.signal.aborted) {
              update(empty)
              setError(message(e))
            }
          }),
      45,
    )
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [id, input, key, decrypt, limit])
  const total = trace.steps.length
  useEffect(() => {
    if (!playing) return
    if (index >= total - 1) {
      toggle(false)
      return
    }
    const timer = setTimeout(() => step((i) => i + 1), 1000 / speed)
    return () => clearTimeout(timer)
  }, [playing, index, total, speed])
  function play() {
    if (index === total - 1) step(0)
    toggle(!playing)
  }
  const visual = { algo: id, trace, index, decrypt, rails: +key, speed, playing, change, play, rate }
  return (
    <>
      <Head
        title="Classical ciphers"
        sub="Explore how a message transforms, one step at a time."
        guide={
          <div className="prose">
            <h3>{algo.name} cipher</h3>
            <p>{algo.about}</p>
            <p>{algo.view}</p>
            <p>
              Choose Encrypt or Decrypt to reinterpret the input. The swap button moves the current
              result into the input and reverses the direction.
            </p>
            <aside>
              <Lightbulb size={18} />
              These historical methods are for learning only. Use Modern crypto for confidential data.
            </aside>
          </div>
        }
      />
      <div className="tabs" aria-label="Classical cipher selection">
        {names.map((a) => (
          <button
            key={a.id}
            aria-pressed={id === a.id}
            onClick={() => {
              if (a.id !== id) {
                select(a)
                setKey(a.key)
                direction(false)
                change(0)
                update(empty)
              }
            }}
          >
            <a.icon size={17} />
            {a.name}
          </button>
        ))}
      </div>
      <div className="studio">
        <section className="card editor">
          <Switch
            value={decrypt}
            set={direction}
            options={[
              <>
                <LockKeyhole size={16} />
                Encrypt
              </>,
              <>
                <LockKeyholeOpen size={16} />
                Decrypt
              </>,
            ]}
          />
          <div className="textblock">
            <div className="line">
              <label htmlFor="source">{decrypt ? 'Ciphertext' : 'Plaintext'}</label>
              <div className="inline">
                <button className="plain" onClick={sample}>
                  <Dices size={16} />
                  Sample
                </button>
                <span className="divider" />
                <button
                  className="icon"
                  aria-label="Clear input"
                  title="Clear input"
                  disabled={!input}
                  onClick={() => type('')}
                >
                  <X size={16} />
                </button>
              </div>
            </div>
            <div className="textwrap">
              <textarea
                spellCheck={false}
                id="source"
                placeholder="Type your message…"
                autoComplete="off"
                autoCapitalize="none"
                autoCorrect="off"
                value={input}
                onChange={(e) => type(e.target.value)}
              />
              <span className="mono">
                {Array.from(input).length} / {limit}
              </span>
            </div>
          </div>
          <div className="keyline">
            <div className="line">
              <label htmlFor="setting">{algo.label}</label>
              {number ? (
                <div className="stepper">
                  <button
                    aria-label="Decrease key"
                    onClick={() => setKey(String(+key - 1))}
                    disabled={+key <= min}
                  >
                    <Minus size={15} />
                  </button>
                  <output>{key}</output>
                  <button
                    aria-label="Increase key"
                    onClick={() => setKey(String(+key + 1))}
                    disabled={+key >= max}
                  >
                    <Plus size={15} />
                  </button>
                </div>
              ) : (
                <button className="plain" onClick={() => setKey(algo.key)}>
                  <RotateCcw size={14} />
                  Default
                </button>
              )}
            </div>
            {number ? (
              <>
                <input
                  className="range"
                  id="setting"
                  type="range"
                  min={min}
                  max={max}
                  style={{
                    background:
                      'linear-gradient(to right,var(--accent) ' +
                      ((+key - min) / (max - min)) * 100 +
                      '%,var(--line) 0)',
                  }}
                  value={key}
                  onChange={(e) => setKey(e.target.value)}
                />
                <div className="line bounds mono">
                  <span>{min}</span>
                  <span>{max}</span>
                </div>
              </>
            ) : (
              <input
                id="setting"
                autoComplete="off"
                spellCheck={false}
                maxLength={id === 'enigma' ? 3 : 64}
                value={key}
                placeholder={id === 'enigma' ? 'AAA' : 'Enter a keyword'}
                onChange={(e) => setKey(e.target.value.toUpperCase())}
              />
            )}
          </div>
          <div className="textblock">
            <div className="line">
              <strong>{decrypt ? 'Plaintext' : 'Ciphertext'}</strong>
              <div className="inline">
                <button
                  className="plain"
                  title="Swap input and output"
                  onClick={swap}
                  disabled={!ready || !trace.text}
                >
                  <ArrowLeftRight size={15} />
                  Swap
                </button>
                <span className="divider" />
                <CopyButton text={ready ? trace.text : ''} />
              </div>
            </div>
            {error ? (
              <Alert>{error}</Alert>
            ) : (
              <div className={'textwrap answer mono ' + (!trace.text ? 'muted' : '')} aria-live="polite">
                {trace.text || 'Waiting for input…'}
              </div>
            )}
          </div>
        </section>
        <Visual {...visual} expand={() => zoom(true)} />
      </div>
      <StepStrip trace={trace} index={index} change={change} algo={id} />
      <div className="line footnote">
        <span>
          <Lightbulb size={16} />
          Historical ciphers are for learning only.
        </span>
        <button className="plain" onClick={reset}>
          <RotateCcw size={14} />
          Reset example
        </button>
      </div>
      {expand && (
        <Modal title={algo.name + ' visualization'} close={() => zoom(false)}>
          <Visual {...visual} />
        </Modal>
      )}
    </>
  )
}
