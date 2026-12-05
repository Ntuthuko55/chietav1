import type { Meta, StoryObj } from '@storybook/react';
import { DetailLayout } from './index';
import { ExampleHeading, ExamplePane } from './StoryExample';
import { Tabs } from '../navigation';

const meta = {
  title: 'Layouts/Detail',
  component: DetailLayout,
  parameters: {
    docs: {
      description: { component: 'T3. Context header and related content views managed by tabs.' },
    },
  },
} satisfies Meta<typeof DetailLayout>;

export default meta;

export const Default: StoryObj = {
  render: () => (
    <DetailLayout header={<ExampleHeading>Detail layout</ExampleHeading>}>
      <Tabs
        label="Sample detail"
        items={[
          {
            value: 'summary',
            label: 'Summary',
            content: <ExamplePane>Record details</ExamplePane>,
          },
          {
            value: 'history',
            label: 'History',
            content: <ExamplePane>Revision history</ExamplePane>,
          },
        ]}
      />
    </DetailLayout>
  ),
};
