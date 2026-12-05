import { ArrowDownRight, ArrowUpRight, Check, Clock3, Minus, TriangleAlert, X } from 'lucide-react';
import type { HTMLAttributes, ReactNode } from 'react';
import { Icon } from '../../design/icons';
import type { RobotStatusValue } from '../../design/tokens';
import { classes } from '../classes';

export { DataTable } from './DataTable';

interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: 'neutral' | 'success' | 'warning' | 'error' | 'info' | 'ahead' | 'accent';
}

export function Badge({ tone = 'neutral', className, ...props }: BadgeProps) {
  return <span {...props} className={classes('ds-badge', className)} data-tone={tone} />;
}

const robotStatus = {
  achieved: { label: 'Achieved', icon: Check, tone: 'success' },
  'below-target': { label: 'Below target', icon: TriangleAlert, tone: 'warning' },
  'nil-achievement': { label: 'Nil achievement', icon: X, tone: 'error' },
  'future-target': { label: 'Future target', icon: Clock3, tone: 'info' },
} as const;

/** Displays a status supplied by the caller. */
export function RobotStatus({ status }: { status: RobotStatusValue }) {
  const { label, icon, tone } = robotStatus[status];
  return (
    <Badge tone={tone} className="ds-robot">
      <Icon icon={icon} size={14} />
      {label}
    </Badge>
  );
}

const flags = {
  ahead: { label: 'Ahead', tone: 'ahead' },
  'annual-met': { label: 'Annual met', tone: 'success' },
  'data-review-required': { label: 'Data review required', tone: 'error' },
  'not-assessed': { label: 'Not assessed', tone: 'neutral' },
} as const;

export function AnalyticalFlag({ flag }: { flag: keyof typeof flags }) {
  const { label, tone } = flags[flag];
  return <Badge tone={tone}>{label}</Badge>;
}

const sensitivity = {
  public: { label: 'Public', tone: 'success' },
  internal: { label: 'Internal', tone: 'info' },
  restricted: { label: 'Restricted', tone: 'accent' },
  'highly-restricted': { label: 'Highly restricted', tone: 'error' },
} as const;

/** Renders a classification assigned by the caller. Access rules belong to the API. */
export function SensitivityBadge({ level }: { level: keyof typeof sensitivity }) {
  const { label, tone } = sensitivity[level];
  return <Badge tone={tone}>{label}</Badge>;
}

export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div {...props} className={classes('ds-card', className)} />;
}

interface KpiTileProps {
  label: string;
  value?: ReactNode;
  context?: ReactNode;
  status?: RobotStatusValue;
  trend?: { direction: 'up' | 'down' | 'flat'; change: string; period: string };
  state?: 'ready' | 'loading' | 'error' | 'unavailable';
  href?: string;
  className?: string;
}

const trendIcons = { up: ArrowUpRight, down: ArrowDownRight, flat: Minus };
const trendLabels = { up: 'Up', down: 'Down', flat: 'Flat' };

/** One value and its unit, with a source or period supplied in context. */
export function KpiTile({
  label,
  value,
  context,
  status,
  trend,
  state = 'ready',
  href,
  className,
}: KpiTileProps) {
  const tone = status ? robotStatus[status].tone : undefined;
  const contents = (
    <>
      <span className="ds-kpi-heading">
        <span className="ds-kpi-label">{label}</span>
        {trend && state === 'ready' && (
          <span className="ds-kpi-trend" title={trend.period}>
            <Icon icon={trendIcons[trend.direction]} size={13} />
            <span className="ds-visually-hidden">{trendLabels[trend.direction]} </span>
            {trend.change}
            <span className="ds-visually-hidden"> compared with {trend.period}</span>
          </span>
        )}
      </span>
      {state === 'loading' ? (
        <span className="ds-skeleton ds-kpi-placeholder" aria-hidden="true" />
      ) : (
        <span className="ds-kpi-value">{state === 'ready' ? (value ?? '—') : '—'}</span>
      )}
      {state === 'error' && <span className="ds-field-error">Data review required</span>}
      {state === 'unavailable' && <span className="ds-kpi-context">Unavailable</span>}
      {state === 'loading' && (
        <span className="ds-visually-hidden" role="status">
          Loading {label}
        </span>
      )}
      {context && <span className="ds-kpi-context">{context}</span>}
    </>
  );
  const style = classes('ds-card ds-kpi', className);
  return href && state === 'ready' ? (
    <a className={style} href={href} data-tone={tone}>
      {contents}
    </a>
  ) : (
    <div className={style} data-tone={tone} data-state={state}>
      {contents}
    </div>
  );
}
