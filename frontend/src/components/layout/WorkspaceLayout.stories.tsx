import type { Meta, StoryObj } from '@storybook/react';
import { WorkspaceLayout } from './index';
import { ExampleHeading, ExamplePane } from './StoryExample';

const meta = {
  title: 'Layouts/Workspace',
  component: WorkspaceLayout,
  parameters: {
    docs: {
      description: {
        component:
          'T6. A primary working area and secondary context, side by side from tablet width.',
      },
    },
  },
} satisfies Meta<typeof WorkspaceLayout>;

export default meta;

export const Default: StoryObj = {
  render: () => (
    <WorkspaceLayout
      header={<ExampleHeading>Workspace layout</ExampleHeading>}
      secondary={<ExamplePane>Result context</ExamplePane>}
    >
      <ExamplePane>Working area</ExamplePane>
    </WorkspaceLayout>
  ),
};
