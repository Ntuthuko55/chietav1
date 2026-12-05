import type { Meta, StoryObj } from '@storybook/react';
import { Breadcrumb } from './index';

const meta = {
  title: 'Components/Navigation/Breadcrumb',
  component: Breadcrumb,
  parameters: {
    docs: {
      description: {
        component:
          'Use for location within the information hierarchy. The final crumb marks the current page.',
      },
    },
  },
  args: {
    items: [
      { label: 'Home', href: '#home' },
      { label: 'Records', href: '#records' },
      { label: 'Synthetic record' },
    ],
  },
} satisfies Meta<typeof Breadcrumb>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
