import { Database } from 'lucide-react'
import { Card, CardBody, EmptyState, PageHeader } from '../components/ui'

export function DataPage() {
  return (
    <>
      <PageHeader title="Datos" description="Fuentes de datos y su estado." />
      <Card>
        <CardBody>
          <EmptyState
            icon={Database}
            title="Sin fuentes de datos"
            description="Configura KRYVANTA_DATA_DIR en el backend para habilitar el acceso de solo lectura."
          />
        </CardBody>
      </Card>
    </>
  )
}
