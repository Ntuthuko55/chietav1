import type { Meta, StoryObj } from '@storybook/react';
import { CatalogueEmptyState } from './CataloguePages';

const meta = {
  title: 'Data Catalogue/Empty state',
  component: CatalogueEmptyState,
  args: {
    icon: 'database',
    title: 'No approved datasets match',
    body: 'Approved datasets appear after their Data Owner records an authorisation decision.',
  },
} satisfies Meta<typeof CatalogueEmptyState>;

export default meta;
type Story = StoryObj<typeof meta>;

export const CatalogueEmpty: Story = {};
export const OwnerQueueEmpty: Story = {
  args: {
    icon: 'shield',
    title: 'No requests are waiting',
    body: 'New dataset authorisation requests assigned to your role will appear here.',
  },
};
