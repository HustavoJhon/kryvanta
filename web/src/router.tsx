import { createBrowserRouter, type RouteObject } from 'react-router'
import { AppShell } from './components/layout/AppShell'
import { DashboardPage } from './pages/DashboardPage'
import { DataPage } from './pages/DataPage'
import { ExperimentsPage } from './pages/ExperimentsPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { SystemPage } from './pages/SystemPage'

export const routes: RouteObject[] = [
  {
    element: <AppShell />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: 'datos', element: <DataPage /> },
      { path: 'experimentos', element: <ExperimentsPage /> },
      { path: 'sistema', element: <SystemPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]

export const createRouter = () => createBrowserRouter(routes)
