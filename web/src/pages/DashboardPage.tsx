import { BarChart3, Database, FlaskConical } from 'lucide-react'
import { Card, CardBody, CardHeader, EmptyState, PageHeader } from '../components/ui'

export function DashboardPage() {
  return (
    <>
      <PageHeader title="Panel" description="Vista general del proyecto." />
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Resumen" />
          <CardBody>
            <EmptyState
              icon={BarChart3}
              title="Sin contenido todavía"
              description="Las vistas de análisis se añadirán cuando estén disponibles."
            />
          </CardBody>
        </Card>
        <div className="grid gap-4">
          <Card>
            <CardHeader title="Fuentes de datos" />
            <CardBody>
              <EmptyState icon={Database} title="Sin fuentes registradas" />
            </CardBody>
          </Card>
          <Card>
            <CardHeader title="Experimentos" />
            <CardBody>
              <EmptyState icon={FlaskConical} title="Sin experimentos" />
            </CardBody>
          </Card>
        </div>
      </div>
    </>
  )
}
