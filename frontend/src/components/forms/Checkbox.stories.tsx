import type { Meta, StoryObj } from '@storybook/react';
import { Checkbox } from './index';

const meta = {
  title: 'Components/Forms/Checkbox',
  component: Checkbox,
  parameters: {
    docs: {
      description: {
        component:
          'Choose independent options or represent a partially selected set using the indeterminate state.',
      },
    },
  },
  args: { label: 'Include archived records' },
} satisfies Meta<typeof Checkbox>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
export const Mixed: Story = { args: { checked: 'indeterminate' } };
export const Disabled: Story = { args: { disabled: true } };
