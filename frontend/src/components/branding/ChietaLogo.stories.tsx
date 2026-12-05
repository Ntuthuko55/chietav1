import type { Meta, StoryObj } from '@storybook/react';
import { ChietaLogo } from './ChietaLogo';

const meta = {
  title: 'CHIETA Components/ChietaLogo',
  component: ChietaLogo,
  parameters: {
    docs: {
      description: {
        component:
          'Official CHIETA artwork served locally. The white backing preserves its original colours on every theme.',
      },
    },
  },
} satisfies Meta<typeof ChietaLogo>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
export const Sidebar: Story = {
  args: { sidebar: true },
  parameters: { viewport: { defaultViewport: 'tablet' } },
};
