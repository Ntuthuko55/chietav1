import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { ThemeProvider } from '../../design/theme';
import { Breadcrumb, Pagination, Separator, Stepper, Tabs, ThemeSwitcher } from './index';

describe('navigation', () => {
  it('moves between tabs using arrow keys', async () => {
    const user = userEvent.setup();
    render(
      <Tabs
        label="Views"
        items={[
          { value: 'first', label: 'First', content: 'First content' },
          { value: 'second', label: 'Second', content: 'Second content' },
        ]}
      />,
    );
    await user.tab();
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: 'Second' })).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByRole('tabpanel')).toHaveTextContent('Second content');
  });

  it('identifies the current step and breadcrumb', () => {
    render(
      <>
        <Stepper
          currentStep={1}
          steps={[
            { id: 'start', label: 'Start' },
            { id: 'review', label: 'Review' },
          ]}
        />
        <Breadcrumb items={[{ label: 'Home', href: '#home' }, { label: 'Sample' }]} />
        <Separator decorative={false} />
      </>,
    );
    expect(screen.getAllByRole('listitem')[1]).toHaveAttribute('aria-current', 'step');
    expect(screen.getByText('Sample')).toHaveAttribute('aria-current', 'page');
    expect(screen.getByRole('separator')).toHaveAttribute('aria-orientation', 'horizontal');
  });

  it('prevents navigation before the first page', async () => {
    const navigate = vi.fn();
    render(<Pagination page={1} pageCount={3} onPageChange={navigate} />);
    expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled();
    await userEvent.click(screen.getByRole('button', { name: 'Next' }));
    expect(navigate).toHaveBeenCalledWith(2);
  });

  it('switches and persists local themes', async () => {
    const { unmount } = render(
      <ThemeProvider>
        <ThemeSwitcher />
      </ThemeProvider>,
    );
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Theme' }), 'dark');
    expect(document.documentElement.dataset.theme).toBe('dark');
    unmount();
    render(
      <ThemeProvider>
        <ThemeSwitcher />
      </ThemeProvider>,
    );
    expect(screen.getByRole('combobox', { name: 'Theme' })).toHaveValue('dark');
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Theme' }), 'high-contrast');
    expect(document.documentElement.dataset.theme).toBe('high-contrast');
  });
});
