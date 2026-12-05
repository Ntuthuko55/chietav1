import type { Meta, StoryObj } from '@storybook/react';
import { Button } from './index';
import { Download } from 'lucide-react';
import { Icon } from '../../design/icons';
const meta = {
  title: 'Components/Buttons/Button',
  component: Button,
  parameters: {
    docs: {
      description: {
        component:
          'Use one primary action per view. Use gold for exports, secondary for alternatives, ghost for compact inline actions and danger for confirmed destructive actions.',
      },
    },
  },
  args: { children: 'Save changes' },
} satisfies Meta<typeof Button>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
export const Loading: Story = { args: { loading: true } };
export const Variants: Story = {
  render: (args) => (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
      <Button {...args} variant="primary">
        Primary
      </Button>
      <Button {...args} variant="gold" startIcon={<Icon icon={Download} />}>
        Gold emphasis
      </Button>
      <Button {...args} variant="secondary">
        Secondary
      </Button>
      <Button {...args} variant="ghost">
        Ghost
      </Button>
      <Button {...args} variant="danger">
        Destructive
      </Button>
      <Button {...args} disabled disabledReason="Complete the required fields">
        Disabled
      </Button>
      <Button {...args} size="small">
        Small
      </Button>
    </div>
  ),
};
