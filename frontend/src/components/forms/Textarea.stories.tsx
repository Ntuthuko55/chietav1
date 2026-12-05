import type { Meta, StoryObj } from '@storybook/react';
import { Textarea } from './index';

const meta = {
  title: 'Components/Forms/Textarea',
  component: Textarea,
  parameters: {
    docs: {
      description: {
        component:
          'Use for longer input. Keep labels visible and describe formatting or length constraints as hints.',
      },
    },
  },
  args: { label: 'Description', hint: 'Summarise this synthetic record.' },
} satisfies Meta<typeof Textarea>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
export const Error: Story = { args: { error: 'Add a short description.', required: true } };
