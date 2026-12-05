import * as Primitive from '@radix-ui/react-tooltip';
import type { ReactElement, ReactNode } from 'react';

interface TooltipProps {
  children: ReactElement;
  content: ReactNode;
  delay?: number;
  side?: 'top' | 'right' | 'bottom' | 'left';
}

export function Tooltip({ children, content, delay = 400, side = 'top' }: TooltipProps) {
  return (
    <Primitive.Provider delayDuration={delay}>
      <Primitive.Root>
        <Primitive.Trigger asChild>{children}</Primitive.Trigger>
        <Primitive.Portal>
          <Primitive.Content className="ds-tooltip" side={side} sideOffset={6}>
            {content}
            <Primitive.Arrow className="ds-tooltip-arrow" />
          </Primitive.Content>
        </Primitive.Portal>
      </Primitive.Root>
    </Primitive.Provider>
  );
}
