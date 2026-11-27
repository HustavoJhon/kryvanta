import { Menu } from 'lucide-react'
import { useLocation } from 'react-router'
import { ApiStatus } from './ApiStatus'
import { NAV_ITEMS } from './nav'

export function Header({ onOpenMenu }: { onOpenMenu: () => void }) {
  const { pathname } = useLocation()
  const current = NAV_ITEMS.find((item) =>
    item.to === '/' ? pathname === '/' : pathname.startsWith(item.to),
  )

  return (
    <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-border bg-canvas/85 px-4 backdrop-blur sm:px-6">
      <button
        type="button"
        onClick={onOpenMenu}
        className="rounded p-1.5 text-ink-muted hover:bg-surface-raised hover:text-ink lg:hidden"
        aria-label="Abrir menú"
      >
        <Menu className="size-5" />
      </button>
      <p className="text-sm text-ink-muted">
        <span className="text-ink-subtle">Kryvanta /</span>{' '}
        <span className="text-ink">{current?.label ?? 'No encontrado'}</span>
      </p>
      <div className="ml-auto">
        <ApiStatus />
      </div>
    </header>
  )
}
