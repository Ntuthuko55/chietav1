import type { Meta, StoryObj } from '@storybook/react';
import { RobotStatus } from './index';

const meta = {
  title: 'CHIETA Components/Robot Status',
  component: RobotStatus,
  parameters: {
    docs: {
      description: {
        component:
          'Displays the four official status labels and distinct shapes. Status values are provided by the caller.',
      },
    },
  },
  args: { status: 'achieved' },
} satisfies Meta<typeof RobotStatus>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
export const AllStatuses: Story = {
  render: () => (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
      <RobotStatus status="achieved" />
      <RobotStatus status="below-target" />
      <RobotStatus status="nil-achievement" />
      <RobotStatus status="future-target" />
    </div>
  ),
};
