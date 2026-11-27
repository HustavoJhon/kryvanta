import { createBrowserRouter, type RouteObject } from 'react-router'
import { AppShell } from './components/layout/AppShell'
import { RouteError } from './pages/RouteError'
import { AssistantPage } from './pages/AssistantPage'
import { ComparePage } from './pages/ComparePage'
import { DashboardPage } from './pages/DashboardPage'
import { DataPage } from './pages/DataPage'
import { ExperimentPage } from './pages/ExperimentPage'
import { ExperimentsPage } from './pages/ExperimentsPage'
import { ExplorerPage } from './pages/ExplorerPage'
import { KhipuPage } from './pages/KhipuPage'
import { MethodologyPage } from './pages/MethodologyPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { PatternsPage } from './pages/PatternsPage'
import { RankingPage } from './pages/RankingPage'
import { SystemPage } from './pages/SystemPage'

export const routes: RouteObject[] = [
  {
    element: <AppShell />,
    errorElement: <RouteError />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: 'quipus', element: <ExplorerPage /> },
      { path: 'quipus/:kh', element: <KhipuPage /> },
      { path: 'comparar', element: <ComparePage /> },
      { path: 'patrones', element: <PatternsPage /> },
      { path: 'ranking', element: <RankingPage /> },
      { path: 'experimentos', element: <ExperimentsPage /> },
      { path: 'experimentos/:id', element: <ExperimentPage /> },
      { path: 'asistente', element: <AssistantPage /> },
      { path: 'datos', element: <DataPage /> },
      { path: 'metodologia', element: <MethodologyPage /> },
      { path: 'metodologia/:doc', element: <MethodologyPage /> },
      { path: 'sistema', element: <SystemPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]

export const createRouter = () => createBrowserRouter(routes)
