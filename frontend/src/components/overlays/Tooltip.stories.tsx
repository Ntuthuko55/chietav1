import type { Meta, StoryObj } from '@storybook/react';
import { Tooltip } from './index';
import { Button } from '../buttons';
const meta = {
  title: 'Components/Overlays/Tooltip',
  component: Tooltip,
  parameters: {
    docs: {
      description: {
        component:
          'Shows short, supplementary information on focus or after a 400 ms hover. Escape dismisses it.',
      },
    },
  },
  args: {
    content: 'Synthetic values for development testing.',
    children: <Button variant="secondary">About these values</Button>,
  },
} satisfies Meta<typeof Tooltip>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
