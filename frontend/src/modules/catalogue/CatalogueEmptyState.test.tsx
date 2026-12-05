import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { CatalogueEmptyState } from './CataloguePages';

describe('CatalogueEmptyState', () => {
  it('announces a useful empty result and its action', () => {
    render(
      <CatalogueEmptyState
        icon="database"
        title="No approved datasets match"
        body="The Data Owner must approve a dataset before it appears here."
        action={<a href="/catalogue/upload?step=1">Submit a dataset</a>}
      />,
    );

    expect(screen.getByRole('heading', { name: 'No approved datasets match' })).toBeInTheDocument();
    expect(
      screen.getByText('The Data Owner must approve a dataset before it appears here.'),
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Submit a dataset' })).toHaveAttribute(
      'href',
      '/catalogue/upload?step=1',
    );
  });
});
