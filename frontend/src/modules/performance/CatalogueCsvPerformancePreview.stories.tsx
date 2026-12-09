import type { Meta, StoryObj } from '@storybook/react';
import { CatalogueCsvPerformancePreview } from './PerformanceCsvVisualisations';

const syntheticFile = new File(
  [
    'Synthetic APP extract\nCreated for demonstration\nFY,Quarter,Code,Measure,Programme,Quarter target,Quarter actual\n2026/27,Q1,DEMO-1,Work placements,Programme 1,25,27\n2026/27,Q2,DEMO-1,Work placements,Programme 1,30,28\n2026/27,Q1,DEMO-2,Participants enrolled,Programme 2,40,35\n2026/27,Q2,DEMO-2,Participants enrolled,Programme 2,42,44',
  ],
  'synthetic-app-preview.csv',
  { type: 'text/csv' },
);

const meta = {
  title: 'CHIETA/Performance/Catalogue CSV preview',
  component: CatalogueCsvPerformancePreview,
  args: {
    file: syntheticFile,
    headerRow: 3,
    mappedColumns: {
      0: 'financial_year',
      1: 'reporting_period',
      2: 'indicator_id',
      3: 'indicator_name',
      4: 'programme',
      5: 'period_target',
      6: 'period_actual',
    },
  },
  parameters: { layout: 'fullscreen' },
} satisfies Meta<typeof CatalogueCsvPerformancePreview>;

export default meta;
type Story = StoryObj<typeof meta>;

export const SyntheticCatalogueUpload: Story = {};
