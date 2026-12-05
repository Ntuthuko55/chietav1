import type { Meta, StoryObj } from '@storybook/react';
import { Stepper } from './index';

const meta = {
  title: 'Components/Navigation/Stepper',
  component: Stepper,
  parameters: {
    docs: {
      description: {
        component:
          'Show progress across sequential stages. The current step is zero-indexed and exposed to assistive technology.',
      },
    },
  },
  args: {
    currentStep: 1,
    steps: [
      { id: 'file', label: 'Select file' },
      { id: 'details', label: 'Add details' },
      { id: 'review', label: 'Review' },
    ],
  },
} satisfies Meta<typeof Stepper>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
