import { Bot, Send, User } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  ErrorState,
  Markdown,
  Notice,
  PageHeader,
  Spinner,
} from '../components/ui'
import { api, type AssistantAnswer } from '../lib/api'
import { useAsync } from '../lib/useAsync'

interface Msg {
  role: 'user' | 'assistant'
  content: string
  answer?: AssistantAnswer
}

const SUGGESTIONS = [
  '¿Qué contiene el corpus y cuáles son sus limitaciones?',
  '¿Por qué KH0405 aparece en el ranking de Huánuco?',
  'Resume el experimento E02 de cuerdas suma.',
  'Compara KH0002 y KH0007.',
]

function Evidence({ a }: { a: AssistantAnswer }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="mt-2 text-[11px] text-ink-subtle">
      {a.unsupported_references.length > 0 && (
        <p className="mb-1 text-warning">
          Referencias sin respaldo en la evidencia: {a.unsupported_references.join(', ')}
        </p>
      )}
      <button type="button" className="hover:text-ink" onClick={() => setOpen(!open)}>
        {open ? '▾' : '▸'} Evidencia: {a.evidence.length} consultas · respondió{' '}
        <span className="font-mono text-gb-fg3">{a.models_used.length ? a.models_used.join(', ') : 'ningún modelo'}</span>{' '}
        ({a.provider}) · {a.duration_s}s
        {a.stop !== 'end' && <Badge tone="warning">{a.stop}</Badge>}
      </button>
      {open && (
        <ul className="mt-2 space-y-2">
          {a.evidence.map((e, i) => (
            <li key={i} className="rounded border border-border bg-canvas p-2">
              <p className="font-mono text-gb-fg3">
                {e.tool}({JSON.stringify(e.arguments)}) {e.is_error && <span className="text-danger">error</span>}
              </p>
              <pre className="mt-1 max-h-60 overflow-auto whitespace-pre-wrap font-mono text-[10px] text-ink-muted">
                {JSON.stringify(e.result, null, 1).slice(0, 4000)}
              </pre>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function AssistantPage() {
  const status = useAsync((signal) => api.assistantStatus({ signal }))
  const [msgs, setMsgs] = useState<Msg[]>([])
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<Error | null>(null)
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    // Braces matter: scrollIntoView may return a Promise, which React must not get as a cleanup.
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [msgs, busy])

  const send = async (q: string) => {
    if (!q.trim() || busy) return
    const history = msgs.map(({ role, content }) => ({ role, content }))
    setMsgs((m) => [...m, { role: 'user', content: q }])
    setDraft('')
    setBusy(true)
    setError(null)
    try {
      const a = await api.ask(q, history)
      setMsgs((m) => [...m, { role: 'assistant', content: a.answer || a.detail || '', answer: a }])
    } catch (e) {
      setError(e instanceof Error ? e : new Error(String(e)))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="kv-fade-in grid gap-4 lg:grid-cols-[1fr_300px]">
      <div className="flex min-h-[70vh] flex-col">
        <PageHeader title="Asistente de investigación" description="Responde sólo con datos y resultados del sistema, y muestra la evidencia consultada." />
        <div className="flex-1 space-y-4">
          {msgs.length === 0 && (
            <div className="grid gap-2 sm:grid-cols-2">
              {SUGGESTIONS.map((s) => (
                <button key={s} type="button" onClick={() => send(s)} className="rounded-md border border-border bg-surface px-3 py-2.5 text-left text-xs text-ink-muted transition-colors hover:border-border-strong hover:text-ink">
                  {s}
                </button>
              ))}
            </div>
          )}
          {msgs.map((m, i) => (
            <div key={i} className="kv-fade-in flex gap-3">
              <span className={`mt-0.5 grid size-7 shrink-0 place-items-center rounded-full ${m.role === 'user' ? 'bg-gb-bg2' : 'bg-accent/15 text-accent'}`}>
                {m.role === 'user' ? <User className="size-3.5" /> : <Bot className="size-3.5" />}
              </span>
              <div className="min-w-0 flex-1 rounded-lg border border-border bg-surface px-4 py-3">
                {m.role === 'user' ? <p className="text-sm text-ink">{m.content}</p> : <Markdown>{m.content}</Markdown>}
                {m.answer && <Evidence a={m.answer} />}
              </div>
            </div>
          ))}
          {busy && <div className="flex items-center gap-2 text-xs text-ink-muted"><Spinner /> Consultando datos…</div>}
          {error && <ErrorState error={error} />}
          <div ref={endRef} />
        </div>
        <form
          className="sticky bottom-0 mt-4 flex gap-2 bg-canvas py-3"
          onSubmit={(e) => {
            e.preventDefault()
            void send(draft)
          }}
        >
          <textarea
            aria-label="Pregunta"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault()
                void send(draft)
              }
            }}
            rows={2}
            placeholder="Pregunta sobre un quipu, un experimento o el ranking…"
            className="min-h-[44px] flex-1 resize-none rounded-md border border-border bg-surface-raised px-3 py-2 text-sm text-ink placeholder:text-ink-subtle focus:border-border-strong focus:outline-none"
          />
          <Button type="submit" variant="primary" disabled={busy || !draft.trim()} aria-label="Enviar"><Send className="size-4" /></Button>
        </form>
      </div>
      <div className="space-y-4 lg:pt-14">
        <Card>
          <CardHeader title="Proveedor" />
          <CardBody className="space-y-2 text-xs">
            {status.status === 'success' && (
              <>
                <p><Badge tone={status.data.active === 'offline' ? 'warning' : 'success'}>{status.data.active}</Badge> <span className="font-mono text-ink-muted">{status.data.model}</span></p>
                {status.data.active === 'offline' && (
                  <p className="text-ink-muted">Sin credenciales de LLM: el asistente muestra la evidencia sin redactarla. Define <span className="font-mono">ANTHROPIC_API_KEY</span> o usa <span className="font-mono">ant auth login</span>.</p>
                )}
              </>
            )}
            {status.status === 'error' && <ErrorState error={status.error} />}
          </CardBody>
        </Card>
        <Notice title="Reglas del asistente">
          Distingue datos observados, resultados derivados, inferencias y especulación. No sustituye a los cálculos ni
          inventa valores; un NULL no es cero; un buen puesto en el ranking no es un desciframiento.
        </Notice>
        {status.status === 'success' && (
          <Card>
            <CardHeader title="Herramientas disponibles" />
            <CardBody>
              <ul className="space-y-1.5 text-[11px]">
                {status.data.tools.map((t) => <li key={t.name}><span className="font-mono text-gb-fg2">{t.name}</span> <span className="text-ink-subtle">— {t.description}</span></li>)}
              </ul>
            </CardBody>
          </Card>
        )}
      </div>
    </div>
  )
}
