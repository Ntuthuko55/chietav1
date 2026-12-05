import type { Meta, StoryObj } from '@storybook/react';
import { IconButton } from './index';
import { RefreshCw } from 'lucide-react';
import { Icon } from '../../design/icons';
const meta = {
  title: 'Components/Buttons/Icon Button',
  component: IconButton,
  parameters: {
    docs: {
      description: {
        component:
          'Every icon-only action requires a descriptive accessible label. A tooltip shows the same label by default.',
      },
    },
  },
  args: { label: 'Refresh results', icon: <Icon icon={RefreshCw} /> },
} satisfies Meta<typeof IconButton>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
