import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Button, IconButton } from './index';

describe('buttons', () => {
  it('supports keyboard activation and prevents actions while loading', async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    const { rerender } = render(<Button onClick={onClick}>Save</Button>);
    await user.tab();
    await user.keyboard('{Enter}');
    expect(onClick).toHaveBeenCalledOnce();
    rerender(
      <Button loading onClick={onClick}>
        Save
      </Button>,
    );
    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Save' })).toHaveAttribute('aria-busy', 'true');
  });

  it('keeps navigation as a link and identifies icon-only actions', () => {
    render(
      <>
        <Button asChild>
          <a href="#records">Open records</a>
        </Button>
        <IconButton label="Refresh" icon="+" />
      </>,
    );
    expect(screen.getByRole('link', { name: 'Open records' })).toHaveAttribute('href', '#records');
    expect(screen.getByRole('button', { name: 'Refresh' })).toBeInTheDocument();
  });
});
