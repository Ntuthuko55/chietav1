import type { Meta, StoryObj } from '@storybook/react';
import { CatalogueProfileCharts } from './CatalogueProfileCharts';

const meta = {
  title: 'Data Catalogue/Profile charts',
  component: CatalogueProfileCharts,
  args: {
    theme: 'light',
    worksheets: [{ id: 'synthetic-sheet', sheet_name: 'Synthetic APP' }],
    columns: [
      {
        original_name: 'Learner count',
        worksheet_id: 'synthetic-sheet',
        missing_percent: 2.5,
        distinct_count: 34,
      },
      {
        original_name: 'Programme',
        worksheet_id: 'synthetic-sheet',
        missing_percent: 0,
        distinct_count: 4,
      },
      {
        original_name: 'Reporting period',
        worksheet_id: 'synthetic-sheet',
        missing_percent: 1.25,
        distinct_count: 8,
      },
    ],
  },
} satisfies Meta<typeof CatalogueProfileCharts>;

export default meta;
type Story = StoryObj<typeof meta>;

export const SyntheticSavedProfile: Story = {};

export const EmptyProfile: Story = {
  args: { ...meta.args, columns: [], worksheets: [] },
};
