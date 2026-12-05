import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Button } from '../buttons';
import { Dialog, DropdownMenu, Sheet, Tooltip } from './index';

describe('overlays', () => {
  it('opens a named dialog, confines Tab and restores focus', async () => {
    const user = userEvent.setup();
    render(
      <Dialog
        title="Approve sample?"
        description="Confirm your choice."
        trigger={<Button>Review</Button>}
      >
        <Button>Confirm</Button>
      </Dialog>,
    );
    const trigger = screen.getByRole('button', { name: 'Review' });
    await user.click(trigger);
    const dialog = screen.getByRole('dialog', { name: 'Approve sample?' });
    expect(dialog).toHaveAccessibleDescription('Confirm your choice.');
    await user.tab();
    expect(dialog).toContainElement(document.activeElement as HTMLElement);
    await user.keyboard('{Escape}');
    expect(dialog).not.toBeInTheDocument();
    await waitFor(() => expect(trigger).toHaveFocus());
  });

  it('shows sheet content with the same focus-managed dialog semantics', async () => {
    render(
      <Sheet title="Filters" trigger={<Button>Open filters</Button>}>
        Sample filters
      </Sheet>,
    );
    await userEvent.click(screen.getByRole('button', { name: 'Open filters' }));
    expect(screen.getByRole('dialog', { name: 'Filters' })).toHaveTextContent('Sample filters');
  });

  it('activates menu actions with the keyboard', async () => {
    const user = userEvent.setup();
    const choose = vi.fn();
    render(
      <DropdownMenu
        trigger={<Button>Actions</Button>}
        items={[{ id: 'open', label: 'Open record', onSelect: choose }]}
      />,
    );
    await user.tab();
    await user.keyboard('{Enter}');
    const entry = screen.getByRole('menuitem', { name: 'Open record' });
    await waitFor(() => expect(entry).toHaveFocus());
    await user.keyboard('{Enter}');
    expect(choose).toHaveBeenCalledOnce();
  });

  it('shows tooltip information on focus and dismisses it on Escape', async () => {
    const user = userEvent.setup();
    render(
      <Tooltip content="Synthetic sample">
        <Button>Details</Button>
      </Tooltip>,
    );
    await user.tab();
    expect(await screen.findByRole('tooltip')).toHaveTextContent('Synthetic sample');
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
  });
});
