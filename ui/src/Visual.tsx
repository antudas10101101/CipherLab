import { useEffect, useRef } from 'react'
import { arc } from 'd3-shape'
import {
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  Maximize2,
  Pause,
  Play,
  RotateCcw,
  Activity,
  ChevronDown,
} from 'lucide-react'

const ABC = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
const tau = 2 * Math.PI
const tick = 360 / 26
const outer = arc()({
  innerRadius: 118,
  outerRadius: 154,
  startAngle: -tau / 52 + 0.004,
  endAngle: tau / 52 - 0.004,
})!
const inner = arc()({
  innerRadius: 84,
  outerRadius: 116,
  startAngle: -tau / 52 + 0.005,
  endAngle: tau / 52 - 0.005,
})!
export type Step = {
  src: string
  dst: string
  delta: number
  keyword: string
  rule: string
  positions: string
  signal: string
  row: number
  col: number
  fromIndex: number
  toIndex: number
}
export type Trace = { steps: Step[]; text: string; square?: string }
export const visible = (s: string) => (s === ' ' ? '␣' : s === '\n' ? '↵' : s === '\t' ? '⇥' : s)
const signed = (n: number) => (n >= 0 ? '+' : '−') + Math.abs(n)

function Wheel({ step, keyword }: { step?: Step; keyword: boolean }) {
  const offset = step ? ABC.indexOf(step.src) : 0
  const delta = step?.delta ?? 0
  // Use the nearest equivalent orientation to avoid a full turn at the alphabet boundary.
  const angle = useRef(0)
  const target = -offset * tick + Math.round((angle.current + offset * tick) / 360) * 360
  useEffect(() => {
    angle.current = target
  }, [target])
  const rotation = { transform: 'rotate(' + target + 'deg)' }
  return (
    <svg
      className="wheel"
      viewBox="-200 -178 400 356"
      role="img"
      aria-label={step ? step.src + ' maps to ' + step.dst : 'Alphabet wheel'}
    >
      <circle r="167" fill="none" stroke="#42454a" strokeWidth=".8" />
      {Array.from({ length: 156 }, (_, i) => (
        <path
          key={i}
          d={i % 6 === 0 ? 'M0 -156V-164' : 'M0 -158V-161'}
          stroke={i % 6 === 0 ? '#aaaeb3' : '#626469'}
          strokeWidth={i % 6 === 0 ? 1.2 : 0.75}
          transform={'rotate(' + (i * 360) / 156 + ')'}
        />
      ))}
      <circle r="154" fill="#25272b" />
      <circle r="116" fill="#202226" />
      {[154, 117, 83, 77].map((r) => (
        <circle key={r} r={r} fill="none" stroke={r === 77 ? '#47494c' : '#626468'} strokeWidth=".9" />
      ))}
      <g className="alphabet" style={rotation}>
        {Array.from(ABC, (letter, i) => {
          const on = !!step && i === offset
          return (
            <g key={letter} transform={'rotate(' + i * tick + ')'}>
              <path
                d={outer}
                stroke={on ? '#fe8048' : '#414348'}
                strokeWidth=".8"
                fill={on ? '#ff6833' : 'none'}
              />
              <path
                d={inner}
                stroke={on ? '#ff7644' : '#3e4146'}
                strokeWidth={on ? '1.5' : '.7'}
                fill={on ? '#583323' : 'none'}
              />
              <text y="-135.5" className="engraved" fill={on ? '#171619' : '#f6f5ef'}>
                {letter}
              </text>
              <text y="-99.3" className="engraved inside" fill={on ? '#ff9163' : '#efad89'}>
                {ABC[(i + delta + 26) % 26]}
              </text>
            </g>
          )
        })}
      </g>
      <path d="M-5 -173h10L0 -165Z" fill="#ff7940" />
      <circle r="73" fill="#191b1e" />
      <g fill="#fdfcf8" className="centerText">
        <text x="-36" y="-3">
          {step?.src || '·'}
        </text>
        <text x="36" y="-3">
          {step?.dst || '·'}
        </text>
        <path
          d="M-11 -5H11M4 -12L11 -5L4 2"
          fill="none"
          stroke="#ff733c"
          strokeWidth="2.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <text y="29" className="svgLabel" fill="#b9bbbf">
          {step ? (keyword ? 'KEY ' + step.keyword + '  ' : 'SHIFT ') + signed(delta) : 'READY'}
        </text>
      </g>
    </svg>
  )
}

function Grid({ step, square }: { step: Step; square: string }) {
  return (
    <div className="vizInner">
      <div className="square">
        {Array.from(square).map((c) => (
          <span key={c} className={step?.src.includes(c) ? 'lit' : step?.dst.includes(c) ? 'dest' : ''}>
            {c}
          </span>
        ))}
      </div>
      <div className="inline">
        {step?.src || '–'}
        <ArrowRight size={17} />
        {step?.dst || '–'}
        <small>{step?.rule}</small>
      </div>
    </div>
  )
}

function Rails({
  step,
  trace,
  decrypt,
  rails,
}: {
  step: Step
  trace: Trace
  decrypt: boolean
  rails: number
}) {
  const first = Math.max(0, Math.min(trace.steps.length - 12, (step?.col || 0) - 5))
  const count = Math.max(1, Math.min(12, trace.steps.length))
  const points = trace.steps
    .filter((s) => s.col >= first && s.col < first + count)
    .sort((a, b) => a.col - b.col)
  const x = (i: number) => 200 + (i - (count - 1) / 2) * 30,
    y = (i: number) => 134 + (i - (rails - 1) / 2) * Math.min(68, 218 / (rails - 1))
  return (
    <div className="vizInner">
      <svg viewBox="0 0 400 268" width="100%" role="img" aria-label="Rail fence zigzag">
        {Array.from({ length: rails }, (_, r) => (
          <path key={r} d={'M12 ' + y(r) + 'H388'} stroke="#63656b" strokeDasharray="4 5" />
        ))}
        <polyline
          points={points.map((s, i) => x(i) + ',' + y(s.row)).join(' ')}
          fill="none"
          stroke="#ff7943"
          strokeWidth="1.5"
        />
        {points.map((s, i) => (
          <g key={s.col}>
            <circle
              cx={x(i)}
              cy={y(s.row)}
              r="13"
              stroke="#fe8150"
              fill={s === step ? '#ff6833' : '#222326'}
            />
            <text className="engraved" x={x(i)} y={y(s.row) + 1} fill="#fff">
              {visible(s.src)}
            </text>
          </g>
        ))}
      </svg>
      {step && (
        <div className="inline">
          Rail {step.row + 1}
          <small>
            {decrypt ? 'Restore' : 'Move'} {step.fromIndex + 1} → {step.toIndex + 1}
          </small>
        </div>
      )}
    </div>
  )
}

function Rotors({ step }: { step: Step }) {
  return (
    <div className="vizInner">
      <div className="rotors">
        {['I', 'II', 'III'].map((name, i) => {
          const pos = ABC.indexOf(step?.positions[i] || 'A')
          return (
            <div key={name}>
              <small>{name}</small>
              {[-1, 0, 1].map((n) => (
                <span key={n} className={!n ? 'lit' : ''}>
                  {ABC[(pos + n + 26) % 26]}
                </span>
              ))}
            </div>
          )
        })}
      </div>
      <div className="inline">{Array.from(step?.signal ?? '').join(' › ') || 'Ready'}</div>
    </div>
  )
}

export type VisualProps = {
  algo: string
  trace: Trace
  index: number
  decrypt: boolean
  rails: number
  playing: boolean
  speed: number
  change: (n: number) => void
  play: () => void
  rate: (n: number) => void
  expand?: () => void
}
export function Visual(p: VisualProps) {
  const { algo, trace, index, decrypt, playing, speed, change, play, rate, expand } = p
  const step = trace.steps[index],
    total = trace.steps.length
  const title =
    (
      {
        playfair: 'Key square',
        rail: 'Rail pattern',
        enigma: 'Rotor positions',
        vigenere: 'Vigenère wheel',
      } as Record<string, string>
    )[algo] || 'Cipher wheel'
  return (
    <section className="visual">
      <div className="line">
        <h2>
          <Activity size={18} />
          {title}
        </h2>
        {expand ? (
          <button
            className="icon"
            title="Expand visualization"
            aria-label="Expand visualization"
            onClick={expand}
          >
            <Maximize2 size={17} />
          </button>
        ) : (
          <span className="mono">LIVE TRACE</span>
        )}
      </div>
      <div className="canvas">
        <div className="crosshairs" aria-hidden>
          {['tl', 'tr', 'bl', 'br'].map((c) => (
            <span key={c} className={c}>
              +
            </span>
          ))}
        </div>
        {algo === 'playfair' ? (
          <Grid step={step} square={trace.square || ''} />
        ) : algo === 'rail' ? (
          <Rails step={step} trace={trace} decrypt={decrypt} rails={p.rails} />
        ) : algo === 'enigma' ? (
          <Rotors step={step} />
        ) : (
          <Wheel step={step} keyword={algo === 'vigenere'} />
        )}
      </div>
      <div className="transport">
        <div className="count mono">
          <span>{String(total ? index + 1 : 0).padStart(2, '0')}</span> /{' '}
          {String(total).padStart(2, '0')}
        </div>
        <div className="controls">
          <button
            className="icon"
            title="Previous step"
            aria-label="Previous step"
            disabled={!index}
            onClick={() => change(index - 1)}
          >
            <ChevronLeft size={21} />
          </button>
          <button
            className="play"
            title={playing ? 'Pause' : 'Play'}
            aria-label={playing ? 'Pause' : 'Play'}
            disabled={total < 2}
            onClick={play}
          >
            {playing ? <Pause size={17} fill="currentColor" /> : <Play size={17} fill="currentColor" />}
          </button>
          <button
            className="icon"
            title="Next step"
            aria-label="Next step"
            disabled={index >= total - 1}
            onClick={() => change(index + 1)}
          >
            <ChevronRight size={21} />
          </button>
        </div>
        <div className="inline rates">
          <button
            className="icon"
            onClick={() => change(0)}
            aria-label="Restart trace"
            title="Restart trace"
          >
            <RotateCcw size={15} />
          </button>
          <label>
            <select aria-label="Playback speed" value={speed} onChange={(e) => rate(+e.target.value)}>
              {[0.5, 1, 1.5, 2].map((n) => (
                <option key={n} value={n}>
                  {n}×
                </option>
              ))}
            </select>
            <ChevronDown size={12} />
          </label>
        </div>
      </div>
    </section>
  )
}
