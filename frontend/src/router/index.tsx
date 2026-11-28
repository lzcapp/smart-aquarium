import { createBrowserRouter, Navigate } from 'react-router-dom';
import AppShell from '@/components/layout/AppShell';
import RequireAuth from '@/components/common/RequireAuth';
import DashboardPage from '@/pages/DashboardPage';
import AquariumPage from '@/pages/AquariumPage';
import CreaturesPage from '@/pages/CreaturesPage';
import MaintenancePage from '@/pages/MaintenancePage';
import DevicesPage from '@/pages/DevicesPage';
import DataSourcePage from '@/pages/DataSourcePage';
import ReportsPage from '@/pages/ReportsPage';
import LoginPage from '@/pages/LoginPage';
import RegisterPage from '@/pages/RegisterPage';

/** 应用路由表：登录/注册公开，其余页面统一嵌套在 RequireAuth + AppShell 中。 */
export const router = createBrowserRouter([
  { path: '/login', element: <LoginPage /> },
  { path: '/register', element: <RegisterPage /> },
  {
    element: (
      <RequireAuth>
        <AppShell />
      </RequireAuth>
    ),
    children: [
      { index: true, element: <DashboardPage /> },
      { path: 'aquarium', element: <AquariumPage /> },
      { path: 'creatures', element: <CreaturesPage /> },
      { path: 'maintenance', element: <MaintenancePage /> },
      { path: 'devices', element: <DevicesPage /> },
      { path: 'datasource', element: <DataSourcePage /> },
      { path: 'reports', element: <ReportsPage /> },
      { path: '*', element: <Navigate to="/" replace /> },
    ],
  },
]);

export default router;
