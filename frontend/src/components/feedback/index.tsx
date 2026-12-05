import { Database, Lock, TriangleAlert, type LucideIcon } from 'lucide-react';
import type { CSSProperties, HTMLAttributes, ReactNode } from 'react';
import { Icon } from '../../design/icons';
import { classes } from '../classes';
import { feedbackIcons, type FeedbackVariant } from './variants';

export { Toast, ToastProvider, useToast } from './Toast';

interface AlertProps extends Omit<HTMLAttributes<HTMLDivElement>, 'title'> {
  title: string;
  variant?: FeedbackVariant;
  action?: ReactNode;
}

export function Alert({
  title,
  variant = 'info',
  children,
  className,
  role,
  action,
  ...props
}: AlertProps) {
  return (
    <div
      {...props}
      className={classes('ds-alert', className)}
      data-tone={variant}
      role={role ?? (variant === 'error' ? 'alert' : undefined)}
    >
      <Icon icon={feedbackIcons[variant]} size={18} className="ds-alert-icon" />
      <div className="ds-alert-copy">
        <strong>{title}</strong>
        {children && <div>{children}</div>}
      </div>
      {action && <div className="ds-alert-action">{action}</div>}
    </div>
  );
}

interface SkeletonProps extends HTMLAttributes<HTMLSpanElement> {
  width?: CSSProperties['width'];
  height?: CSSProperties['height'];
  label?: string;
}

/** Use a single labelled skeleton for a group of loading placeholders. */
export function Skeleton({ width, height, label, className, style, ...props }: SkeletonProps) {
  return (
    <span
      {...props}
      className={classes('ds-skeleton', className)}
      style={{ ...style, width, height }}
      role={label ? 'status' : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    />
  );
}

export function Spinner({ label = 'Loading' }: { label?: string }) {
  return (
    <span role="status" className="ds-spinner-status">
      <span className="ds-spinner" aria-hidden="true" />
      <span className="ds-visually-hidden">{label}</span>
    </span>
  );
}

interface StateProps {
  title: string;
  description?: ReactNode;
  action?: ReactNode;
  icon?: LucideIcon;
  className?: string;
}

function State({ title, description, action, icon, className }: StateProps) {
  return (
    <div className={classes('ds-state', className)}>
      {icon && <Icon icon={icon} size={28} className="ds-state-icon" />}
      <strong>{title}</strong>
      {description && <div className="ds-state-description">{description}</div>}
      {action && <div className="ds-state-action">{action}</div>}
    </div>
  );
}

export function EmptyState({
  icon = Database,
  restricted,
  ...props
}: StateProps & { restricted?: boolean }) {
  return <State {...props} icon={restricted ? Lock : icon} />;
}

export function ErrorState({
  icon = TriangleAlert,
  reference,
  className,
  description,
  ...props
}: StateProps & { reference?: string }) {
  return (
    <State
      {...props}
      icon={icon}
      className={classes('ds-state-error', className)}
      description={
        description || reference ? (
          <>
            {description}
            {reference && <div className="ds-state-reference">Reference {reference}</div>}
          </>
        ) : undefined
      }
    />
  );
}

export function ProgressBar({
  label,
  value,
  max = 100,
}: {
  label: string;
  value?: number;
  max?: number;
}) {
  return <progress className="ds-progress" aria-label={label} value={value} max={max} />;
}
