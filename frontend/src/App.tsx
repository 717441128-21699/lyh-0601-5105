import React from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { useAuthStore } from '@/stores/auth';
import MainLayout from '@/layouts/MainLayout';
import LoginPage from '@/pages/Login';
import DashboardPage from '@/pages/Dashboard';
import DevicesPage from '@/pages/Devices';
import DeviceDetailPage from '@/pages/DeviceDetail';
import ChangesPage from '@/pages/Changes';
import ChangeDetailPage from '@/pages/ChangeDetail';
import TicketsPage from '@/pages/Tickets';
import TicketDetailPage from '@/pages/TicketDetail';
import ReportsPage from '@/pages/Reports';
import AuditLogsPage from '@/pages/AuditLogs';
import HealthScoresPage from '@/pages/HealthScores';
import ConfigHistoryPage from '@/pages/ConfigHistory';

const PrivateRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
};

const App: React.FC = () => {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/"
        element={
          <PrivateRoute>
            <MainLayout />
          </PrivateRoute>
        }
      >
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<DashboardPage />} />
        <Route path="devices" element={<DevicesPage />} />
        <Route path="devices/:id" element={<DeviceDetailPage />} />
        <Route path="changes" element={<ChangesPage />} />
        <Route path="changes/:id" element={<ChangeDetailPage />} />
        <Route path="tickets" element={<TicketsPage />} />
        <Route path="tickets/:id" element={<TicketDetailPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="health-scores" element={<HealthScoresPage />} />
        <Route path="audit-logs" element={<AuditLogsPage />} />
        <Route path="config-history" element={<ConfigHistoryPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
};

export default App;
