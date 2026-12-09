import { render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { LineChart } from './LineChart';

const chart = vi.hoisted(() => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }));
vi.mock('echarts/core', () => ({ init: () => chart, use: () => undefined }));

afterEach(() => {
  vi.unstubAllGlobals();
});

beforeEach(() => {
  vi.clearAllMocks();
});

describe('line chart', () => {
  it('shows an accessible description and an expandable table of plotted values', () => {
    vi.stubGlobal(
      'ResizeObserver',
      class {
        observe() {}
        disconnect() {}
      },
    );
    const { unmount } = render(
      <LineChart
        title="Quality trend"
        description="Saved findings by run date."
        unit="Findings"
        data={[
          { label: '2026-12-06', value: 2 },
          { label: '2026-12-07', value: 1 },
        ]}
      />,
    );
    const figure = screen.getByRole('figure', { name: 'Quality trend' });
    expect(figure).toHaveAccessibleDescription('Saved findings by run date.');
    const disclosure = within(figure).getByText('Show data table').closest('details');
    expect(disclosure).not.toBeNull();
    disclosure!.open = true;
    const table = within(figure).getByRole('table', { name: 'Values for Quality trend' });
    expect(within(table).getByRole('rowheader', { name: '2026-12-06' })).toBeInTheDocument();
    expect(within(table).getByRole('cell', { name: '2' })).toBeInTheDocument();
    expect(chart.setOption).toHaveBeenCalledOnce();
    unmount();
    expect(chart.dispose).toHaveBeenCalledOnce();
  });

  it('explains empty chart states without mounting the renderer', () => {
    render(
      <LineChart
        title="Quality trend"
        description="No saved runs yet."
        unit="Findings"
        data={[]}
      />,
    );

    expect(screen.getByRole('status')).toHaveTextContent('No values to display.');
    expect(chart.setOption).not.toHaveBeenCalled();
  });
});
