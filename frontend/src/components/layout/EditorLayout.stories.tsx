import type { Meta, StoryObj } from '@storybook/react';
import { EditorLayout } from './index';
import { ExampleHeading, ExamplePane } from './StoryExample';

const meta = {
  title: 'Layouts/Editor',
  component: EditorLayout,
  parameters: {
    docs: {
      description: {
        component:
          'T5. Three panes with central working content. The panes stack at narrow widths.',
      },
    },
  },
} satisfies Meta<typeof EditorLayout>;

export default meta;

export const Default: StoryObj = {
  render: () => (
    <EditorLayout
      header={<ExampleHeading>Editor layout</ExampleHeading>}
      left={<ExamplePane>Available fields</ExamplePane>}
      right={<ExamplePane>Properties</ExamplePane>}
    >
      <ExamplePane>Editor content</ExamplePane>
    </EditorLayout>
  ),
};
