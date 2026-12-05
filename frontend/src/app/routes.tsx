import { createBrowserRouter } from 'react-router-dom';
import { DevelopmentHome } from '../pages/DevelopmentHome';
import { NotFound } from '../pages/NotFound';
import { SystemError } from '../pages/SystemError';
import { LoginPage, MfaPage, MfaSetupPage, OnboardingPage } from '../pages/Identity';
import { AppShell } from './layouts/AppShell';
import { DataLabShell, PlannedModulePage, WorkspacePage } from './layouts/DataLabShell';
import { ProfileSettingsPage, NotificationCentrePage } from '../pages/Settings';
import { ProtectedRoute, PendingMfaRoute } from './ProtectedRoute';
import {
  AuthorisationQueuePage,
  CataloguePage,
  CatalogueUploadPage,
  CollectionsPage,
  DatasetDetailPage,
  MyDatasetsPage,
} from '../modules/catalogue/CataloguePages';
import { PerformanceValidationPage } from '../modules/performance/PerformanceValidationPage';
import { ValidationRulesPage } from '../modules/performance/ValidationRulesPage';
import { ReconciliationWorkspacePage } from '../modules/performance/ReconciliationWorkspacePage';

export const router = createBrowserRouter([
  { path: '/login', element: <LoginPage />, errorElement: <SystemError /> },
  {
    path: '/login/mfa',
    element: (
      <PendingMfaRoute>
        <MfaPage />
      </PendingMfaRoute>
    ),
    errorElement: <SystemError />,
  },
  {
    path: '/settings/security/mfa-setup',
    element: (
      <PendingMfaRoute allowAuthenticated>
        <MfaSetupPage />
      </PendingMfaRoute>
    ),
    errorElement: <SystemError />,
  },
  { path: '/onboarding', element: <OnboardingPage />, errorElement: <SystemError /> },
  {
    element: <ProtectedRoute />,
    errorElement: <SystemError />,
    children: [
      {
        path: '/',
        element: <DataLabShell />,
        children: [
          { index: true, element: <WorkspacePage /> },
          { path: 'settings/profile', element: <ProfileSettingsPage /> },
          { path: 'settings/security', element: <ProfileSettingsPage security /> },
          { path: 'notifications', element: <NotificationCentrePage /> },
          { path: 'catalogue', element: <CataloguePage /> },
          { path: 'catalogue/upload', element: <CatalogueUploadPage /> },
          { path: 'catalogue/authorisations', element: <AuthorisationQueuePage /> },
          { path: 'catalogue/mine', element: <MyDatasetsPage /> },
          { path: 'catalogue/collections', element: <CollectionsPage /> },
          { path: 'catalogue/:datasetId', element: <DatasetDetailPage /> },
          { path: 'performance/validation', element: <PerformanceValidationPage /> },
          { path: 'data-preparation/validation', element: <ValidationRulesPage /> },
          { path: 'data-preparation/reconciliation', element: <ReconciliationWorkspacePage /> },
          { path: 'prep/rules/:ruleSetId', element: <ValidationRulesPage /> },
          { path: 'prep/reconciliation', element: <ReconciliationWorkspacePage /> },
          { path: '*', element: <PlannedModulePage /> },
        ],
      },
    ],
  },
  {
    path: '/dev/status',
    element: <AppShell />,
    errorElement: <SystemError />,
    children: [
      { index: true, element: <DevelopmentHome /> },
      { path: '*', element: <NotFound /> },
    ],
  },
]);
