import type { Meta, StoryObj } from '@storybook/react';
import { RadioGroup } from './index';

const meta = {
  title: 'Components/Forms/Radio Group',
  component: RadioGroup,
  parameters: {
    docs: {
      description: {
        component:
          'Present a small number of mutually exclusive items. The group title and item labels remain visible.',
      },
    },
  },
  args: {
    label: 'Output format',
    defaultValue: 'summary',
    options: [
      { value: 'summary', label: 'Summary' },
      { value: 'detail', label: 'Detail' },
    ],
  },
} satisfies Meta<typeof RadioGroup>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
