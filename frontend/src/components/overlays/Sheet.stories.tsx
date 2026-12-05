import type { Meta, StoryObj } from '@storybook/react';
import { Sheet } from './index';
import { Button } from '../buttons';
import { Checkbox } from '../forms';
const meta = {
  title: 'Components/Overlays/Sheet',
  component: Sheet,
  parameters: {
    docs: {
      description: {
        component:
          'A focus-managed side panel becomes a bottom sheet on small screens. Use it for filters or short in-context tasks.',
      },
    },
  },
  args: {
    title: 'Record filters',
    description: 'Choose which synthetic records to show.',
    trigger: <Button variant="secondary">Open filters</Button>,
    children: <Checkbox label="Include closed records" />,
  },
} satisfies Meta<typeof Sheet>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
