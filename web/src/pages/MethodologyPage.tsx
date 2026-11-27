import { NavLink, useParams } from 'react-router'
import { Card, CardBody, ErrorState, LoadingState, Markdown, PageHeader } from '../components/ui'
import { api } from '../lib/api'
import { cn } from '../lib/cn'
import { useAsync } from '../lib/useAsync'

const TITLES: Record<string, string> = {
  METHODOLOGY: 'Metodología',
  EXPERIMENTS: 'Experimentos y resultados',
  DATA: 'Datos y licencia',
  ARCHITECTURE: 'Arquitectura',
}

export function MethodologyPage() {
  const { doc: param } = useParams()
  const doc = param ?? 'METHODOLOGY'
  const index = useAsync((signal) => api.docsIndex({ signal }))
  const page = useAsync((signal) => api.doc(doc, { signal }), [doc])
  return (
    <div className="kv-fade-in">
      <PageHeader title="Documentación metodológica" description="Definiciones, parámetros y decisiones, generadas desde docs/ del repositorio." />
      <div className="grid gap-4 lg:grid-cols-[200px_1fr]">
        <nav aria-label="Documentos" className="flex gap-1 lg:flex-col">
          {index.status === 'success' &&
            index.data.items.map((d) => (
              <NavLink
                key={d}
                to={`/metodologia/${d}`}
                className={({ isActive }) =>
                  cn('rounded-md px-3 py-1.5 text-sm', isActive || (d === 'METHODOLOGY' && !param) ? 'bg-surface-raised text-accent' : 'text-ink-muted hover:text-ink')
                }
              >
                {TITLES[d] ?? d}
              </NavLink>
            ))}
        </nav>
        <Card>
          <CardBody className="px-6 py-5">
            {page.status === 'loading' && <LoadingState />}
            {page.status === 'error' && <ErrorState error={page.error} onRetry={page.reload} />}
            {page.status === 'success' && <Markdown>{page.data.markdown}</Markdown>}
          </CardBody>
        </Card>
      </div>
    </div>
  )
}
