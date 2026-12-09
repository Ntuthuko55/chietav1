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
  CatalogueUploadDraftsPage,
  CatalogueUploadPage,
  CollectionsPage,
  DatasetDetailPage,
  MyDatasetsPage,
} from '../modules/catalogue/CataloguePages';
import { PerformanceValidationPage } from '../modules/performance/PerformanceValidationPage';
import { ValidationRulesPage } from '../modules/performance/ValidationRulesPage';
import { ReconciliationWorkspacePage } from '../modules/performance/ReconciliationWorkspacePage';
import {
  MasterAppScorecard,
  OrganisationalPerformanceOverview,
  StatusRulesConfiguration,
} from '../modules/performance/PerformanceIntelligence';
import { ProgrammePerformanceDashboard } from '../modules/performance/ProgrammeDashboards';
import {
  AdvancedPerformanceDashboard,
  FullIndicatorDrilldown,
} from '../modules/performance/AdvancedPerformance';
import { PredictiveAnalyticsPage } from '../modules/predictive-analytics/PredictiveAnalytics';
import { StrategicManagementPage } from '../modules/strategic-management/StrategicManagement';
import { EnterpriseGovernancePage } from '../modules/enterprise-governance/EnterpriseGovernance';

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
          { path: 'governance', element: <EnterpriseGovernancePage /> },
          { path: 'governance/data-quality', element: <EnterpriseGovernancePage /> },
          { path: 'governance/data-lineage', element: <EnterpriseGovernancePage /> },
          { path: 'governance/data-dictionary', element: <EnterpriseGovernancePage /> },
          { path: 'governance/integrations', element: <EnterpriseGovernancePage /> },
          { path: 'governance/scheduling', element: <EnterpriseGovernancePage /> },
          { path: 'governance/audit', element: <EnterpriseGovernancePage /> },
          { path: 'administration/system-monitoring', element: <EnterpriseGovernancePage /> },
          { path: 'administration/backup-recovery', element: <EnterpriseGovernancePage /> },
          { path: 'administration/operational-readiness', element: <EnterpriseGovernancePage /> },
          { path: 'settings/profile', element: <ProfileSettingsPage /> },
          { path: 'settings/security', element: <ProfileSettingsPage security /> },
          { path: 'notifications', element: <NotificationCentrePage /> },
          { path: 'catalogue', element: <CataloguePage /> },
          { path: 'catalogue/drafts', element: <CatalogueUploadDraftsPage /> },
          { path: 'catalogue/upload', element: <CatalogueUploadPage /> },
          { path: 'catalogue/authorisations', element: <AuthorisationQueuePage /> },
          { path: 'catalogue/mine', element: <MyDatasetsPage /> },
          { path: 'catalogue/collections', element: <CollectionsPage /> },
          { path: 'catalogue/:datasetId', element: <DatasetDetailPage /> },
          { path: 'performance/validation', element: <PerformanceValidationPage /> },
          { path: 'performance/overview', element: <OrganisationalPerformanceOverview /> },
          { path: 'performance/scorecard', element: <MasterAppScorecard /> },
          { path: 'performance/configuration/status-rules', element: <StatusRulesConfiguration /> },
          {
            path: 'performance/programmes/:programmeId',
            element: <ProgrammePerformanceDashboard />,
          },
          {
            path: 'performance/programmes/3/categories',
            element: <ProgrammePerformanceDashboard programmeNumber={3} />,
          },
          { path: 'performance/indicators/:indicatorId', element: <FullIndicatorDrilldown /> },
          {
            path: 'performance/comparisons/quarterly',
            element: <AdvancedPerformanceDashboard kind="quarterly" />,
          },
          {
            path: 'performance/reports/six-monthly',
            element: <AdvancedPerformanceDashboard kind="six-monthly" />,
          },
          {
            path: 'performance/annual-progress',
            element: <AdvancedPerformanceDashboard kind="annual-progress" />,
          },
          {
            path: 'performance/ahead-of-schedule',
            element: <AdvancedPerformanceDashboard kind="ahead-of-schedule" />,
          },
          {
            path: 'performance/upcoming-readiness',
            element: <AdvancedPerformanceDashboard kind="upcoming-readiness" />,
          },
          {
            path: 'performance/variance',
            element: <AdvancedPerformanceDashboard kind="variance" />,
          },
          {
            path: 'performance/high-achievement',
            element: <AdvancedPerformanceDashboard kind="high-achievement" />,
          },
          { path: 'predictive-analytics', element: <PredictiveAnalyticsPage /> },
          {
            path: 'predictive-analytics/indicators/:indicatorId',
            element: <PredictiveAnalyticsPage view="indicator" />,
          },
          {
            path: 'predictive-analytics/programmes/:programmeId',
            element: <PredictiveAnalyticsPage view="programme" />,
          },
          {
            path: 'predictive-analytics/annual-achievement',
            element: <PredictiveAnalyticsPage view="annual" />,
          },
          { path: 'predictive-analytics/risks', element: <PredictiveAnalyticsPage view="risks" /> },
          {
            path: 'predictive-analytics/scenarios',
            element: <PredictiveAnalyticsPage view="scenarios" />,
          },
          {
            path: 'predictive-analytics/scenarios/:scenarioId',
            element: <PredictiveAnalyticsPage view="scenarios" />,
          },
          {
            path: 'predictive-analytics/insights',
            element: <PredictiveAnalyticsPage view="insights" />,
          },
          {
            path: 'predictive-analytics/reports',
            element: <PredictiveAnalyticsPage view="reports" />,
          },
          {
            path: 'management/performance',
            element: <StrategicManagementPage view="performance" />,
          },
          {
            path: 'management/interventions',
            element: <StrategicManagementPage view="interventions" />,
          },
          {
            path: 'management/interventions/:itemId',
            element: <StrategicManagementPage view="intervention-detail" />,
          },
          {
            path: 'management/corrective-actions',
            element: <StrategicManagementPage view="corrective-actions" />,
          },
          {
            path: 'management/improvement-plans',
            element: <StrategicManagementPage view="improvement-plans" />,
          },
          {
            path: 'management/improvement-plans/:itemId',
            element: <StrategicManagementPage view="improvement-plan-detail" />,
          },
          {
            path: 'management/accountability',
            element: <StrategicManagementPage view="accountability" />,
          },
          { path: 'management/decisions', element: <StrategicManagementPage view="decisions" /> },
          {
            path: 'management/escalations',
            element: <StrategicManagementPage view="escalations" />,
          },
          {
            path: 'management/intervention-effectiveness',
            element: <StrategicManagementPage view="intervention-effectiveness" />,
          },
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
