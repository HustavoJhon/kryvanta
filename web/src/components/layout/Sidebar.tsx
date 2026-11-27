import { X } from 'lucide-react'
import { NavLink } from 'react-router'
import { cn } from '../../lib/cn'
import { NAV_ITEMS } from './nav'

function Brand() {
  return (
    <div className="flex items-center gap-2.5">
      <img src="/favicon.svg" alt="" className="size-7" />
      <div className="leading-tight">
        <p className="text-sm font-semibold tracking-wide text-ink">KRYVANTA</p>
        <p className="font-mono text-[10px] text-ink-subtle">Quipu 2026</p>
      </div>
    </div>
  )
}

function NavList({ onNavigate }: { onNavigate?: () => void }) {
  const sections: { id: 'research' | 'system'; label: string }[] = [
    { id: 'research', label: 'Investigación' },
    { id: 'system', label: 'Referencia' },
  ]
  return (
    <nav aria-label="Principal" className="flex flex-col gap-5">
      {sections.map((sec) => (
        <div key={sec.id} className="flex flex-col gap-0.5">
          <p className="px-3 pb-1 font-mono text-[10px] uppercase tracking-widest text-ink-subtle">
            {sec.label}
          </p>
          {NAV_ITEMS.filter((n) => n.section === sec.id).map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              onClick={onNavigate}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors',
                  isActive
                    ? 'bg-surface-raised text-accent'
                    : 'text-ink-muted hover:bg-surface-raised/60 hover:text-ink',
                )
              }
            >
              <Icon className="size-4" aria-hidden />
              {label}
            </NavLink>
          ))}
        </div>
      ))}
    </nav>
  )
}

interface SidebarProps {
  mobileOpen: boolean
  onClose: () => void
}

export function Sidebar({ mobileOpen, onClose }: SidebarProps) {
  return (
    <>
      {/* Desktop */}
      <aside className="hidden w-60 shrink-0 flex-col gap-6 border-r border-border bg-surface px-3 py-5 lg:flex">
        <div className="px-2">
          <Brand />
        </div>
        <NavList />
      </aside>

      {/* Mobile drawer */}
      <div
        className={cn('fixed inset-0 z-40 lg:hidden', mobileOpen ? '' : 'pointer-events-none')}
        aria-hidden={!mobileOpen}
      >
        <div
          className={cn(
            'absolute inset-0 bg-black/60 transition-opacity',
            mobileOpen ? 'opacity-100' : 'opacity-0',
          )}
          onClick={onClose}
        />
        <aside
          className={cn(
            'absolute inset-y-0 left-0 flex w-64 flex-col gap-6 border-r border-border bg-surface px-3 py-5 transition-transform',
            mobileOpen ? 'translate-x-0' : '-translate-x-full',
          )}
        >
          <div className="flex items-center justify-between px-2">
            <Brand />
            <button
              type="button"
              onClick={onClose}
              className="rounded p-1 text-ink-muted hover:text-ink"
              aria-label="Cerrar menú"
            >
              <X className="size-5" />
            </button>
          </div>
          <NavList onNavigate={onClose} />
        </aside>
      </div>
    </>
  )
}
