import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { EnterpriseGovernanceCharts } from './EnterpriseGovernanceCharts';

vi.mock('../../components/charts/BarChart', () => ({
  BarChart: ({ title, data }: { title: string; data: { label: string; value: number }[] }) => (
    <section aria-label={title}>
      <h2>{title}</h2>
      <ul>
        {data.map((item) => (
          <li key={item.label}>
            {item.label}: {item.value}
          </li>
        ))}
      </ul>
    </section>
  ),
}));
vi.mock('../../components/charts/LineChart', () => ({
  LineChart: ({ title, data }: { title: string; data: { label: string; value: number }[] }) => (
    <section aria-label={title}>
      <h2>{title}</h2>
      <ul>
        {data.map((item) => (
          <li key={item.label}>
            {item.label}: {item.value}
          </li>
        ))}
      </ul>
    </section>
  ),
}));

describe('EnterpriseGovernanceCharts', () => {
  it('charts persisted quality-run findings and the returned issue mix', () => {
    render(
      <EnterpriseGovernanceCharts
        path="/governance/data-quality"
        theme="light"
        value={{
          monitoring: {
            runs: [
              { started_at: '2026-12-05T10:00:00Z', issues_found: 2 },
              { started_at: '2026-12-06T10:00:00Z', issues_found: 1 },
            ],
          },
          issues: {
            items: [
              { code: 'MISSING_VALUES' },
              { code: 'MISSING_VALUES' },
              { code: 'DUPLICATE_VALUES' },
            ],
          },
        }}
      />,
    );

    expect(screen.getByRole('region', { name: 'Quality findings by run' })).toHaveTextContent(
      '2026-12-05: 2',
    );
    expect(screen.getByRole('region', { name: 'Recent quality issue mix' })).toHaveTextContent(
      'MISSING_VALUES: 2',
    );
  });

  it('charts audit events by day and action from the returned authorized events', () => {
    render(
      <EnterpriseGovernanceCharts
        path="/governance/audit"
        theme="light"
        value={{
          events: {
            items: [
              { created_at: '2026-12-06T10:00:00Z', event_code: 'dataset.read' },
              { created_at: '2026-12-06T11:00:00Z', event_code: 'dataset.read' },
              { created_at: '2026-12-07T09:00:00Z', event_code: 'auth.denied' },
            ],
          },
        }}
      />,
    );

    expect(screen.getByRole('region', { name: 'Recent audit events by day' })).toHaveTextContent(
      '2026-12-06: 2',
    );
    expect(screen.getByRole('region', { name: 'Recent audit events by action' })).toHaveTextContent(
      'dataset.read: 2',
    );
  });

  it('does not render fake charts on screens without corresponding data', () => {
    const { container } = render(
      <EnterpriseGovernanceCharts
        path="/administration/system-monitoring"
        value={{}}
        theme="light"
      />,
    );

    expect(container).toBeEmptyDOMElement();
  });
});
