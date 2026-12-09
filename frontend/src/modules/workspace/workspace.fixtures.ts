// Synthetic examples for tests and Storybook only. Never imported by the application.
import type { DocumentPage, WorkspacePerformance, WorkspaceSummary } from './types';

export const syntheticDocuments: DocumentPage = {
  items: ['pending', 'approved', 'rejected', 'scan_unavailable'].map((status, index) => ({
    id: `synthetic-document-${index}`,
    kind: index === 3 ? 'upload' : 'document',
    name: [
      'Synthetic Q1 performance workbook',
      'Synthetic bursary register',
      'Synthetic narrative report',
      'synthetic-upload.csv',
    ][index],
    filename: `synthetic-document-${index}.csv`,
    version: index === 3 ? null : 1,
    status,
    owner: 'Synthetic Data Owner',
    uploaded_at: '2026-12-07T10:00:00Z',
    updated_at: '2026-12-07T10:00:00Z',
    data_origin: 'SYNTHETIC',
    route:
      index === 0
        ? '/catalogue/authorisations?status=all#request-synthetic-0'
        : `/catalogue/synthetic-${index}`,
    action_label: index === 0 ? 'Review' : index === 3 ? 'Continue upload' : 'View document',
  })),
  counts: { all: 4, pending: 1, approved: 1, rejected: 1, in_progress: 1, other: 0 },
  total: 4,
  limit: 5,
  offset: 0,
};
export const syntheticPerformance: WorkspacePerformance = {
  total_indicators: 12,
  valid_reported: 10,
  meeting_target: 7,
  ahead_of_schedule: 2,
  data_quality_concerns: 2,
  data_origin: 'SYNTHETIC',
  rule_set: { provisional: true },
  programmes: [
    {
      programme: 'Programme 1 - Administration',
      total_indicators: 3,
      valid_reported: 3,
      meeting_target: 3,
      performance_classification: 'achieved',
    },
    {
      programme: 'Programme 2 - Research and Skills Planning',
      total_indicators: 3,
      valid_reported: 3,
      meeting_target: 2,
      performance_classification: 'below-target',
    },
    {
      programme: 'Programme 3 - Occupationally Directed Programmes',
      total_indicators: 4,
      valid_reported: 4,
      meeting_target: 2,
      performance_classification: 'below-target',
    },
    {
      programme: 'Programme 4 - ETQA',
      total_indicators: 2,
      valid_reported: 0,
      meeting_target: 0,
      performance_classification: 'future-target',
    },
  ],
};
export const syntheticWorkspace: WorkspaceSummary = {
  display_name: 'Synthetic Reviewer',
  active_role: 'Data Owner',
  roles: ['Data Owner'],
  permissions: ['workspace:read', 'datasets:upload', 'datasets:authorize', 'performance:read'],
  quick_actions: [
    {
      id: 'catalogue',
      label: 'Data Catalogue',
      screen_id: 'B-01',
      route: '/catalogue',
      status: 'implemented',
    },
  ],
  favourites: [],
  recent_items: [
    {
      id: 'overview',
      label: 'Organisational overview',
      screen_id: 'E-01',
      route: '/performance/overview',
      status: 'implemented',
      viewed_at: '2026-12-07T12:00:00Z',
    },
    {
      id: 'scorecard',
      label: 'APP indicator scorecard',
      screen_id: 'E-07',
      route: '/performance/scorecard',
      status: 'implemented',
      viewed_at: '2026-12-07T11:00:00Z',
    },
    {
      id: 'catalogue',
      label: 'Data Catalogue',
      screen_id: 'B-01',
      route: '/catalogue',
      status: 'implemented',
      viewed_at: '2026-12-06T09:00:00Z',
    },
    {
      id: 'validation',
      label: 'Performance validation',
      screen_id: 'E-16',
      route: '/performance/validation',
      status: 'implemented',
      viewed_at: '2026-12-05T09:00:00Z',
    },
  ],
};
