import { createContext, useContext } from 'react';
import type { PropsWithChildren } from 'react';

export interface ReportingSelection {
  financial_year: { id: string; label: string } | null;
  reporting_period: { id: string; code: string; label: string } | null;
  status: 'selected' | 'not_selected' | 'loading';
}

const ReportingContext = createContext<ReportingSelection | null>(null);

export function ReportingContextProvider({
  value,
  children,
}: PropsWithChildren<{ value: ReportingSelection }>) {
  return <ReportingContext.Provider value={value}>{children}</ReportingContext.Provider>;
}

export function useReportingContext() {
  const context = useContext(ReportingContext);
  if (!context) throw new Error('useReportingContext requires a ReportingContextProvider.');
  return context;
}
