import type { Meta, StoryObj } from '@storybook/react';
import { Dialog } from './index';
import { expect, userEvent, within } from '@storybook/test';
import { Button } from '../buttons';
import { DialogClose } from './index';
const meta = {
  title: 'Components/Overlays/Dialog',
  component: Dialog,
  parameters: {
    docs: {
      description: {
        component:
          'Use for a decision that requires focus. Provide a title, explain the consequence and restore focus to the trigger on close.',
      },
    },
  },
  args: {
    title: 'Archive synthetic record?',
    description: 'The example record will move to the archive.',
    trigger: <Button>Open confirmation</Button>,
    footer: (
      <>
        <DialogClose asChild>
          <Button variant="secondary">Cancel</Button>
        </DialogClose>
        <DialogClose asChild>
          <Button variant="danger">Archive</Button>
        </DialogClose>
      </>
    ),
  },
} satisfies Meta<typeof Dialog>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Confirmation: Story = {
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    const trigger = canvas.getByRole('button', { name: 'Open confirmation' });
    await userEvent.click(trigger);
    const page = within(canvasElement.ownerDocument.body);
    await expect(page.getByRole('dialog', { name: 'Archive synthetic record?' })).toBeVisible();
    await userEvent.keyboard('{Escape}');
    await expect(trigger).toHaveFocus();
  },
};
