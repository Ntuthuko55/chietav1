import type { Meta, StoryObj } from '@storybook/react';
import { Switch } from './index';

const meta = {
  title: 'Components/Forms/Switch',
  component: Switch,
  parameters: {
    docs: {
      description: {
        component:
          'Toggle an immediate preference. Use a stable label that describes the setting whether on or off.',
      },
    },
  },
  args: { label: 'Show compact rows' },
} satisfies Meta<typeof Switch>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
export const Enabled: Story = { args: { defaultChecked: true } };
