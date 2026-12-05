import type { Meta, StoryObj } from '@storybook/react';
import { expect, userEvent, within } from '@storybook/test';
import { PasswordInput } from './PasswordInput';

const meta = {
  title: 'Components/Forms/PasswordInput',
  component: PasswordInput,
  args: { label: 'Password', autoComplete: 'current-password' },
} satisfies Meta<typeof PasswordInput>;
export default meta;
type Story = StoryObj<typeof meta>;

export const VisibilityToggle: Story = {
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    const input = canvas.getByLabelText('Password', { exact: true });
    await userEvent.type(input, 'Synthetic-Example-42!');
    await userEvent.click(canvas.getByRole('button', { name: 'Show password' }));
    await expect(input).toHaveAttribute('type', 'text');
    await userEvent.keyboard('{Enter}');
    await expect(input).toHaveAttribute('type', 'password');
  },
};
export const RequiredError: Story = {
  args: { required: true, error: 'Enter your password.' },
};
export const Disabled: Story = { args: { disabled: true } };
