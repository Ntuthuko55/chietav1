import type { Meta, StoryObj } from '@storybook/react';
import { SensitivityBadge } from './index';

const meta = {
  title: 'CHIETA Components/Sensitivity Badges',
  component: SensitivityBadge,
  parameters: {
    docs: {
      description: {
        component:
          'Shows a data classification supplied by the application. Pair it with permission enforcement in the API when that layer is available.',
      },
    },
  },
  args: { level: 'internal' },
} satisfies Meta<typeof SensitivityBadge>;

export default meta;
type Story = StoryObj<typeof meta>;

export const AllLevels: Story = {
  render: () => (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
      <SensitivityBadge level="public" />
      <SensitivityBadge level="internal" />
      <SensitivityBadge level="restricted" />
      <SensitivityBadge level="highly-restricted" />
    </div>
  ),
};
