import type { Meta, StoryObj } from '@storybook/react';
import { Input } from './index';
import { expect, userEvent, within } from '@storybook/test';
import { useState } from 'react';
import { useForm, type ResolverResult } from 'react-hook-form';
import { z } from 'zod';
import { Button } from '../buttons';
const meta = {
  title: 'Components/Forms/Input',
  component: Input,
  parameters: {
    docs: {
      description: {
        component:
          'Provide a visible label. Inline hint and error copy are associated with the input and remain readable at mobile widths.',
      },
    },
  },
  args: { label: 'Title', placeholder: 'Enter a title' },
} satisfies Meta<typeof Input>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
export const RequiredError: Story = {
  args: { required: true, error: 'Enter a title to continue.' },
};
export const ReadOnly: Story = { args: { readOnly: true, value: 'Sample dataset' } };
export const ValidatedForm: Story = {
  render: () => <SampleForm />,
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await userEvent.click(canvas.getByRole('button', { name: 'Save' }));
    await expect(canvas.getByText('Enter at least three characters.')).toBeVisible();
    await userEvent.type(canvas.getByRole('textbox', { name: 'Title' }), 'Sample');
    await userEvent.click(canvas.getByRole('button', { name: 'Save' }));
    await expect(canvas.getByRole('status')).toHaveTextContent('Saved Sample');
  },
};

const schema = z.object({ title: z.string().trim().min(3, 'Enter at least three characters.') });
type FormValues = z.infer<typeof schema>;

function SampleForm() {
  const [saved, setSaved] = useState('');
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<FormValues>({
    mode: 'onBlur',
    resolver: (values): ResolverResult<FormValues> => {
      const result = schema.safeParse(values);
      return result.success
        ? { values: result.data, errors: {} }
        : {
            values: {},
            errors: { title: { type: 'validation', message: result.error.issues[0]?.message } },
          };
    },
  });
  return (
    <form
      noValidate
      onSubmit={handleSubmit(({ title }) => setSaved(title))}
      style={{ display: 'grid', gap: 12, maxWidth: 360 }}
    >
      <Input label="Title" required error={errors.title?.message} {...register('title')} />
      <Button type="submit">Save</Button>
      {saved && <div role="status">Saved {saved}</div>}
    </form>
  );
}
