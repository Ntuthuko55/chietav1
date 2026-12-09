import type { Meta, StoryObj } from '@storybook/react';
import type { Theme } from '../../design/theme';
import { LineChart } from './LineChart';

const meta = {
  title: 'Components/Charts/Line Chart',
  component: LineChart,
  args: {
    title: 'Saved quality findings by day',
    description: 'A synthetic example of persisted quality-run results.',
    unit: 'Findings',
    data: [
      { label: '2026-12-04', value: 3 },
      { label: '2026-12-05', value: 2 },
      { label: '2026-12-06', value: 1 },
    ],
  },
} satisfies Meta<typeof LineChart>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {
  render: (args, context) => <LineChart {...args} theme={context.globals.theme as Theme} />,
};

export const Empty: Story = {
  args: { ...meta.args, data: [], description: 'No saved results yet.' },
};
