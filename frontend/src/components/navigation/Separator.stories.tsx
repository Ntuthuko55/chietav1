import type { Meta, StoryObj } from '@storybook/react';
import { Separator } from './index';

const meta = {
  title: 'Components/Navigation/Separator',
  component: Separator,
  parameters: {
    docs: {
      description: {
        component:
          'Use a horizontal or vertical line to group related content. It is decorative by default.',
      },
    },
  },
  args: { decorative: false },
} satisfies Meta<typeof Separator>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {
  render: (args) => (
    <>
      <p>First group</p>
      <Separator {...args} />
      <p>Second group</p>
    </>
  ),
};
