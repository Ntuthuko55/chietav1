import type { Meta, StoryObj } from '@storybook/react';
import type { Theme } from '../../design/theme';
import { BarChart } from './BarChart';

const meta = {
  title: 'Components/Charts/Bar Chart',
  component: BarChart,
  args: {
    title: 'Sample files by group',
    description: 'Group B has the most sample files. All values are synthetic.',
    unit: 'Files',
    data: [
      { label: 'Group A', value: 6 },
      { label: 'Group B', value: 11 },
      { label: 'Group C', value: 4 },
    ],
  },
  parameters: {
    docs: {
      description: {
        component:
          'Compare categories from a zero baseline. Provide a descriptive summary and expose the underlying values using the data table.',
      },
    },
  },
} satisfies Meta<typeof BarChart>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {
  render: (args, context) => <BarChart {...args} theme={context.globals.theme as Theme} />,
};
export const Empty: Story = { args: { data: [], description: 'This sample collection is empty.' } };
