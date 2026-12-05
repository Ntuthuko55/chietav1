import type { Meta, StoryObj } from '@storybook/react';
import { WizardLayout } from './index';
import { ExampleHeading, ExamplePane } from './StoryExample';
import { Stepper } from '../navigation';
import { Button } from '../buttons';

const meta = {
  title: 'Layouts/Wizard',
  component: WizardLayout,
  parameters: {
    docs: {
      description: {
        component: 'T4. Visible step indicator, working content, optional help and a footer.',
      },
    },
  },
} satisfies Meta<typeof WizardLayout>;

export default meta;

export const Default: StoryObj = {
  render: () => (
    <WizardLayout
      header={<ExampleHeading>Wizard layout</ExampleHeading>}
      steps={
        <Stepper
          currentStep={1}
          steps={[
            { id: 'start', label: 'Start' },
            { id: 'review', label: 'Review' },
          ]}
        />
      }
      help={<ExamplePane>Help for the current step</ExamplePane>}
      footer={
        <>
          <Button variant="secondary">Back</Button>
          <Button>Continue</Button>
        </>
      }
    >
      <ExamplePane>Current step content</ExamplePane>
    </WizardLayout>
  ),
};
