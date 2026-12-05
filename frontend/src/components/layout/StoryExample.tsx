import type { ReactNode } from 'react';
import { Card } from '../data-display';

export function ExampleHeading({ children }: { children: ReactNode }) {
  return (
    <h1 className="ds-type-h1" style={{ margin: 0 }}>
      {children}
    </h1>
  );
}

export function ExamplePane({ children }: { children: ReactNode }) {
  return (
    <Card style={{ minHeight: 120 }}>
      <h2 className="ds-type-h2" style={{ margin: 0 }}>
        {children}
      </h2>
    </Card>
  );
}
