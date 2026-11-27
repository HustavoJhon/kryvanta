import {
  BookOpen,
  Bot,
  Database,
  FlaskConical,
  GitCompareArrows,
  LayoutDashboard,
  ListOrdered,
  Search,
  Server,
  Shapes,
  type LucideIcon,
} from 'lucide-react'

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  section: 'research' | 'system'
}

export const NAV_ITEMS: NavItem[] = [
  { to: '/', label: 'Panel', icon: LayoutDashboard, section: 'research' },
  { to: '/quipus', label: 'Explorador', icon: Search, section: 'research' },
  { to: '/comparar', label: 'Comparador', icon: GitCompareArrows, section: 'research' },
  { to: '/patrones', label: 'Patrones', icon: Shapes, section: 'research' },
  { to: '/ranking', label: 'Ranking', icon: ListOrdered, section: 'research' },
  { to: '/experimentos', label: 'Experimentos', icon: FlaskConical, section: 'research' },
  { to: '/asistente', label: 'Asistente', icon: Bot, section: 'research' },
  { to: '/datos', label: 'Datos', icon: Database, section: 'system' },
  { to: '/metodologia', label: 'Metodología', icon: BookOpen, section: 'system' },
  { to: '/sistema', label: 'Sistema', icon: Server, section: 'system' },
]
