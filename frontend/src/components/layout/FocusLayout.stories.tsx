import type { Meta, StoryObj } from '@storybook/react';
import { FocusLayout } from './index';
import { ExampleHeading, ExamplePane } from './StoryExample';

const meta = {
  title: 'Layouts/Focus',
  component: FocusLayout,
  parameters: {
    docs: {
      description: { component: 'T7. Focused content with an optional branded side panel.' },
    },
  },
} satisfies Meta<typeof FocusLayout>;

export default meta;

export const Default: StoryObj = {
  render: () => (
    <FocusLayout aside={<p>CHIETA Data Lab</p>}>
      <ExampleHeading>Focus layout</ExampleHeading>
      <ExamplePane>Preview content</ExamplePane>
    </FocusLayout>
  ),
};
