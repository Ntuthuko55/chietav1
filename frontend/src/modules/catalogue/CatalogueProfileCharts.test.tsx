import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { CatalogueProfileCharts } from './CatalogueProfileCharts';

vi.mock('../../components/charts/BarChart', () => ({
  BarChart: ({
    title,
    data,
    unit,
  }: {
    title: string;
    data: { label: string; value: number }[];
    unit: string;
  }) => (
    <section aria-label={title}>
      <h2>{title}</h2>
      {data.length ? (
        <ul>
          {data.map((item) => (
            <li key={item.label}>
              {item.label}: {item.value} {unit}
            </li>
          ))}
        </ul>
      ) : (
        <p role="status">No values to display.</p>
      )}
    </section>
  ),
}));

describe('CatalogueProfileCharts', () => {
  it('shows API-derived aggregate profiles and limits each chart to the 12 highest values', () => {
    const columns = Array.from({ length: 14 }, (_, index) => ({
      original_name: `Field ${index + 1}`,
      worksheet_id: 'sheet-1',
      missing_percent: index + 1,
      distinct_count: 100 - index,
    }));

    render(
      <CatalogueProfileCharts
        columns={columns}
        worksheets={[{ id: 'sheet-1', sheet_name: 'Synthetic APP' }]}
        theme="light"
      />,
    );

    expect(screen.getByRole('region', { name: 'Missing values by column' })).toHaveTextContent(
      'Synthetic APP · Field 14: 14 Missing (%)',
    );
    expect(screen.getByRole('region', { name: 'Distinct values by column' })).toHaveTextContent(
      'Synthetic APP · Field 1: 100 Distinct values',
    );
    expect(screen.queryByText('Synthetic APP · Field 1: 1 Missing (%)')).not.toBeInTheDocument();
    expect(
      screen.queryByText('Synthetic APP · Field 14: 86 Distinct values'),
    ).not.toBeInTheDocument();
  });

  it('renders explicit empty chart states when no profile columns are available', () => {
    render(<CatalogueProfileCharts columns={[]} worksheets={[]} theme="light" />);

    expect(screen.getAllByText('No values to display.')).toHaveLength(2);
  });
});
