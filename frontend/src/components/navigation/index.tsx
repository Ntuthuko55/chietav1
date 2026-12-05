import * as TabsPrimitive from '@radix-ui/react-tabs';
import { Check, ChevronDown, ChevronLeft, ChevronRight } from 'lucide-react';
import { useId, type ComponentPropsWithoutRef, type ReactNode } from 'react';
import { Icon } from '../../design/icons';
import { themeLabels, themes, useTheme, type Theme } from '../../design/theme';
import { Button } from '../buttons';
import { classes } from '../classes';

interface TabsProps extends ComponentPropsWithoutRef<typeof TabsPrimitive.Root> {
  label: string;
  items: readonly { value: string; label: string; content: ReactNode; disabled?: boolean }[];
}

export function Tabs({
  items,
  label,
  className,
  defaultValue = items[0]?.value,
  ...props
}: TabsProps) {
  return (
    <TabsPrimitive.Root
      {...props}
      defaultValue={defaultValue}
      className={classes('ds-tabs', className)}
    >
      <TabsPrimitive.List className="ds-tab-list" aria-label={label}>
        {items.map(({ value, label, disabled }) => (
          <TabsPrimitive.Trigger className="ds-tab" key={value} value={value} disabled={disabled}>
            {label}
          </TabsPrimitive.Trigger>
        ))}
      </TabsPrimitive.List>
      {items.map(({ value, content }) => (
        <TabsPrimitive.Content className="ds-tab-panel" key={value} value={value}>
          {content}
        </TabsPrimitive.Content>
      ))}
    </TabsPrimitive.Root>
  );
}

interface StepperProps {
  steps: readonly { id: string; label: string }[];
  currentStep: number;
  label?: string;
}

export function Stepper({ steps, currentStep, label = 'Progress' }: StepperProps) {
  return (
    <ol className="ds-stepper" aria-label={label}>
      {steps.map(({ id, label }, index) => (
        <li
          key={id}
          data-state={index < currentStep ? 'complete' : undefined}
          aria-current={index === currentStep ? 'step' : undefined}
        >
          <span className="ds-step-marker" aria-hidden="true">
            {index < currentStep ? <Icon icon={Check} size={13} /> : index + 1}
          </span>
          <span>
            {label}
            {index < currentStep && <span className="ds-visually-hidden">, completed</span>}
          </span>
        </li>
      ))}
    </ol>
  );
}

interface PaginationProps {
  page: number;
  pageCount: number;
  onPageChange: (page: number) => void;
  label?: string;
}

export function Pagination({
  page,
  pageCount,
  onPageChange,
  label = 'Pagination',
}: PaginationProps) {
  return (
    <nav className="ds-pagination" aria-label={label}>
      <Button
        variant="secondary"
        size="small"
        disabled={page <= 1}
        onClick={() => onPageChange(page - 1)}
        startIcon={<Icon icon={ChevronLeft} />}
      >
        Previous
      </Button>
      <span aria-live="polite" className="ds-tabular">
        {pageCount ? `Page ${page} of ${pageCount}` : 'No pages'}
      </span>
      <Button
        variant="secondary"
        size="small"
        disabled={page >= pageCount}
        onClick={() => onPageChange(page + 1)}
        endIcon={<Icon icon={ChevronRight} />}
      >
        Next
      </Button>
    </nav>
  );
}

interface BreadcrumbProps {
  items: readonly { label: string; href?: string }[];
  label?: string;
}

export function Breadcrumb({ items, label = 'Breadcrumb' }: BreadcrumbProps) {
  return (
    <nav aria-label={label}>
      <ol className="ds-breadcrumb">
        {items.map(({ href, label }, index) => (
          <li key={`${index}-${label}`}>
            {index > 0 && <Icon icon={ChevronRight} size={13} />}
            {index === items.length - 1 ? (
              <span aria-current="page">{label}</span>
            ) : href ? (
              <a href={href}>{label}</a>
            ) : (
              <span>{label}</span>
            )}
          </li>
        ))}
      </ol>
    </nav>
  );
}

export function ThemeSwitcher({
  label = 'Theme',
  className,
  onChange,
}: {
  label?: string;
  className?: string;
  onChange?: (theme: Theme) => void;
}) {
  const id = useId();
  const { theme, setTheme } = useTheme();
  return (
    <div className={classes('ds-theme-switcher', className)}>
      <label htmlFor={id}>{label}</label>
      <span className="ds-theme-select">
        <select
          id={id}
          className="ds-input"
          value={theme}
          onChange={(event) => {
            const nextTheme = event.currentTarget.value as Theme;
            setTheme(nextTheme);
            onChange?.(nextTheme);
          }}
        >
          {themes.map((option) => (
            <option key={option} value={option}>
              {themeLabels[option]}
            </option>
          ))}
        </select>
        <Icon icon={ChevronDown} size={14} />
      </span>
    </div>
  );
}

export function Separator({
  orientation = 'horizontal',
  decorative = true,
}: {
  orientation?: 'horizontal' | 'vertical';
  decorative?: boolean;
}) {
  return (
    <div
      className="ds-separator"
      data-orientation={orientation}
      role={decorative ? 'none' : 'separator'}
      aria-orientation={decorative ? undefined : orientation}
    />
  );
}
