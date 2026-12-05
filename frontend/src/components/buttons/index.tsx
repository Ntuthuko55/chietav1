import { Slot, Slottable } from '@radix-ui/react-slot';
import {
  forwardRef,
  type ButtonHTMLAttributes,
  type MouseEventHandler,
  type ReactNode,
} from 'react';
import { classes } from '../classes';
import { Tooltip } from '../overlays/Tooltip';

export type ButtonVariant = 'primary' | 'gold' | 'secondary' | 'ghost' | 'danger';

export interface ButtonProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'onClick'> {
  onClick?: MouseEventHandler<HTMLElement>;
  variant?: ButtonVariant;
  size?: 'normal' | 'small';
  startIcon?: ReactNode;
  endIcon?: ReactNode;
  loading?: boolean;
  asChild?: boolean;
  disabledReason?: string;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  {
    variant = 'primary',
    size = 'normal',
    startIcon,
    endIcon,
    loading = false,
    asChild = false,
    disabledReason,
    disabled,
    type = 'button',
    className,
    children,
    onClick,
    ...props
  },
  ref,
) {
  const style = classes('ds-button', className);
  const unavailable = disabled || loading;

  if (asChild) {
    return (
      <Slot
        {...props}
        ref={ref}
        className={style}
        data-variant={variant}
        data-size={size}
        aria-busy={loading || undefined}
        aria-disabled={unavailable || undefined}
        onClick={(event) => {
          if (unavailable) {
            event.preventDefault();
            return;
          }
          onClick?.(event);
        }}
      >
        {loading ? <span className="ds-spinner" aria-hidden="true" /> : startIcon}
        <Slottable>{children}</Slottable>
        {endIcon}
      </Slot>
    );
  }

  const button = (
    <button
      {...props}
      ref={ref}
      type={type}
      className={style}
      data-variant={variant}
      data-size={size}
      aria-busy={loading || undefined}
      disabled={unavailable}
      onClick={onClick}
    >
      {loading ? <span className="ds-spinner" aria-hidden="true" /> : startIcon}
      {children}
      {endIcon}
    </button>
  );

  return disabled && disabledReason ? (
    <Tooltip content={disabledReason}>
      <span
        className="ds-disabled-explanation"
        role="group"
        tabIndex={0}
        aria-label={disabledReason}
      >
        {button}
      </span>
    </Tooltip>
  ) : (
    button
  );
});

export interface IconButtonProps
  extends Omit<ButtonProps, 'children' | 'startIcon' | 'endIcon' | 'asChild'> {
  label: string;
  icon: ReactNode;
  tooltip?: string;
}

export const IconButton = forwardRef<HTMLButtonElement, IconButtonProps>(function IconButton(
  { label, icon, tooltip = label, variant = 'ghost', className, ...props },
  ref,
) {
  return (
    <Tooltip content={tooltip}>
      <Button
        {...props}
        ref={ref}
        variant={variant}
        className={classes('ds-icon-button', className)}
        aria-label={label}
      >
        <span aria-hidden="true">{icon}</span>
      </Button>
    </Tooltip>
  );
});
