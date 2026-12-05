import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { Button } from '../buttons';
import {
  Alert,
  EmptyState,
  ErrorState,
  ProgressBar,
  Skeleton,
  Spinner,
  ToastProvider,
  useToast,
} from './index';

function NotifyButton() {
  const notify = useToast();
  return (
    <Button onClick={() => notify({ title: 'Example failed', variant: 'error' })}>
      Send notice
    </Button>
  );
}

describe('feedback', () => {
  it('exposes progress, loading states and errors to assistive technology', () => {
    render(
      <>
        <Skeleton label="Loading table" />
        <Spinner label="Refreshing page" />
        <ProgressBar label="Import sample" value={50} />
        <Alert variant="error" title="Review required">
          An example failed validation.
        </Alert>
      </>,
    );
    expect(screen.getByRole('status', { name: 'Loading table' })).toBeInTheDocument();
    expect(screen.getByText('Refreshing page')).toBeInTheDocument();
    expect(screen.getByRole('progressbar', { name: 'Import sample' })).toHaveAttribute(
      'value',
      '50',
    );
    expect(screen.getByRole('alert')).toHaveTextContent('Review required');
  });

  it('offers recovery actions and a trace reference', () => {
    render(
      <>
        <EmptyState title="No records" action={<Button>Change filters</Button>} />
        <ErrorState title="Couldn’t load" reference="SAMPLE-1" action={<Button>Retry</Button>} />
      </>,
    );
    expect(screen.getByRole('button', { name: 'Change filters' })).toBeInTheDocument();
    expect(screen.getByText('Reference SAMPLE-1')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
  });

  it('allows an error toast to be dismissed', async () => {
    render(
      <ToastProvider>
        <NotifyButton />
      </ToastProvider>,
    );
    await userEvent.click(screen.getByRole('button', { name: 'Send notice' }));
    expect(screen.getAllByText('Example failed').length).toBeGreaterThan(0);
    await userEvent.click(screen.getByRole('button', { name: 'Dismiss notification' }));
    await waitFor(() =>
      expect(
        screen.queryByRole('button', { name: 'Dismiss notification' }),
      ).not.toBeInTheDocument(),
    );
  });
});
