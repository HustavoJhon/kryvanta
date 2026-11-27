import { FlaskConical } from 'lucide-react'
import { Card, CardBody, EmptyState, PageHeader } from '../components/ui'

export function ExperimentsPage() {
  return (
    <>
      <PageHeader title="Experimentos" description="Registro de experimentos reproducibles." />
      <Card>
        <CardBody>
          <EmptyState icon={FlaskConical} title="Sin experimentos registrados" />
        </CardBody>
      </Card>
    </>
  )
}
