import type { Meta, StoryObj } from '@storybook/react';
import { Alert } from './index';

const meta = {
  title: 'Components/Feedback/Alert',
  component: Alert,
  parameters: {
    docs: {
      description: {
        component:
          'Use inline feedback for success, information, warning and error. Explain what happened and provide an action when one is available.',
      },
    },
  },
  args: {
    title: 'Validation complete',
    variant: 'success',
    children: 'The synthetic entries passed validation.',
  },
} satisfies Meta<typeof Alert>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
export const Error: Story = {
  args: { variant: 'error', title: 'Review required', children: 'One required field is missing.' },
};
