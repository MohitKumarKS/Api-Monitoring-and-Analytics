import { createBrowserRouter } from 'react-router-dom';
import { DashboardLayout } from './components/DashboardLayout';
import { ProtectedRoute } from './components/ProtectedRoute';
import { LoginPage } from './pages/LoginPage';
import { Dashboard } from './pages/Dashboard';
import { APIsPage } from './pages/APIsPage';
import { ApiKeysPage } from './pages/ApiKeysPage';
import { LogsPage } from './pages/LogsPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { AlertsPage } from './pages/AlertsPage';
import { SettingsPage } from './pages/SettingsPage';
import { NotFound } from './pages/NotFound';

export const router = createBrowserRouter([
  {
    path: '/',
    Component: LoginPage,
  },
  {
    path: '/',
    Component: DashboardLayout,
    children: [
      {
        element: <ProtectedRoute />,
        children: [
          {
            path: 'dashboard',
            Component: Dashboard,
          },
          {
            path: 'apis',
            Component: APIsPage,
          },
          {
            path: 'api-keys',
            Component: ApiKeysPage,
          },
          {
            path: 'logs',
            Component: LogsPage,
          },
          {
            path: 'analytics',
            Component: AnalyticsPage,
          },
          {
            path: 'alerts',
            Component: AlertsPage,
          },
          {
            path: 'settings',
            Component: SettingsPage,
          },
        ],
      },
    ],
  },
  {
    path: '*',
    Component: NotFound,
  },
]);