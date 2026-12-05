import type { Meta, StoryObj } from '@storybook/react';
import { SearchInput } from './index';
import { useState } from 'react';
const meta = {
  title: 'Components/Forms/Search Input',
  component: SearchInput,
  parameters: {
    docs: {
      description: {
        component:
          'A labelled search field with an optional clear action provided by the consuming screen.',
      },
    },
  },
  args: { label: 'Search records', placeholder: 'Search titles' },
} satisfies Meta<typeof SearchInput>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
export const Clearable: Story = {
  render: function SearchStory(args) {
    const [query, setQuery] = useState('Training');
    return (
      <SearchInput
        {...args}
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        onClear={() => setQuery('')}
      />
    );
  },
};
