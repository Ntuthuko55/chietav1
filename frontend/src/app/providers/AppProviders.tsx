import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useState } from 'react';
import type { PropsWithChildren } from 'react';
import { ThemeProvider } from '../../design/theme';
import { IdentityProvider } from './IdentityProvider';
import './i18n';

export function AppProviders({ children }: PropsWithChildren) {
  const [client] = useState(() => new QueryClient());

  return (
    <ThemeProvider>
      <QueryClientProvider client={client}>
        <IdentityProvider>{children}</IdentityProvider>
      </QueryClientProvider>
    </ThemeProvider>
  );
}
