import { Link } from 'react-router'

export function RecordLink({ kh, alias }: { kh: string; alias?: string | null }) {
  return (
    <Link to={`/quipus/${kh}`} className="font-mono text-info hover:underline">
      {kh}
      {alias && <span className="ml-1.5 font-sans text-ink-subtle">{alias}</span>}
    </Link>
  )
}
