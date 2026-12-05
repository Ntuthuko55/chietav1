import type { CSSProperties, HTMLAttributes, ReactNode } from 'react';
import { classes } from '../classes';

export function ResponsiveGrid({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div {...props} className={classes('ds-grid', className)} />;
}

interface GridItemProps extends HTMLAttributes<HTMLDivElement> {
  mobile?: 1 | 2 | 3 | 4;
  tablet?: 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8;
  desktop?: 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12;
}

export function GridItem({
  mobile = 4,
  tablet = 8,
  desktop = 12,
  style,
  className,
  ...props
}: GridItemProps) {
  const spans = {
    '--span-mobile': mobile,
    '--span-tablet': tablet,
    '--span-desktop': desktop,
  } as CSSProperties;
  return (
    <div {...props} className={classes('ds-grid-item', className)} style={{ ...style, ...spans }} />
  );
}

interface TemplateProps {
  header: ReactNode;
  children: ReactNode;
}

function PageLayout({ header, children, variant }: TemplateProps & { variant: string }) {
  return (
    <div className={classes('ds-page-template', variant)}>
      <div className="ds-template-header">{header}</div>
      {children}
    </div>
  );
}

export function DashboardLayout({
  header,
  kpis,
  children,
  details,
}: TemplateProps & { kpis?: ReactNode; details?: ReactNode }) {
  return (
    <PageLayout header={header} variant="ds-dashboard-layout">
      {kpis && <div className="ds-template-kpis">{kpis}</div>}
      <div className="ds-template-panels">{children}</div>
      {details && <div>{details}</div>}
    </PageLayout>
  );
}

export function CatalogueLayout({
  header,
  filters,
  children,
  footer,
}: TemplateProps & { filters?: ReactNode; footer?: ReactNode }) {
  return (
    <PageLayout header={header} variant="ds-catalogue-layout">
      {filters && <div className="ds-template-toolbar">{filters}</div>}
      <div>{children}</div>
      {footer && <div>{footer}</div>}
    </PageLayout>
  );
}

export function DetailLayout({ header, tabs, children }: TemplateProps & { tabs?: ReactNode }) {
  return (
    <PageLayout header={header} variant="ds-detail-layout">
      {tabs && <div className="ds-template-toolbar">{tabs}</div>}
      <div>{children}</div>
    </PageLayout>
  );
}

export function WizardLayout({
  header,
  steps,
  children,
  help,
  footer,
}: TemplateProps & { steps: ReactNode; help?: ReactNode; footer?: ReactNode }) {
  return (
    <PageLayout header={header} variant="ds-wizard-layout">
      <div>{steps}</div>
      <div className={classes('ds-template-panes', !!help && 'ds-template-with-help')}>
        <div>{children}</div>
        {help && <aside>{help}</aside>}
      </div>
      {footer && <footer className="ds-template-toolbar">{footer}</footer>}
    </PageLayout>
  );
}

export function EditorLayout({
  header,
  left,
  children,
  right,
}: TemplateProps & { left: ReactNode; right: ReactNode }) {
  return (
    <PageLayout header={header} variant="ds-editor-layout">
      <div className="ds-template-panes">
        <div>{left}</div>
        <div>{children}</div>
        <div>{right}</div>
      </div>
    </PageLayout>
  );
}

export function WorkspaceLayout({
  header,
  children,
  secondary,
}: TemplateProps & { secondary: ReactNode }) {
  return (
    <PageLayout header={header} variant="ds-workspace-layout">
      <div className="ds-template-panes">
        <div>{children}</div>
        <div>{secondary}</div>
      </div>
    </PageLayout>
  );
}

export function FocusLayout({ aside, children }: { aside?: ReactNode; children: ReactNode }) {
  return (
    <div className={classes('ds-page-template ds-focus-layout', !!aside && 'ds-focus-split')}>
      {aside && <aside className="ds-focus-aside">{aside}</aside>}
      <div className="ds-focus-content">{children}</div>
    </div>
  );
}
