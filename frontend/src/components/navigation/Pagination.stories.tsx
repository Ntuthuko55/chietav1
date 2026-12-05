import type { Meta, StoryObj } from '@storybook/react';
import { Pagination } from './index';
import { useState } from 'react';
const meta = {
  title: 'Components/Navigation/Pagination',
  component: Pagination,
  parameters: {
    docs: {
      description: {
        component:
          'Connect to page state using one-indexed page numbers. Previous and next disable at the bounds.',
      },
    },
  },
  args: { page: 1, pageCount: 4, onPageChange: () => {} },
} satisfies Meta<typeof Pagination>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {
  render: function PageStory(args) {
    const [page, setPage] = useState(args.page);
    return <Pagination {...args} page={page} onPageChange={setPage} />;
  },
};
