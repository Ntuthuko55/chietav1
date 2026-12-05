import { render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { BarChart } from './BarChart';

const chart = vi.hoisted(() => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }));
vi.mock('echarts/core', () => ({ init: () => chart, use: () => {} }));

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('categorical bar chart', () => {
  it('offers an accessible description and underlying values', () => {
    vi.stubGlobal(
      'ResizeObserver',
      class {
        observe() {}
        disconnect() {}
      },
    );
    const { unmount } = render(
      <BarChart
        title="Sample files"
        description="One sample category has six files."
        unit="Files"
        data={[{ label: 'Sample category', value: 6 }]}
      />,
    );
    const figure = screen.getByRole('figure', { name: 'Sample files' });
    expect(figure).toHaveAccessibleDescription('One sample category has six files.');
    const disclosure = within(figure).getByText('Show data table').closest('details');
    expect(disclosure).not.toBeNull();
    disclosure!.open = true;
    const table = within(figure).getByRole('table', { name: 'Values for Sample files' });
    expect(within(table).getByRole('rowheader', { name: 'Sample category' })).toBeInTheDocument();
    expect(within(table).getByRole('cell', { name: '6' })).toBeInTheDocument();
    expect(chart.setOption).toHaveBeenCalledOnce();
    unmount();
    expect(chart.dispose).toHaveBeenCalledOnce();
  });
});
