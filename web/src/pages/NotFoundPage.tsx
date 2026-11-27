import { Compass } from 'lucide-react'
import { Link } from 'react-router'
import { Button, Card, CardBody, EmptyState } from '../components/ui'

export function NotFoundPage() {
  return (
    <Card>
      <CardBody>
        <EmptyState
          icon={Compass}
          title="Página no encontrada"
          description="La ruta solicitada no existe."
          action={
            <Link to="/">
              <Button size="sm">Volver al panel</Button>
            </Link>
          }
        />
      </CardBody>
    </Card>
  )
}
