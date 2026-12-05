import type { Meta, StoryObj } from '@storybook/react';
import { DropdownMenu } from './index';
import { Archive, Eye } from 'lucide-react';
import { Button } from '../buttons';
const meta = {
  title: 'Components/Overlays/Dropdown Menu',
  component: DropdownMenu,
  parameters: {
    docs: {
      description: {
        component:
          'Group actions on an object. Place a destructive action last and use a separate confirmation dialog.',
      },
    },
  },
  args: {
    trigger: <Button variant="secondary">Record actions</Button>,
    label: 'Row actions',
    items: [
      { id: 'open', label: 'Open record', onSelect: () => {}, icon: Eye, shortcut: 'Enter' },
      {
        id: 'archive',
        label: 'Archive',
        onSelect: () => {},
        icon: Archive,
        destructive: true,
        separatorBefore: true,
      },
    ],
  },
} satisfies Meta<typeof DropdownMenu>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
