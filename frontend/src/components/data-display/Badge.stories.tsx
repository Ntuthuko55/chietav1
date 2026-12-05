import type { Meta, StoryObj } from '@storybook/react';
import { Badge } from './index';

const meta = {
  title: 'Components/Data Display/Badge',
  component: Badge,
  parameters: {
    docs: {
      description: {
        component:
          'A small labelled marker for supplemental information. Use RobotStatus and SensitivityBadge for CHIETA-specific meanings.',
      },
    },
  },
  args: { children: 'Sample', tone: 'neutral' },
} satisfies Meta<typeof Badge>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
