import type { Meta, StoryObj } from '@storybook/react';
import type { ColumnDef } from '@tanstack/react-table';
import { DataTable } from './DataTable';

interface SampleRecord {
  name: string;
  files: number;
  format: string;
}
const records: SampleRecord[] = [
  { name: 'Sample roster', files: 3, format: 'CSV' },
  { name: 'Sample inventory', files: 11, format: 'XLSX' },
  { name: 'Sample register', files: 6, format: 'CSV' },
];
const columns: ColumnDef<SampleRecord>[] = [
  { accessorKey: 'name', header: 'Name' },
  { accessorKey: 'files', header: 'Files', meta: { numeric: true } },
  { accessorKey: 'format', header: 'Format' },
];

function SampleTable({ density, empty }: { density?: 'comfortable' | 'compact'; empty?: boolean }) {
  return (
    <DataTable
      caption="Synthetic records"
      data={empty ? [] : records}
      columns={columns}
      density={density}
    />
  );
}

const meta = {
  title: 'Components/Data Display/Data Table',
  component: SampleTable,
  parameters: {
    docs: {
      description: {
        component:
          'Supply typed TanStack columns and an accessible caption. Numeric values align to the end, headers expose sort order, and mobile rows stack into cards.',
      },
    },
  },
} satisfies Meta<typeof SampleTable>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Sortable: Story = {};
export const Compact: Story = { args: { density: 'compact' } };
export const Empty: Story = { args: { empty: true } };
