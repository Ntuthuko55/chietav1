import type { Meta, StoryObj } from '@storybook/react';
import { Card } from './index';

const meta = {
  title: 'Components/Data Display/Card',
  component: Card,
  parameters: {
    docs: {
      description: {
        component:
          'Flat surface with a subtle outline. Place headings and contextual information inside the card.',
      },
    },
  },
  args: {
    children: (
      <>
        <h2 className="ds-type-h2">Synthetic dataset</h2>
        <p>Reusable sections share the same surface and border.</p>
      </>
    ),
  },
} satisfies Meta<typeof Card>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
