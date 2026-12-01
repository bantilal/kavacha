import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from './auth';
import { ProtectedRoute } from './ProtectedRoute';
import { Layout } from '../components/layout/Layout';
import LoginPage from '../features/auth/LoginPage';
import OverviewPage from '../features/dashboard/OverviewPage';
import EmployeesPage from '../features/employees/EmployeesPage';
import EmployeeDetailPage from '../features/employees/EmployeeDetailPage';
import RegisterEmployeePage from '../features/employees/RegisterEmployeePage';
import AuditLogsPage from '../features/audit/AuditLogsPage';
import EnrollmentPage from '../features/enrollment/EnrollmentPage';
import ReleasesPage from '../features/releases/ReleasesPage';
import DistributionPage from '../features/distribution/DistributionPage';
import SecurityPage from '../features/security/SecurityPage';
import MonitoringPage from '../features/monitoring/MonitoringPage';
import PrivacyPage from '../features/monitoring/PrivacyPage';
import MdmPage from '../features/mdm/MdmPage';
import IntegrationsPage from '../features/integrations/IntegrationsPage';
import AssistPage from '../features/remote-assist/AssistPage';
import DevicesPage from '../features/devices/DevicesPage';
import RolesPage from '../features/roles/RolesPage';
import PoliciesPage from '../features/pilot/PoliciesPage';
import PilotReadinessPage from '../features/pilot/PilotReadinessPage';

const qc = new QueryClient();
export function App() {
  return (
    <QueryClientProvider client={qc}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route element={<ProtectedRoute />}>
              <Route element={<Layout />}>
                <Route path="/" element={<Navigate to="/overview" replace />} />
                <Route path="/overview" element={<OverviewPage />} />
                <Route path="/employees" element={<EmployeesPage />} />
                <Route path="/employees/new" element={<RegisterEmployeePage />} />
                <Route path="/employees/:id" element={<EmployeeDetailPage />} />
                <Route path="/audit-logs" element={<AuditLogsPage />} />
                <Route path="/devices" element={<DevicesPage />} />
                <Route path="/enrollment" element={<EnrollmentPage />} />
                <Route path="/releases" element={<ReleasesPage />} />
                <Route path="/distribution" element={<DistributionPage />} />
                <Route path="/monitoring" element={<MonitoringPage />} />
                <Route path="/security" element={<SecurityPage />} />
                <Route path="/mdm" element={<MdmPage />} />
                <Route path="/privacy" element={<PrivacyPage />} />
                <Route path="/retention" element={<PrivacyPage />} />
                <Route path="/remote-assist" element={<AssistPage />} />
                <Route path="/roles" element={<RolesPage />} />
                <Route path="/policies" element={<PoliciesPage />} />
                <Route path="/pilot-readiness" element={<PilotReadinessPage />} />
                <Route path="/integrations" element={<IntegrationsPage />} />
              </Route>
            </Route>
            <Route path="*" element={<Navigate to="/overview" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}
