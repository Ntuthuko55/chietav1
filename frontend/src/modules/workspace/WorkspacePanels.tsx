import { ArrowUpRight, CheckCircle2, Clock3, FileText, FolderOpen, XCircle } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { DocumentFilter, DocumentPage, WorkspaceLink, WorkspacePerformance } from './types';
import './workspace.css';

export const documentFilters: Array<{ value: DocumentFilter; label: string }> = [
  { value: 'all', label: 'All documents' },
  { value: 'pending', label: 'Pending' },
  { value: 'approved', label: 'Approved' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'in_progress', label: 'In progress' },
  { value: 'other', label: 'Other' },
];
const statusLabels: Record<string, string> = {
  pending: 'Pending approval',
  approved: 'Approved',
  approved_with_conditions: 'Approved with conditions',
  rejected: 'Rejected',
  changes_requested: 'Changes requested',
  created: 'Upload started',
  uploading: 'Uploading',
  scanned: 'Ready to complete',
  profiled: 'Ready to submit',
  scan_unavailable: 'Awaiting scan',
  scan_failed: 'Scan failed',
  failed: 'Upload failed',
  expired_upload: 'Upload expired',
  not_submitted: 'Not submitted',
  expired: 'Expired',
  revoked: 'Revoked',
};
export function shortDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? 'Date unavailable'
    : new Intl.DateTimeFormat('en-ZA', {
        day: 'numeric',
        month: 'short',
        year: 'numeric',
        timeZone: 'Africa/Johannesburg',
      }).format(date);
}
export function DocumentStatus({ status }: { status: string }) {
  const tone = status.startsWith('approved')
    ? 'success'
    : ['rejected', 'scan_failed', 'failed'].includes(status)
      ? 'danger'
      : ['pending', 'scan_unavailable', 'changes_requested'].includes(status)
        ? 'warning'
        : 'neutral';
  const Icon = tone === 'success' ? CheckCircle2 : tone === 'danger' ? XCircle : Clock3;
  return (
    <span className={`home-status home-status--${tone}`}>
      <Icon size={13} aria-hidden="true" />
      {statusLabels[status] ?? status.replaceAll('_', ' ')}
    </span>
  );
}
export function DocumentList({ data }: { data: DocumentPage }) {
  if (!data.items.length)
    return (
      <div className="home-empty">
        <FolderOpen size={28} aria-hidden="true" />
        <strong>No matching documents</strong>
        <p>Uploads and review decisions available to your role will appear here.</p>
      </div>
    );
  return (
    <ul className="home-documents">
      {data.items.map((item) => (
        <li key={`${item.kind}-${item.id}`}>
          <span className="home-document-icon">
            <FileText size={20} aria-hidden="true" />
          </span>
          <div className="home-document-main">
            <Link className="home-document-title" to={item.route}>
              {item.name}
            </Link>
            <p>
              {item.version !== null ? `Version ${item.version} · ` : ''}
              {shortDate(item.uploaded_at)}
              {item.data_origin === 'SYNTHETIC' && <span className="home-origin">Synthetic</span>}
            </p>
            {item.name !== item.filename && <p className="home-filename">{item.filename}</p>}
            {item.kind === 'document' && <p>Data Owner: {item.owner}</p>}
          </div>
          <div className="home-document-actions">
            <DocumentStatus status={item.status} />
            <Link to={item.route} aria-label={`${item.action_label}: ${item.name}`}>
              {item.action_label}
              <ArrowUpRight size={13} aria-hidden="true" />
            </Link>
          </div>
        </li>
      ))}
    </ul>
  );
}
export function PerformanceCards({ data }: { data: WorkspacePerformance }) {
  const percent = data.valid_reported
    ? new Intl.NumberFormat('en-ZA', { maximumFractionDigits: 1 }).format(
        (data.meeting_target / data.valid_reported) * 100,
      ) + '%'
    : '—';
  const cards = [
    [
      'APP indicators',
      data.total_indicators.toLocaleString('en-ZA'),
      'In the selected reporting period',
      'brand',
    ],
    [
      'Meeting target',
      percent,
      `${data.meeting_target} of ${data.valid_reported} comparable indicators`,
      'success',
    ],
    [
      'Above target',
      data.ahead_of_schedule.toLocaleString('en-ZA'),
      'Achievement above 100%',
      'info',
    ],
    [
      'Data concerns',
      data.data_quality_concerns.toLocaleString('en-ZA'),
      'Indicators requiring review',
      'danger',
    ],
  ];
  return (
    <div className="home-metrics">
      {cards.map(([label, value, help, tone]) => (
        <article className={`home-metric home-metric--${tone}`} key={label}>
          <span>{label}</span>
          <strong>{value}</strong>
          <p>{help}</p>
        </article>
      ))}
    </div>
  );
}
const programmeLabels: Record<string, string> = {
  achieved: 'Achieved',
  'below-target': 'Below target',
  'nil-achievement': 'Nil achievement',
  'future-target': 'Future target',
  unclassified: 'Unclassified',
};
export function ProgrammeTable({
  data,
  query = '',
}: {
  data: WorkspacePerformance;
  query?: string;
}) {
  const programmes = data.programmes.filter((programme) => programme.total_indicators > 0);
  if (!programmes.length)
    return (
      <div className="home-empty">
        <FolderOpen size={28} aria-hidden="true" />
        <strong>No performance records for this period</strong>
        <p>Choose a reporting period with imported APP records above.</p>
      </div>
    );
  return (
    <div
      className="home-table-scroll"
      role="region"
      aria-label="Programme performance"
      tabIndex={0}
    >
      <table className="home-programmes">
        <thead>
          <tr>
            <th scope="col">Programme</th>
            <th scope="col">Indicators</th>
            <th scope="col">Meeting target</th>
            <th scope="col">Status</th>
          </tr>
        </thead>
        <tbody>
          {programmes.map((item) => {
            const params = new URLSearchParams(query);
            params.set('programme', item.programme);
            return (
              <tr key={item.programme}>
                <th scope="row">
                  <Link to={`/performance/scorecard?${params}`}>{item.programme}</Link>
                </th>
                <td>{item.total_indicators}</td>
                <td>
                  <span>
                    {item.meeting_target} / {item.valid_reported}
                  </span>
                  <progress
                    aria-label={`${item.programme}: meeting target out of comparable indicators`}
                    value={item.meeting_target}
                    max={item.valid_reported || 1}
                  />
                </td>
                <td>
                  <span
                    className={`home-programme-status home-programme-status--${item.performance_classification}`}
                  >
                    {programmeLabels[item.performance_classification] ?? 'Unclassified'}
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
export function RecentItems({ items }: { items: WorkspaceLink[] }) {
  return items.length ? (
    <div className="home-recent">
      {items.slice(0, 4).map((item) => (
        <Link to={item.route} key={item.id}>
          <span className="home-recent-top">
            <FileText size={18} aria-hidden="true" />
            <ArrowUpRight size={15} aria-hidden="true" />
          </span>
          <strong>{item.label}</strong>
          <small>{item.viewed_at ? `Viewed ${shortDate(item.viewed_at)}` : item.screen_id}</small>
        </Link>
      ))}
    </div>
  ) : (
    <p className="home-panel-note">
      Pages you visit will appear here so you can return to them quickly.
    </p>
  );
}
