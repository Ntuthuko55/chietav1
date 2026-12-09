import type { Meta, StoryObj } from '@storybook/react';
import { EnterpriseGovernanceCharts } from './EnterpriseGovernanceCharts';

const meta = {
  title: 'Governance/Persisted monitoring charts',
  component: EnterpriseGovernanceCharts,
  args: {
    path: '/governance/data-quality',
    theme: 'light',
    value: {
      monitoring: {
        runs: [
          { started_at: '2026-12-05T10:00:00Z', issues_found: 2 },
          { started_at: '2026-12-06T10:00:00Z', issues_found: 1 },
        ],
      },
      issues: { items: [{ code: 'MISSING_VALUES' }, { code: 'DUPLICATE_VALUES' }] },
    },
  },
} satisfies Meta<typeof EnterpriseGovernanceCharts>;

export default meta;
type Story = StoryObj<typeof meta>;

export const QualityMonitoring: Story = {};

export const AuditActivity: Story = {
  args: {
    path: '/governance/audit',
    value: {
      events: {
        items: [
          { created_at: '2026-12-06T10:00:00Z', event_code: 'dataset.read' },
          { created_at: '2026-12-06T11:00:00Z', event_code: 'dataset.read' },
          { created_at: '2026-12-07T09:00:00Z', event_code: 'auth.denied' },
        ],
      },
    },
  },
};
