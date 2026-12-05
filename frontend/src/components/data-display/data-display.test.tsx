import type { ColumnDef } from '@tanstack/react-table';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import {
  AnalyticalFlag,
  Badge,
  Card,
  DataTable,
  KpiTile,
  RobotStatus,
  SensitivityBadge,
} from './index';

describe('data display', () => {
  it('shows official robot labels, shapes and supplementary flags', () => {
    const { container } = render(
      <Card>
        <RobotStatus status="achieved" />
        <RobotStatus status="below-target" />
        <RobotStatus status="nil-achievement" />
        <RobotStatus status="future-target" />
        <AnalyticalFlag flag="ahead" />
        <SensitivityBadge level="highly-restricted" />
        <Badge>Sample</Badge>
      </Card>,
    );
    for (const label of [
      'Achieved',
      'Below target',
      'Nil achievement',
      'Future target',
      'Ahead',
      'Highly restricted',
      'Sample',
    ]) {
      expect(screen.getByText(label)).toBeInTheDocument();
    }
    expect(container.querySelectorAll('.ds-robot svg[aria-hidden="true"]')).toHaveLength(4);
  });

  it('keeps KPI context and shows review messaging for invalid data', () => {
    const { rerender } = render(
      <KpiTile label="Sample count" href="#samples" value="12" context="Previous example" />,
    );
    expect(screen.getByRole('link')).toHaveTextContent('12');
    rerender(<KpiTile label="Sample count" href="#samples" value="12" state="error" />);
    expect(screen.queryByRole('link')).not.toBeInTheDocument();
    expect(screen.getByText('Data review required')).toBeInTheDocument();
    expect(screen.queryByText('12')).not.toBeInTheDocument();
  });

  it('sorts typed rows and reports the sort direction', async () => {
    interface Record {
      name: string;
      value: number;
    }
    const columns: ColumnDef<Record>[] = [
      { accessorKey: 'name', header: 'Name' },
      { accessorKey: 'value', header: 'Value', meta: { numeric: true } },
    ];
    render(
      <DataTable
        caption="Samples"
        columns={columns}
        data={[
          { name: 'Second', value: 2 },
          { name: 'First', value: 1 },
        ]}
      />,
    );
    const table = screen.getByRole('table', { name: 'Samples' });
    await userEvent.click(within(table).getByRole('button', { name: 'Name' }));
    expect(within(table).getByRole('columnheader', { name: 'Name' })).toHaveAttribute(
      'aria-sort',
      'ascending',
    );
    expect(within(table).getAllByRole('row')[1]).toHaveTextContent('First');
  });
});
