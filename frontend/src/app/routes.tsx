import { createBrowserRouter, Navigate } from 'react-router-dom';
import { DevelopmentHome } from '../pages/DevelopmentHome';
import { NotFound } from '../pages/NotFound';
import { SystemError } from '../pages/SystemError';
import { AppShell } from './layouts/AppShell';
import { DataLabShell, PlannedModulePage, WorkspacePage } from './layouts/DataLabShell';
import { ProtectedRoute, PendingMfaRoute } from './ProtectedRoute';
import { WorkspaceDocumentsPage } from '../modules/workspace/WorkspaceDashboard';

type AdvancedDashboardKind =
  | 'quarterly'
  | 'six-monthly'
  | 'annual-progress'
  | 'ahead-of-schedule'
  | 'upcoming-readiness'
  | 'variance'
  | 'high-achievement';

const loadLoginPage = async () => {
  const { LoginPage } = await import('../pages/Identity');
  return { Component: LoginPage };
};
const loadMfaPage = async () => {
  const { MfaPage } = await import('../pages/Identity');
  return {
    Component: () => (
      <PendingMfaRoute>
        <MfaPage />
      </PendingMfaRoute>
    ),
  };
};
const loadMfaSetupPage = async () => {
  const { MfaSetupPage } = await import('../pages/Identity');
  return {
    Component: () => (
      <PendingMfaRoute allowAuthenticated>
        <MfaSetupPage />
      </PendingMfaRoute>
    ),
  };
};
const loadOnboardingPage = async () => {
  const { OnboardingPage } = await import('../pages/Identity');
  return { Component: OnboardingPage };
};
const loadProfileSettings =
  (security = false) =>
  async () => {
    const { ProfileSettingsPage } = await import('../pages/Settings');
    return { Component: () => <ProfileSettingsPage security={security} /> };
  };
const loadNotificationCentre = async () => {
  const { NotificationCentrePage } = await import('../pages/Settings');
  return { Component: NotificationCentrePage };
};
const loadCataloguePage = async () => {
  const { CataloguePage } = await import('../modules/catalogue/CataloguePages');
  return { Component: CataloguePage };
};
const loadCatalogueUploadPage = async () => {
  const { CatalogueUploadPage } = await import('../modules/catalogue/CataloguePages');
  return { Component: CatalogueUploadPage };
};
const loadCatalogueUploadDrafts = async () => {
  const { CatalogueUploadDraftsPage } = await import('../modules/catalogue/CataloguePages');
  return { Component: CatalogueUploadDraftsPage };
};
const loadAuthorisationQueue = async () => {
  const { AuthorisationQueuePage } = await import('../modules/catalogue/CataloguePages');
  return { Component: AuthorisationQueuePage };
};
const loadMyDatasets = async () => {
  const { MyDatasetsPage } = await import('../modules/catalogue/CataloguePages');
  return { Component: MyDatasetsPage };
};
const loadCollections = async () => {
  const { CollectionsPage } = await import('../modules/catalogue/CataloguePages');
  return { Component: CollectionsPage };
};
const loadDatasetDetail = async () => {
  const { DatasetDetailPage } = await import('../modules/catalogue/CataloguePages');
  return { Component: DatasetDetailPage };
};
const loadPerformanceValidation = async () => {
  const { PerformanceValidationPage } = await import(
    '../modules/performance/PerformanceValidationPage'
  );
  return { Component: PerformanceValidationPage };
};
const loadValidationRules = async () => {
  const { ValidationRulesPage } = await import('../modules/performance/ValidationRulesPage');
  return { Component: ValidationRulesPage };
};
const loadReconciliation = async () => {
  const { ReconciliationWorkspacePage } = await import(
    '../modules/performance/ReconciliationWorkspacePage'
  );
  return { Component: ReconciliationWorkspacePage };
};
const loadPerformanceOverview = async () => {
  const { PerformanceDemoDashboard: OrganisationalPerformanceOverview } = await import(
    '../modules/performance/PerformanceDemoDashboard'
  );
  return { Component: OrganisationalPerformanceOverview };
};
const loadMasterScorecard = async () => {
  const { MasterAppScorecard } = await import('../modules/performance/PerformanceIntelligence');
  return { Component: MasterAppScorecard };
};
const loadStatusRules = async () => {
  const { StatusRulesConfiguration } = await import(
    '../modules/performance/PerformanceIntelligence'
  );
  return { Component: StatusRulesConfiguration };
};
const loadProgrammeDashboard = async () => {
  const { ProgrammePerformanceDashboard } = await import(
    '../modules/performance/ProgrammeDashboards'
  );
  return { Component: ProgrammePerformanceDashboard };
};
const loadProgramme3Categories = async () => {
  const { ProgrammePerformanceDashboard } = await import(
    '../modules/performance/ProgrammeDashboards'
  );
  return { Component: () => <ProgrammePerformanceDashboard programmeNumber={3} /> };
};
const loadIndicatorDrilldown = async () => {
  const { FullIndicatorDrilldown } = await import('../modules/performance/AdvancedPerformance');
  return { Component: FullIndicatorDrilldown };
};
const loadAdvancedDashboard = (kind: AdvancedDashboardKind) => async () => {
  const { AdvancedPerformanceDashboard } = await import(
    '../modules/performance/AdvancedPerformance'
  );
  return { Component: () => <AdvancedPerformanceDashboard kind={kind} /> };
};
const loadPredictiveAnalytics = (view?: string) => async () => {
  const { PredictiveAnalyticsPage } = await import(
    '../modules/predictive-analytics/PredictiveAnalytics'
  );
  return { Component: () => <PredictiveAnalyticsPage view={view} /> };
};
const loadStrategicManagement = (view: string) => async () => {
  const { StrategicManagementPage } = await import(
    '../modules/strategic-management/StrategicManagement'
  );
  return { Component: () => <StrategicManagementPage view={view} /> };
};
const loadEnterpriseGovernance = async () => {
  const { EnterpriseGovernancePage } = await import(
    '../modules/enterprise-governance/EnterpriseGovernance'
  );
  return { Component: EnterpriseGovernancePage };
};

export const router = createBrowserRouter([
  { path: '/login', lazy: loadLoginPage, errorElement: <SystemError /> },
  {
    path: '/login/mfa',
    lazy: loadMfaPage,
    errorElement: <SystemError />,
  },
  {
    path: '/settings/security/mfa-setup',
    lazy: loadMfaSetupPage,
    errorElement: <SystemError />,
  },
  { path: '/onboarding', lazy: loadOnboardingPage, errorElement: <SystemError /> },
  {
    element: <ProtectedRoute />,
    errorElement: <SystemError />,
    children: [
      {
        path: '/',
        element: <DataLabShell />,
        children: [
          { index: true, element: <WorkspacePage /> },
          { path: 'governance', lazy: loadEnterpriseGovernance },
          { path: 'governance/data-quality', lazy: loadEnterpriseGovernance },
          { path: 'governance/data-lineage', lazy: loadEnterpriseGovernance },
          { path: 'governance/data-dictionary', lazy: loadEnterpriseGovernance },
          { path: 'governance/integrations', lazy: loadEnterpriseGovernance },
          { path: 'governance/scheduling', lazy: loadEnterpriseGovernance },
          { path: 'governance/audit', lazy: loadEnterpriseGovernance },
          { path: 'administration/system-monitoring', lazy: loadEnterpriseGovernance },
          { path: 'administration/backup-recovery', lazy: loadEnterpriseGovernance },
          { path: 'administration/operational-readiness', lazy: loadEnterpriseGovernance },
          { path: 'settings/profile', lazy: loadProfileSettings() },
          { path: 'settings/security', lazy: loadProfileSettings(true) },
          { path: 'notifications', lazy: loadNotificationCentre },
          { path: 'catalogue', lazy: loadCataloguePage },
          { path: 'catalogue/drafts', lazy: loadCatalogueUploadDrafts },
          { path: 'tasks', element: <WorkspaceDocumentsPage /> },
          { path: 'catalogue/upload', lazy: loadCatalogueUploadPage },
          { path: 'catalogue/authorisations', lazy: loadAuthorisationQueue },
          { path: 'catalogue/mine', lazy: loadMyDatasets },
          { path: 'catalogue/collections', lazy: loadCollections },
          { path: 'catalogue/:datasetId', lazy: loadDatasetDetail },
          { path: 'performance/validation', lazy: loadPerformanceValidation },
          { path: 'performance/validation-runs/:validationRunId', lazy: loadPerformanceValidation },
          { path: 'performance', element: <Navigate to="/performance/overview" replace /> },
          { path: 'performance/overview', lazy: loadPerformanceOverview },
          { path: 'performance/scorecard', lazy: loadMasterScorecard },
          { path: 'performance/configuration/status-rules', lazy: loadStatusRules },
          {
            path: 'performance/programmes/:programmeId',
            lazy: loadProgrammeDashboard,
          },
          {
            path: 'performance/programmes/3/categories',
            lazy: loadProgramme3Categories,
          },
          { path: 'performance/indicators/:indicatorId', lazy: loadIndicatorDrilldown },
          { path: 'performance/comparisons/quarterly', lazy: loadAdvancedDashboard('quarterly') },
          { path: 'performance/reports/six-monthly', lazy: loadAdvancedDashboard('six-monthly') },
          { path: 'performance/annual-progress', lazy: loadAdvancedDashboard('annual-progress') },
          {
            path: 'performance/ahead-of-schedule',
            lazy: loadAdvancedDashboard('ahead-of-schedule'),
          },
          {
            path: 'performance/upcoming-readiness',
            lazy: loadAdvancedDashboard('upcoming-readiness'),
          },
          { path: 'performance/variance', lazy: loadAdvancedDashboard('variance') },
          { path: 'performance/high-achievement', lazy: loadAdvancedDashboard('high-achievement') },
          { path: 'predictive-analytics', lazy: loadPredictiveAnalytics() },
          {
            path: 'predictive-analytics/indicators/:indicatorId',
            lazy: loadPredictiveAnalytics('indicator'),
          },
          {
            path: 'predictive-analytics/programmes/:programmeId',
            lazy: loadPredictiveAnalytics('programme'),
          },
          {
            path: 'predictive-analytics/annual-achievement',
            lazy: loadPredictiveAnalytics('annual'),
          },
          { path: 'predictive-analytics/risks', lazy: loadPredictiveAnalytics('risks') },
          {
            path: 'predictive-analytics/scenarios',
            lazy: loadPredictiveAnalytics('scenarios'),
          },
          {
            path: 'predictive-analytics/scenarios/:scenarioId',
            lazy: loadPredictiveAnalytics('scenarios'),
          },
          {
            path: 'predictive-analytics/insights',
            lazy: loadPredictiveAnalytics('insights'),
          },
          {
            path: 'predictive-analytics/reports',
            lazy: loadPredictiveAnalytics('reports'),
          },
          {
            path: 'management/performance',
            lazy: loadStrategicManagement('performance'),
          },
          {
            path: 'management/interventions',
            lazy: loadStrategicManagement('interventions'),
          },
          {
            path: 'management/interventions/:itemId',
            lazy: loadStrategicManagement('intervention-detail'),
          },
          {
            path: 'management/corrective-actions',
            lazy: loadStrategicManagement('corrective-actions'),
          },
          {
            path: 'management/improvement-plans',
            lazy: loadStrategicManagement('improvement-plans'),
          },
          {
            path: 'management/improvement-plans/:itemId',
            lazy: loadStrategicManagement('improvement-plan-detail'),
          },
          {
            path: 'management/accountability',
            lazy: loadStrategicManagement('accountability'),
          },
          { path: 'management/decisions', lazy: loadStrategicManagement('decisions') },
          {
            path: 'management/escalations',
            lazy: loadStrategicManagement('escalations'),
          },
          {
            path: 'management/intervention-effectiveness',
            lazy: loadStrategicManagement('intervention-effectiveness'),
          },
          { path: 'data-preparation/validation', lazy: loadValidationRules },
          { path: 'data-preparation/reconciliation', lazy: loadReconciliation },
          { path: 'prep/rules/:ruleSetId', lazy: loadValidationRules },
          { path: 'prep/reconciliation', lazy: loadReconciliation },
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
