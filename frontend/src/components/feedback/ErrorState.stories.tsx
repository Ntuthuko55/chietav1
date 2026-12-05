import type { Meta, StoryObj } from '@storybook/react';
import { ErrorState } from './index';
import { Button } from '../buttons';
const meta = {
  title: 'Components/Feedback/Error State',
  component: ErrorState,
  parameters: {
    docs: {
      description: {
        component:
          'Give a clear recovery action and display the request reference if one is available.',
      },
    },
  },
  args: {
    title: 'Couldn’t load the sample',
    description: 'Try again to load the synthetic records.',
    reference: 'SAMPLE-01',
    action: <Button variant="secondary">Try again</Button>,
  },
} satisfies Meta<typeof ErrorState>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
