import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Checkbox, Input, RadioGroup, SearchInput, Select, Switch, Textarea } from './index';

describe('form fields', () => {
  it('associates required fields, hints, and errors with their controls', () => {
    render(
      <>
        <Input label="Title" required hint="Use a short title." error="Enter a title." />
        <Textarea label="Description" readOnly value="Sample context" />
      </>,
    );
    const title = screen.getByRole('textbox', { name: 'Title' });
    expect(title).toBeRequired();
    expect(title).toHaveAttribute('aria-invalid', 'true');
    expect(title).toHaveAccessibleDescription('Use a short title. Enter a title.');
    expect(screen.getByRole('textbox', { name: 'Description' })).toHaveAttribute('readonly');
  });

  it('provides a clear action for a populated search', async () => {
    const onClear = vi.fn();
    render(
      <SearchInput label="Search samples" value="Data" onChange={() => {}} onClear={onClear} />,
    );
    expect(screen.getByRole('searchbox', { name: 'Search samples' })).toHaveValue('Data');
    await userEvent.click(screen.getByRole('button', { name: 'Clear search' }));
    expect(onClear).toHaveBeenCalledOnce();
  });

  it('labels grouped selections and associates errors', () => {
    render(
      <Select
        label="Period"
        defaultValue="q2"
        error="Select an available period."
        options={[{ label: 'Quarters', options: [{ value: 'q2', label: 'Quarter 2' }] }]}
      />,
    );
    const select = screen.getByRole('combobox', { name: 'Period' });
    expect(select).toHaveTextContent('Quarter 2');
    expect(select).toHaveAttribute('aria-invalid', 'true');
    expect(select).toHaveAccessibleDescription('Select an available period.');
  });

  it('supports keyboard selection, checked and mixed states', async () => {
    const user = userEvent.setup();
    render(
      <>
        <Checkbox label="Include archived" defaultChecked="indeterminate" />
        <RadioGroup
          label="Format"
          defaultValue="csv"
          options={[
            { value: 'csv', label: 'CSV' },
            { value: 'xlsx', label: 'Excel' },
          ]}
        />
        <Switch label="Compact rows" />
      </>,
    );
    const checkbox = screen.getByRole('checkbox', { name: 'Include archived' });
    expect(checkbox).toBePartiallyChecked();
    await user.tab();
    await user.keyboard(' ');
    expect(checkbox).toBeChecked();
    expect(screen.getByRole('radiogroup', { name: 'Format' })).toBeInTheDocument();
    const csv = screen.getByRole('radio', { name: 'CSV' });
    csv.focus();
    await user.keyboard('{ArrowDown}');
    expect(screen.getByRole('radio', { name: 'Excel' })).toHaveFocus();
    await user.keyboard(' ');
    expect(screen.getByRole('radio', { name: 'Excel' })).toBeChecked();
    const toggle = screen.getByRole('switch', { name: 'Compact rows' });
    await user.click(toggle);
    expect(toggle).toBeChecked();
  });
});
