import { Link, useRouteError } from 'react-router'
import { Button, Card, CardBody, ErrorState } from '../components/ui'

export function RouteError() {
  const err = useRouteError()
  const error = err instanceof Error ? err : new Error(String((err as { statusText?: string })?.statusText ?? err))
  return (
    <div className="mx-auto max-w-xl p-8">
      <Card>
        <CardBody>
          <ErrorState error={error} />
          <div className="flex justify-center pb-4">
            <Link to="/"><Button size="sm">Volver al panel</Button></Link>
          </div>
        </CardBody>
      </Card>
    </div>
  )
}
