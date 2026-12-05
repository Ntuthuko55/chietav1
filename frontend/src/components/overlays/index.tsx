import * as DialogPrimitive from '@radix-ui/react-dialog';
import * as MenuPrimitive from '@radix-ui/react-dropdown-menu';
import { X, type LucideIcon } from 'lucide-react';
import type { ReactElement, ReactNode } from 'react';
import { Icon } from '../../design/icons';
import { classes } from '../classes';
import { Button } from '../buttons';

export { Tooltip } from './Tooltip';

export interface DropdownMenuItem {
  id: string;
  label: string;
  onSelect: () => void;
  icon?: LucideIcon;
  shortcut?: string;
  disabled?: boolean;
  disabledReason?: string;
  destructive?: boolean;
  separatorBefore?: boolean;
}

interface DropdownMenuProps {
  trigger: ReactElement;
  items: readonly DropdownMenuItem[];
  label?: string;
  align?: 'start' | 'center' | 'end';
}

export function DropdownMenu({ trigger, items, label, align = 'start' }: DropdownMenuProps) {
  return (
    <MenuPrimitive.Root>
      <MenuPrimitive.Trigger asChild>{trigger}</MenuPrimitive.Trigger>
      <MenuPrimitive.Portal>
        <MenuPrimitive.Content className="ds-popup ds-action-menu" sideOffset={6} align={align}>
          {label && <MenuPrimitive.Label className="ds-menu-label">{label}</MenuPrimitive.Label>}
          {items.map(
            ({
              id,
              onSelect,
              icon,
              shortcut,
              label,
              disabled,
              disabledReason,
              destructive,
              separatorBefore,
            }) => (
              <MenuEntry
                key={id}
                {...{
                  id,
                  onSelect,
                  icon,
                  shortcut,
                  label,
                  disabled,
                  disabledReason,
                  destructive,
                  separatorBefore,
                }}
              />
            ),
          )}
        </MenuPrimitive.Content>
      </MenuPrimitive.Portal>
    </MenuPrimitive.Root>
  );
}

function MenuEntry({
  label,
  onSelect,
  icon,
  shortcut,
  disabled,
  destructive,
  disabledReason,
  separatorBefore,
}: DropdownMenuItem) {
  return (
    <>
      {separatorBefore && <MenuPrimitive.Separator className="ds-menu-separator" />}
      <MenuPrimitive.Item
        className="ds-menu-option"
        data-destructive={destructive || undefined}
        onSelect={onSelect}
        disabled={disabled}
        title={disabledReason}
      >
        {icon && <Icon icon={icon} />}
        <span>{label}</span>
        {shortcut && <kbd className="ds-menu-shortcut">{shortcut}</kbd>}
      </MenuPrimitive.Item>
    </>
  );
}

export interface DialogProps {
  title: string;
  description?: ReactNode;
  children?: ReactNode;
  trigger?: ReactElement;
  /** Supply open and onOpenChange together when controlling the overlay. */
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  footer?: ReactNode;
  className?: string;
}

function Overlay({
  title,
  description,
  children,
  trigger,
  open,
  onOpenChange,
  footer,
  className,
  sheet,
}: DialogProps & { sheet: boolean }) {
  return (
    <DialogPrimitive.Root open={open} onOpenChange={onOpenChange}>
      {trigger && <DialogPrimitive.Trigger asChild>{trigger}</DialogPrimitive.Trigger>}
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay className="ds-overlay" />
        <DialogPrimitive.Content
          className={classes('ds-dialog', sheet && 'ds-sheet', className)}
          {...(!description && { 'aria-describedby': undefined })}
        >
          <header className="ds-dialog-header">
            <div>
              <DialogPrimitive.Title className="ds-type-h1">{title}</DialogPrimitive.Title>
              {description && (
                <DialogPrimitive.Description>{description}</DialogPrimitive.Description>
              )}
            </div>
            <DialogPrimitive.Close asChild>
              <Button variant="ghost" className="ds-icon-button" aria-label="Close">
                <Icon icon={X} />
              </Button>
            </DialogPrimitive.Close>
          </header>
          {children && <div className="ds-dialog-body">{children}</div>}
          {footer && <footer className="ds-dialog-footer">{footer}</footer>}
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
}

export function Dialog(props: DialogProps) {
  return <Overlay {...props} sheet={false} />;
}

/** A side panel on desktop and a bottom sheet on small screens. */
export function Sheet(props: DialogProps) {
  return <Overlay {...props} sheet />;
}

export const DialogClose = DialogPrimitive.Close;
