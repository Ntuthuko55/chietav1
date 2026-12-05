import * as ToastPrimitive from '@radix-ui/react-toast';
import { X } from 'lucide-react';
import { createContext, useContext, useRef, useState, type ReactNode } from 'react';
import { Icon } from '../../design/icons';
import { Button } from '../buttons';
import { feedbackIcons, type FeedbackVariant } from './variants';

interface ToastMessage {
  title: string;
  description?: string;
  variant?: FeedbackVariant;
}

interface ToastProps extends ToastMessage {
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
}

const durations: Record<FeedbackVariant, number> = {
  success: 4000,
  info: 4000,
  warning: 8000,
  error: Infinity,
};
const ToastContext = createContext<((message: ToastMessage) => void) | null>(null);

export function Toast({ title, description, variant = 'success', open, onOpenChange }: ToastProps) {
  return (
    <ToastPrimitive.Root
      className="ds-toast"
      data-tone={variant}
      duration={durations[variant]}
      type={variant === 'error' ? 'foreground' : 'background'}
      open={open}
      onOpenChange={onOpenChange}
    >
      <Icon icon={feedbackIcons[variant]} size={18} className="ds-alert-icon" />
      <div>
        <ToastPrimitive.Title className="ds-toast-title">{title}</ToastPrimitive.Title>
        {description && <ToastPrimitive.Description>{description}</ToastPrimitive.Description>}
      </div>
      <ToastPrimitive.Close asChild>
        <Button
          className="ds-icon-button"
          size="small"
          variant="ghost"
          aria-label="Dismiss notification"
        >
          <Icon icon={X} />
        </Button>
      </ToastPrimitive.Close>
    </ToastPrimitive.Root>
  );
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const sequence = useRef(0);
  const [messages, setMessages] = useState<(ToastMessage & { id: number })[]>([]);
  const notify = (message: ToastMessage) => {
    const item = { ...message, id: sequence.current++ };
    setMessages((current) => [...current, item]);
  };

  return (
    <ToastContext.Provider value={notify}>
      <ToastPrimitive.Provider swipeDirection="right">
        {children}
        {messages.slice(0, 3).map(({ id, ...message }) => (
          <Toast
            key={id}
            {...message}
            open
            onOpenChange={(open) => {
              if (!open) setMessages((current) => current.filter((item) => item.id !== id));
            }}
          />
        ))}
        <ToastPrimitive.Viewport className="ds-toast-viewport" />
      </ToastPrimitive.Provider>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const notify = useContext(ToastContext);
  if (!notify) throw new Error('useToast requires a ToastProvider.');
  return notify;
}
