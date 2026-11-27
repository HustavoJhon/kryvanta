import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

/** Markdown rendered with the app's typography. Raw HTML is not rendered. */
export function Markdown({ children }: { children: string }) {
  return (
    <div className="kv-prose">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{children}</ReactMarkdown>
    </div>
  )
}
