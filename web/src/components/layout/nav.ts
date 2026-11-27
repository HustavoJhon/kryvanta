import { Database, FlaskConical, LayoutDashboard, Server, type LucideIcon } from 'lucide-react'

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
}

export const NAV_ITEMS: NavItem[] = [
  { to: '/', label: 'Panel', icon: LayoutDashboard },
  { to: '/datos', label: 'Datos', icon: Database },
  { to: '/experimentos', label: 'Experimentos', icon: FlaskConical },
  { to: '/sistema', label: 'Sistema', icon: Server },
]
