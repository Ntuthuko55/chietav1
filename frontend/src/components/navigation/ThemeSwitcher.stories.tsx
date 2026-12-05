import type { Meta, StoryObj } from '@storybook/react';
import { ThemeSwitcher } from './index';
const meta = {
  title: 'Components/Navigation/Theme Switcher',
  component: ThemeSwitcher,
  parameters: {
    docs: {
      description: {
        component:
          'Exposes system, light, dark and high-contrast options. Signed-in profile preferences are saved by the API.',
      },
    },
  },
} satisfies Meta<typeof ThemeSwitcher>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
