import { useState, useEffect, useRef } from 'react'
import {
  KeyRound,
  LockKeyhole,
  LockKeyholeOpen,
  ShieldCheck,
  Signature,
  RefreshCw,
  ArrowLeftRight,
  Download,
  FileKey,
  Import,
  Hash,
  FileText,
  Text,
  Fingerprint,
  Trash2,
} from 'lucide-react'
import {
  Alert,
  Head,
  api,
  Switch,
  Secret,
  Panel,
  Output,
  FileBox,
  read64,
  download,
  useTask,
  type Pair,
  type Result,
  Run,
  from64,
  Modal,
  bytes,
} from './shared'
const modes: [React.ReactNode, React.ReactNode] = [
  <>
    <LockKeyhole size={16} />
    Encrypt
  </>,
  <>
    <LockKeyholeOpen size={16} />
    Decrypt
  </>,
]
const empty = { private: '', public: '' }
export type Keys = { rsa: Pair; ed25519: Pair }
export const emptyKeys: Keys = { rsa: empty, ed25519: empty }
export type KeyProps = { keys: Keys; setKeys: React.Dispatch<React.SetStateAction<Keys>> }
const advice =
  'Use a unique passphrase and keep a separate backup. Lost passphrases cannot be recovered.'

function Aes({ files }: { files: boolean }) {
  const [decrypt, direction] = useState(false),
    [data, setData] = useState(''),
    [file, setFile] = useState<File | null>(null)
  const [result, setResult] = useState(''),
    [downloaded, mark] = useState(false),
    [pwd, setPwd] = useState(''),
    [confirm, repeat] = useState(''),
    task = useTask()
  const clear = () => {
    setResult('')
    mark(false)
    task.clear()
  }
  function mode(b: boolean) {
    if (b === decrypt) return
    setData('')
    setFile(null)
    direction(b)
    clear()
    setPwd('')
    repeat('')
  }
  async function process() {
    if (!pwd) throw new Error('Provide a passphrase.')
    if (!decrypt && pwd !== confirm) throw new Error('Passphrases must match.')
    const raw = files ? await read64(file, decrypt ? 49 : 0) : data
    const response = await api('aes', { decrypt, binary: files, data: raw, password: pwd })
    setResult(response.text)
    setPwd('')
    repeat('')
    if (files) {
      save(response.text)
      mark(true)
    }
  }
  function save(raw: string) {
    const name = file!.name
    const output = decrypt
      ? /\.clab$/i.test(name)
        ? name.slice(0, -5) || 'restored'
        : name + '.restored'
      : name + '.clab'
    download(from64(raw), output)
  }
  const action = (decrypt ? 'Decrypt' : 'Encrypt') + (files ? ' file' : ' message')
  return (
    <div className="columns">
      <Panel title={files ? 'File encryption' : 'AES-256-GCM'} icon={files ? FileKey : LockKeyhole}>
        <Switch value={decrypt} set={mode} options={modes} disabled={task.busy} />
        {files ? (
          <FileBox
            file={file}
            disabled={task.busy}
            set={(v) => {
              setFile(v)
              clear()
            }}
          />
        ) : (
          <label>
            {decrypt ? 'Ciphertext (Base64)' : 'Plaintext'}
            <textarea
              autoCapitalize="none"
              autoCorrect="off"
              autoComplete="off"
              placeholder={decrypt ? 'Paste a CipherLab envelope' : 'Enter your message'}
              disabled={task.busy}
              spellCheck={false}
              value={data}
              onChange={(e) => {
                setData(e.target.value)
                clear()
              }}
            />
          </label>
        )}
        <Secret
          value={pwd}
          disabled={task.busy}
          set={(v) => {
            setPwd(v)
            clear()
          }}
          hint={decrypt ? 'Original passphrase' : undefined}
        />
        {!decrypt && (
          <Secret
            value={confirm}
            disabled={task.busy}
            set={(v) => {
              repeat(v)
              clear()
            }}
            label="Confirm passphrase"
            hint="Repeat your passphrase"
          />
        )}
        <Alert>{task.error}</Alert>
        <Run busy={task.busy} disabled={files ? !file : !data} onClick={() => task.run(process)}>
          {decrypt ? <LockKeyholeOpen size={17} /> : <LockKeyhole size={17} />}
          {action}
        </Run>
      </Panel>
      <Panel title={files ? 'Local file workflow' : 'Message output'} icon={ShieldCheck}>
        {files ? (
          <>
            <div className="fileIllustration">
              <FileText size={42} />
              <span>····</span>
              <LockKeyhole size={30} />
              <span>····</span>
              <FileKey size={42} />
            </div>
            {file && downloaded && (
              <>
                <Alert success>Your file is ready. Check your downloads.</Alert>
                <button className="secondary" onClick={() => save(result)}>
                  <Download size={16} />
                  Download again
                </button>
              </>
            )}
            <p>
              The original stays in place. Encryption downloads a new <code>.clab</code> file. For
              decryption, select that file and enter its passphrase.
            </p>
            <p>The filename and file size remain visible. Choose a neutral name for sensitive files.</p>
          </>
        ) : (
          <>
            <Output value={result} label={decrypt ? 'Recovered text' : 'Ciphertext (Base64)'} />
            <button
              className="secondary"
              disabled={!result || task.busy}
              onClick={() => {
                mode(!decrypt)
                setData(result)
              }}
            >
              <ArrowLeftRight size={16} />
              Use result as input
            </button>
          </>
        )}
        <div className="rule" />
        <h3>What protects the data?</h3>
        <p>
          Argon2id derives a key from your passphrase and a fresh salt. AES-GCM encrypts the data and
          authenticates it before decryption releases any output.
        </p>
        <aside>{advice}</aside>
      </Panel>
    </div>
  )
}

export function Files() {
  return (
    <>
      <Head
        title="File encryption"
        sub="Protect local files with a passphrase or restore a CipherLab backup."
      />
      <Aes files />
    </>
  )
}

function KeyBox({
  kind,
  pair,
  set,
  disabled,
}: {
  kind: keyof Keys
  pair: Pair
  set: (p: Pair) => void
  disabled: boolean
}) {
  const task = useTask(),
    [dialog, show] = useState(''),
    [password, setPassword] = useState(''),
    [check, setCheck] = useState(''),
    [file, choose] = useState<File | null>(null)
  const label = kind === 'rsa' ? 'RSA-3072' : 'Ed25519'
  const [keyWarning, warn] = useState('')
  const request = useRef<AbortController | null>(null)
  useEffect(() => () => request.current?.abort(), [])
  const start = () => {
    request.current?.abort()
    request.current = new AbortController()
    warn('')
    return request.current.signal
  }
  const clear = () => {
    request.current?.abort()
    warn('')
    show('')
    setPassword('')
    setCheck('')
    choose(null)
    task.clear()
  }
  async function generate() {
    if (
      (pair.private || pair.public) &&
      !window.confirm('Replace the current keys? Save the private key first if you need it again.')
    )
      return
    const signal = start()
    const result = await api<Pair>('keys', { kind }, signal)
    if (!signal.aborted) set(result)
  }
  async function savePublic() {
    const signal = start()
    const result = await api('export-public', { kind, pem: pair.public }, signal)
    if (!signal.aborted) download(result.text, kind + '.public.pem')
  }
  async function submit() {
    const signal = start()
    if (dialog === 'export') {
      if (password !== check) throw new Error('Passphrases must match.')
      const result = await api('aes', { password, data: pair.private }, signal)
      if (signal.aborted) return
      download(from64(result.text), kind + '.private.clab')
    } else {
      if (!file || file.size > 16384) throw new Error('Choose a small encrypted private key file.')
      const data = await read64(file)
      const result = await api<Pair>('import', { kind, password, data }, signal)
      if (signal.aborted) return
      if (
        (pair.public || pair.private) &&
        !window.confirm('Replace the current keys with the imported pair?')
      )
        return
      set(result)
    }
    clear()
  }
  return (
    <Panel title={label + ' keys'} icon={KeyRound}>
      <p>
        Keys stay in this tab until you clear them, reload or close it. Save a protected copy of the
        private key if you need it later.
      </p>
      <Run onClick={() => task.run(generate)} busy={task.busy && !dialog} disabled={disabled}>
        <RefreshCw size={16} />
        Generate key pair
      </Run>
      <label>
        Public key (PEM)
        <textarea
          autoCapitalize="none"
          autoCorrect="off"
          className="pem"
          autoComplete="off"
          readOnly={!!pair.private}
          disabled={disabled || task.busy}
          value={pair.public}
          placeholder="Generate a pair or paste a public key"
          spellCheck={false}
          onChange={(e) => {
            const value = e.target.value
            const privateKey = /PRIVATE KEY/i.test(value)
            const tooLong = value.length > 8192
            task.clear()
            warn(
              privateKey
                ? 'Paste a public PEM only. Use Load private key for encrypted keys.'
                : tooLong
                  ? 'Public keys must fit within 8,192 characters.'
                  : '',
            )
            set({ private: '', public: privateKey || tooLong ? '' : value })
          }}
        />
      </label>
      <Alert>{keyWarning}</Alert>
      {pair.private && <small>Clear the pair before pasting another public key.</small>}
      <div className="line">
        <small>{pair.private ? 'Private key loaded' : 'No private key loaded'}</small>
        <button
          className="plain"
          disabled={disabled || task.busy || !(pair.private || pair.public)}
          onClick={() => {
            if (window.confirm('Clear both keys from memory?')) {
              clear()
              set(empty)
            }
          }}
        >
          <Trash2 size={15} />
          Clear keys
        </button>
      </div>
      <button
        className="secondary"
        disabled={disabled || task.busy || !pair.public}
        onClick={() => task.run(savePublic)}
      >
        <Download size={16} />
        Save public key
      </button>
      <button
        className="secondary"
        disabled={disabled || task.busy || !pair.private}
        onClick={() => {
          clear()
          show('export')
        }}
      >
        <FileKey size={16} />
        Save encrypted private key
      </button>
      <button
        className="plain"
        disabled={disabled || task.busy}
        onClick={() => {
          clear()
          show('import')
        }}
      >
        <Import size={16} />
        Load private key
      </button>
      {!dialog && <Alert>{task.error}</Alert>}
      {dialog && (
        <Modal
          title={(dialog === 'export' ? 'Save' : 'Load') + ' private key'}
          close={() => {
            if (!task.busy) clear()
          }}
        >
          <div className="stack">
            {dialog === 'import' && (
              <FileBox file={file} set={choose} accept=".clab" disabled={task.busy} maxSize="16 KiB" />
            )}
            <Secret
              disabled={task.busy}
              value={password}
              set={setPassword}
              hint={dialog === 'import' ? 'Key passphrase' : undefined}
            />
            {dialog === 'export' && (
              <Secret
                disabled={task.busy}
                value={check}
                set={setCheck}
                label="Confirm passphrase"
                hint="Repeat your passphrase"
              />
            )}
            <Alert>{task.error}</Alert>
            <Run busy={task.busy} onClick={() => task.run(submit)}>
              {dialog === 'export' ? 'Save protected copy' : 'Load key pair'}
            </Run>
          </div>
        </Modal>
      )}
    </Panel>
  )
}

function Asymmetric({ keys, setKeys, sign }: { sign: boolean } & KeyProps) {
  const kind = sign ? 'ed25519' : 'rsa',
    pair = keys[kind],
    task = useTask()
  const [reverse, flip] = useState(false),
    [data, setData] = useState(''),
    [sig, setSig] = useState(''),
    [result, save] = useState<Result | null>(null)
  const op = sign ? (reverse ? 'verify' : 'sign') : reverse ? 'decrypt' : 'encrypt'
  const usesPrivate = sign ? !reverse : reverse
  const clear = () => {
    save(null)
    task.clear()
  }
  async function go() {
    if (Array.from(data).length > 100000) throw new Error('Use up to 100,000 characters.')
    const pem = usesPrivate ? pair.private : pair.public
    if (!pem)
      throw new Error(
        usesPrivate
          ? 'Generate a key pair or load a private key first.'
          : 'Provide a public key or generate a pair first.',
      )
    save(await api('public', { op, pem, data, signature: sig }))
  }
  const mode = (b: boolean) => {
    if (reverse !== b) {
      flip(b)
      clear()
      if (!sign) setData('')
    }
  }
  return (
    <div className="columns">
      <Panel title={sign ? 'Ed25519' : 'RSA-OAEP'} icon={sign ? Signature : LockKeyhole}>
        <Switch
          value={reverse}
          set={mode}
          options={sign ? ['Sign', 'Verify'] : modes}
          disabled={task.busy}
        />
        <label>
          {op === 'decrypt' ? 'Ciphertext (Base64)' : 'Message'}
          <textarea
            autoCapitalize="none"
            autoCorrect="off"
            autoComplete="off"
            disabled={task.busy}
            placeholder={op === 'decrypt' ? 'Paste an encrypted message' : 'Enter your message'}
            spellCheck={false}
            value={data}
            onChange={(e) => {
              setData(e.target.value)
              clear()
            }}
          />
        </label>
        {op === 'verify' && (
          <label>
            Signature (Base64)
            <textarea
              autoCapitalize="none"
              autoCorrect="off"
              spellCheck={false}
              autoComplete="off"
              className="short"
              value={sig}
              disabled={task.busy}
              onChange={(e) => {
                setSig(e.target.value)
                clear()
              }}
            />
          </label>
        )}
        <small>
          {op === 'encrypt'
            ? bytes(data).length + ' UTF-8 bytes · 318 max with RSA-3072'
            : usesPrivate
              ? 'Uses your private key'
              : 'Uses the public key'}{' '}
        </small>
        <Run busy={task.busy} disabled={!data || (op === 'verify' && !sig)} onClick={() => task.run(go)}>
          {op.charAt(0).toUpperCase() + op.slice(1)} {op === 'verify' ? 'signature' : 'message'}
        </Run>
        <Alert>{task.error}</Alert>
        {op === 'verify' ? (
          result && (
            <Alert success={!!result.match}>
              {result.match ? 'Signature verified.' : 'Signature is invalid for this key and message.'}
            </Alert>
          )
        ) : (
          <>
            <Output
              value={result?.text || ''}
              label={sign ? 'Signature (Base64)' : reverse ? 'Plaintext' : 'Ciphertext (Base64)'}
            />
            <button
              className="secondary"
              disabled={!result?.text || task.busy}
              onClick={() => {
                if (!result) return
                mode(!reverse)
                if (sign) setSig(result.text)
                else setData(result.text)
              }}
            >
              <ArrowLeftRight size={16} />
              {sign ? 'Try verification' : 'Use result as input'}
            </button>
          </>
        )}
      </Panel>
      <KeyBox
        kind={kind}
        pair={pair}
        disabled={task.busy}
        set={(p) => {
          setKeys((current) => ({ ...current, [kind]: p }))
          clear()
        }}
      />
    </div>
  )
}

export function Modern(props: KeyProps) {
  const [rsa, select] = useState(false)
  return (
    <>
      <Head
        title="Modern crypto"
        sub="Encrypt and decrypt text with a passphrase or a key pair."
        guide={
          <div className="prose">
            <h3>AES-256-GCM</h3>
            <p>
              Share the passphrase through a separate trusted channel. Save the complete Base64 result,
              including its salt, nonce and authentication tag.
            </p>
            <h3>RSA-OAEP</h3>
            <p>
              Use a trusted recipient’s public key for a short message. Only the matching private key
              should decrypt it. Verify the public key separately. RSA encryption alone does not
              establish who sent a message.
            </p>
          </div>
        }
      />
      <div className="tabs">
        <button aria-pressed={!rsa} onClick={() => select(false)}>
          <LockKeyhole size={16} />
          AES-256-GCM
        </button>
        <button aria-pressed={rsa} onClick={() => select(true)}>
          <KeyRound size={16} />
          RSA-OAEP
        </button>
      </div>
      {rsa ? <Asymmetric {...props} sign={false} /> : <Aes files={false} />}
    </>
  )
}
export function Signatures(props: KeyProps) {
  return (
    <>
      <Head
        title="Digital signatures"
        sub="Sign a message, then verify it with a trusted public key."
        guide={
          <div className="prose">
            <p>
              Generate an Ed25519 key pair, type a message and sign it. Choose Try verification, then
              verify the original. Edit one character of the message and verify again.
            </p>
            <p>
              Verification checks that the message matches the signature and the public key. It does not
              conceal the message. Obtain the public key through a trusted channel.
            </p>
          </div>
        }
      />
      <Asymmetric {...props} sign />
    </>
  )
}

export function Hashes() {
  const [algo, select] = useState('sha256'),
    [input, setInput] = useState(''),
    [file, setFile] = useState<File | null>(null),
    [files, mode] = useState(false)
  const [expected, setExpected] = useState(''),
    [result, setResult] = useState<Result | null>(null),
    task = useTask()
  const clear = () => {
    setResult(null)
    task.clear()
  }
  async function compute() {
    setResult(
      await api('hash', { algo, data: files ? await read64(file) : input, binary: files, expected }),
    )
  }
  return (
    <>
      <Head
        title="Hash functions"
        sub="Compute a fingerprint for text or a file and compare it with a trusted checksum."
      />
      <div className="tabs">
        {['sha256', 'sha512'].map((a) => (
          <button
            key={a}
            aria-pressed={algo === a}
            disabled={task.busy}
            onClick={() => {
              select(a)
              setExpected('')
              clear()
            }}
          >
            <Hash size={16} />
            SHA-{a.slice(3)}
          </button>
        ))}
      </div>
      <div className="columns">
        <Panel title="Input" icon={FileText}>
          <Switch
            value={files}
            set={(v) => {
              mode(v)
              clear()
            }}
            disabled={task.busy}
            options={[
              <>
                <Text size={16} />
                Text
              </>,
              <>
                <FileText size={16} />
                File
              </>,
            ]}
          />
          {files ? (
            <FileBox
              file={file}
              set={(f) => {
                setFile(f)
                clear()
              }}
              disabled={task.busy}
            />
          ) : (
            <label>
              Text (UTF-8)
              <textarea
                autoCapitalize="none"
                autoCorrect="off"
                autoComplete="off"
                disabled={task.busy}
                value={input}
                spellCheck={false}
                onChange={(e) => {
                  setInput(e.target.value)
                  clear()
                }}
                placeholder="Enter text or hash an empty string"
              />
            </label>
          )}
          <label>
            Expected checksum (optional)
            <input
              disabled={task.busy}
              autoComplete="off"
              spellCheck={false}
              placeholder="Paste hexadecimal digest"
              value={expected}
              onChange={(e) => {
                setExpected(e.target.value)
                clear()
              }}
            />
          </label>
          <Alert>{task.error}</Alert>
          <Run busy={task.busy} disabled={files && !file} onClick={() => task.run(compute)}>
            {expected ? 'Check integrity' : 'Calculate hash'}
          </Run>
        </Panel>
        <Panel title="Digest" icon={Fingerprint}>
          <Output
            label={algo === 'sha256' ? 'SHA-256 · 64 hex characters' : 'SHA-512 · 128 hex characters'}
            value={result?.text || ''}
          />
          {result?.match != null && (
            <Alert success={result.match}>
              {result.match ? 'Checksums match.' : 'Checksum mismatch.'}
            </Alert>
          )}
          <p>
            A hash is a one-way fingerprint. Compare it with a value from a trusted source to check file
            integrity. Text is hashed exactly as entered, including line breaks.
          </p>
          <aside>Try hashing “hello” twice. Then change the capital H and compare the results.</aside>
        </Panel>
      </div>
    </>
  )
}
