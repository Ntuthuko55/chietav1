import { useState } from 'react';
import { Button } from '../../components/buttons';
import { AuthorizedPerformanceOverview } from './PerformanceIntelligence';
import { PerformanceCsvVisualisations } from './PerformanceCsvVisualisations';
import {
  parsePerformanceCsv,
  performanceCsvLimits,
  readPerformanceCsvFile,
} from './performanceCsv';
import demoCsv from '../../../../data/synthetic/performance-dashboard-demo.csv?raw';
import './performance-intelligence.css';

type SourceMode = 'demo' | 'upload' | 'authorised';
const DEMO_ROWS = parsePerformanceCsv(demoCsv);

export function PerformanceDemoDashboard({
  initialMode = 'authorised',
}: {
  initialMode?: 'demo' | 'authorised';
}) {
  const [mode, setMode] = useState<SourceMode>(initialMode);
  const [uploadRows, setUploadRows] = useState<ReturnType<typeof parsePerformanceCsv> | null>(null);
  const [fileName, setFileName] = useState('');
  const [uploadError, setUploadError] = useState('');

  const rows = mode === 'upload' && uploadRows ? uploadRows : DEMO_ROWS;

  const handleFile = async (file?: File) => {
    setUploadError('');
    if (!file) return;
    if (file.size > performanceCsvLimits.maxBytes) {
      setUploadError('CSV files must be 5 MiB or smaller.');
      return;
    }
    try {
      const parsed = parsePerformanceCsv(await readPerformanceCsvFile(file));
      setUploadRows(parsed);
      setFileName(file.name);
      setMode('upload');
    } catch (error) {
      setUploadError(error instanceof Error ? error.message : 'The CSV could not be read.');
    }
  };

  const restoreDemo = () => {
    setMode('demo');
    setUploadError('');
  };

  if (mode === 'authorised')
    return (
      <div className="performance-intelligence">
        <div className="pi-source-controls">
          <Button variant="secondary" onClick={restoreDemo}>
            Explore demonstration data
          </Button>
        </div>
        <AuthorizedPerformanceOverview />
      </div>
    );

  const isDemo = mode === 'demo';
  return (
    <main className="performance-intelligence">
      <header className="pi-heading">
        <div>
          <p className="pi-eyebrow">E-01 · DB-25A</p>
          <h1>Organisational Performance Overview</h1>
          <p>Explore performance indicators, targets, actuals and period trends.</p>
        </div>
        <div className="pi-actions">
          <Button variant="secondary" onClick={restoreDemo}>
            Use demonstration data
          </Button>
          <Button variant="secondary" onClick={() => setMode('authorised')}>
            View authorised APP data
          </Button>
        </div>
      </header>

      <section className="pi-source-controls" aria-label="Dashboard data source">
        {isDemo ? (
          <div className="pi-banner" role="status">
            DEMONSTRATION DATA · SYNTHETIC EXAMPLE ONLY · NOT AUTHORISED CHIETA PERFORMANCE RECORDS
          </div>
        ) : (
          <div className="pi-banner" role="status">
            LOCAL CSV PREVIEW · NOT VALIDATED, UPLOADED OR SAVED TO APP RECORDS · {fileName}
          </div>
        )}
        <p>
          Upload a CSV to preview your own data in this browser. Files are not sent to the server.
          Ratios and comparisons are arithmetic examples only; the preview does not know each
          indicator&apos;s target direction or apply CHIETA classification rules.
        </p>
        <label className="pi-upload">
          Preview your own CSV
          <input
            type="file"
            accept=".csv,text/csv"
            onChange={(event) => void handleFile(event.currentTarget.files?.[0])}
          />
        </label>
        <small>
          Required numeric columns: period_target/target and period_actual/actual. APP CSVs may also
          include indicator_id, indicator_name, annual_target, financial_year and reporting_period.
          Programme and unit are optional. Maximum 5 MiB and 2,000 rows.
        </small>
        {uploadError && (
          <p className="pi-error" role="alert">
            {uploadError}
          </p>
        )}
      </section>
      <PerformanceCsvVisualisations key={mode === 'upload' ? fileName : 'demo'} rows={rows} />
    </main>
  );
}
