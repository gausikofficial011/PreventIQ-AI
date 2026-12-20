import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ErrorBoundary } from './components/common/ErrorBoundary';
import { ToastContainer } from './components/common/ToastContainer';
import { LoadingSpinner } from './components/common/UI';
import { PublicLayout } from './layouts/PublicLayout';
import { AppLayout } from './layouts/AppLayout';
import { useAuthStore } from './stores/authStore';

// Public routes
import { LandingPage } from './pages/public/LandingPage';
import {
  ContactPage,
  EnginesPage,
  FeaturesPage,
  HowItWorksPage,
  IndustriesPage,
  PlatformPage,
  SecurityPage,
} from './pages/public/MarketingPages';
import { LoginPage, RegisterPage } from './pages/public/AuthPages';

// Lazy-loaded authenticated application modules (code splitting for performance)
const CommandCenterPage = lazy(() => import('./pages/app/CommandCenterPage').then((m) => ({ default: m.CommandCenterPage })));
const EquipmentRegistryPage = lazy(() => import('./pages/app/EquipmentRegistryPage').then((m) => ({ default: m.EquipmentRegistryPage })));
const EquipmentIntelligencePage = lazy(() => import('./pages/app/EquipmentIntelligencePage').then((m) => ({ default: m.EquipmentIntelligencePage })));
const DataIntelligencePage = lazy(() => import('./pages/app/DataIntelligencePage').then((m) => ({ default: m.DataIntelligencePage })));
const IoTMonitoringPage = lazy(() => import('./pages/app/IoTMonitoringPage').then((m) => ({ default: m.IoTMonitoringPage })));
const FaultIntelligencePage = lazy(() => import('./pages/app/FaultIntelligencePage').then((m) => ({ default: m.FaultIntelligencePage })));
const CausalPropagationPage = lazy(() => import('./pages/app/CausalPropagationPage').then((m) => ({ default: m.CausalPropagationPage })));
const ForecastingLabPage = lazy(() => import('./pages/app/ForecastingLabPage').then((m) => ({ default: m.ForecastingLabPage })));
const ImpactSimulatorPage = lazy(() => import('./pages/app/ImpactSimulatorPage').then((m) => ({ default: m.ImpactSimulatorPage })));
const WhatIfLabPage = lazy(() => import('./pages/app/WhatIfLabPage').then((m) => ({ default: m.WhatIfLabPage })));
const ActionPlannerPage = lazy(() => import('./pages/app/ActionPlannerPage').then((m) => ({ default: m.ActionPlannerPage })));
const MaintenanceOpsPage = lazy(() => import('./pages/app/MaintenanceOpsPage').then((m) => ({ default: m.MaintenanceOpsPage })));
const AssistantPage = lazy(() => import('./pages/app/AssistantPage').then((m) => ({ default: m.AssistantPage })));
const ReportsAuditPage = lazy(() => import('./pages/app/ReportsAuditPage').then((m) => ({ default: m.ReportsAuditPage })));
const TrustCenterPage = lazy(() => import('./pages/app/TrustCenterPage').then((m) => ({ default: m.TrustCenterPage })));
const LearningCenterPage = lazy(() => import('./pages/app/LearningCenterPage').then((m) => ({ default: m.LearningCenterPage })));
const NotificationsPage = lazy(() => import('./pages/app/NotificationsPage').then((m) => ({ default: m.NotificationsPage })));
const SettingsPage = lazy(() => import('./pages/app/SettingsPage').then((m) => ({ default: m.SettingsPage })));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function RequireAuth({ children }: { children: React.ReactNode }) {
  const token = useAuthStore((s) => s.token);
  if (!token) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export function App() {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <Suspense fallback={<LoadingSpinner label="Loading PREVENTIQ AI module..." />}>
            <Routes>
              {/* Public Website (10 routes) */}
              <Route element={<PublicLayout />}>
                <Route path="/" element={<LandingPage />} />
                <Route path="/platform" element={<PlatformPage />} />
                <Route path="/features" element={<FeaturesPage />} />
                <Route path="/engines" element={<EnginesPage />} />
                <Route path="/how-it-works" element={<HowItWorksPage />} />
                <Route path="/industries" element={<IndustriesPage />} />
                <Route path="/security" element={<SecurityPage />} />
                <Route path="/contact" element={<ContactPage />} />
                <Route path="/login" element={<LoginPage />} />
                <Route path="/register" element={<RegisterPage />} />
              </Route>

              {/* Authenticated Platform (17 routes) */}
              <Route
                path="/app"
                element={
                  <RequireAuth>
                    <AppLayout />
                  </RequireAuth>
                }
              >
                <Route index element={<CommandCenterPage />} />
                <Route path="equipment" element={<EquipmentRegistryPage />} />
                <Route path="equipment/:assetId" element={<EquipmentIntelligencePage />} />
                <Route path="data" element={<DataIntelligencePage />} />
                <Route path="iot" element={<IoTMonitoringPage />} />
                <Route path="faults" element={<FaultIntelligencePage />} />
                <Route path="causal" element={<CausalPropagationPage />} />
                <Route path="propagation" element={<CausalPropagationPage />} />
                <Route path="forecasting" element={<ForecastingLabPage />} />
                <Route path="simulator" element={<ImpactSimulatorPage />} />
                <Route path="what-if" element={<WhatIfLabPage />} />
                <Route path="planner" element={<ActionPlannerPage />} />
                <Route path="operations" element={<MaintenanceOpsPage />} />
                <Route path="assistant" element={<AssistantPage />} />
                <Route path="reports" element={<ReportsAuditPage />} />
                <Route path="trust" element={<TrustCenterPage />} />
                <Route path="learning" element={<LearningCenterPage />} />
                <Route path="notifications" element={<NotificationsPage />} />
                <Route path="settings" element={<SettingsPage />} />
              </Route>

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
          <ToastContainer />
        </BrowserRouter>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}

export default App;
