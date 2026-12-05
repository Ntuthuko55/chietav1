import type { Meta, StoryObj } from '@storybook/react';
import { Toast } from './index';
import type { ComponentProps } from 'react';
import { Button } from '../buttons';
import { ToastProvider, useToast } from './index';
const meta = {
  title: 'Components/Feedback/Toast',
  component: Toast,
  parameters: {
    docs: {
      description: {
        component:
          'Transient notifications are queued, with three shown at a time. Success lasts four seconds, warning lasts eight and error waits for dismissal.',
      },
    },
  },
  args: {
    title: 'Sample saved',
    description: 'The synthetic record has been saved.',
    variant: 'success',
  },
} satisfies Meta<typeof Toast>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Triggered: Story = {
  render: ({ title, description, variant }) => (
    <ToastProvider>
      <ToastTrigger {...{ title, description, variant }} />
    </ToastProvider>
  ),
};

function ToastTrigger({ title, description, variant }: ComponentProps<typeof Toast>) {
  const notify = useToast();
  return <Button onClick={() => notify({ title, description, variant })}>Show notification</Button>;
}
