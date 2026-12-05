import type { Meta, StoryObj } from '@storybook/react';
import { CatalogueLayout } from './index';
import { ExampleHeading, ExamplePane } from './StoryExample';
import { SearchInput } from '../forms';

const meta = {
  title: 'Layouts/Catalogue',
  component: CatalogueLayout,
  parameters: {
    docs: {
      description: {
        component: 'T2. Heading, filter or action row, collection and an optional footer.',
      },
    },
  },
} satisfies Meta<typeof CatalogueLayout>;

export default meta;

export const Default: StoryObj = {
  render: () => (
    <CatalogueLayout
      header={<ExampleHeading>Catalogue layout</ExampleHeading>}
      filters={<SearchInput label="Find a sample record" />}
    >
      <ExamplePane>Collection results</ExamplePane>
    </CatalogueLayout>
  ),
};
