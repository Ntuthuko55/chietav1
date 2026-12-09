import type { components } from '../../api/generated/schema';

export type DocumentPage = components['schemas']['WorkspaceDocuments'];
export type DocumentItem = components['schemas']['WorkspaceDocument'];
export type DocumentFilter = 'all' | 'pending' | 'approved' | 'rejected' | 'in_progress' | 'other';
export interface WorkspaceLink {
  id: string;
  label: string;
  screen_id: string;
  route: string;
  status: string;
  viewed_at?: string;
}
export interface WorkspaceSummary {
  display_name: string;
  roles: string[];
  active_role: string | null;
  permissions: string[];
  quick_actions: WorkspaceLink[];
  favourites: WorkspaceLink[];
  recent_items: WorkspaceLink[];
}
export interface WorkspacePerformance {
  total_indicators: number;
  valid_reported: number;
  meeting_target: number;
  ahead_of_schedule: number;
  data_quality_concerns: number;
  data_origin: string;
  rule_set?: { provisional: boolean } | null;
  programmes: Array<{
    programme: string;
    total_indicators: number;
    valid_reported: number;
    meeting_target: number;
    performance_classification: string;
  }>;
}
