import {
  BookOpen,
  CheckCircle2,
  CircleAlert,
  Code2,
  ExternalLink,
  Layers3,
  Link2,
  LoaderCircle,
  Monitor,
} from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { ApiError } from '../../api/client/http';
import { useHealth } from '../../api/hooks/useHealth';
import { Button } from '../../components/buttons';
import { Card } from '../../components/data-display';
import { environment } from '../../config/environment';

function BackendStatus() {
  const { t } = useTranslation();
  const { data, error, isFetching, isPending, refetch } = useHealth();
  const isChecking = isFetching || isPending;
  const traceId = error instanceof ApiError ? error.traceId : undefined;
  const isUnavailable = !isChecking && Boolean(error);

  return (
    <Card className="verification-card">
      <div className="verification-card-header">
        <h3>{t('backend')}</h3>
        <span className="verification-icon">
          <Link2 aria-hidden="true" size={18} />
        </span>
      </div>
      <div className="verification-live" aria-live="polite" aria-atomic="true">
        {isChecking ? (
          <p className="verification-state">
            <LoaderCircle className="verification-spinner" aria-hidden="true" size={16} />
            {t('backendChecking')}
          </p>
        ) : isUnavailable ? (
          <>
            <p className="verification-state verification-state--error">
              <CircleAlert aria-hidden="true" size={16} />
              {t('backendUnavailable')}
            </p>
            <p className="verification-detail">{t('backendOfflineMessage')}</p>
            {traceId && (
              <p className="verification-reference">{t('requestReference', { traceId })}</p>
            )}
          </>
        ) : (
          <>
            <p className="verification-state verification-state--success">
              <CheckCircle2 aria-hidden="true" size={16} />
              {t('backendConnected')}
            </p>
            <p className="verification-detail">
              {data?.service} <span aria-hidden="true">·</span>{' '}
              <span className="tabular-nums">v{data?.version}</span>
            </p>
          </>
        )}
      </div>
      {isUnavailable && (
        <Button variant="secondary" onClick={() => void refetch()}>
          {t('backendRetry')}
        </Button>
      )}
    </Card>
  );
}

function DeveloperTools() {
  const { t } = useTranslation();
  const tools = environment.developmentTools;
  if (!tools) return null;

  return (
    <section className="verification-section" aria-labelledby="tools-title">
      <h2 id="tools-title">{t('developerTools')}</h2>
      <div className="developer-tools">
        <Card className="developer-tool">
          <span className="verification-icon developer-tool-icon">
            <BookOpen size={20} aria-hidden="true" />
          </span>
          <div>
            <h3>{t('storybook')}</h3>
            <p>{t('storybookSummary')}</p>
            <a href={tools.storybook} target="_blank" rel="noreferrer">
              {t('storybookLink')} <ExternalLink size={13} aria-hidden="true" />
              <span className="sr-only"> ({t('opensNewTab')})</span>
            </a>
          </div>
        </Card>
        <Card className="developer-tool">
          <span className="verification-icon developer-tool-icon">
            <Code2 size={20} aria-hidden="true" />
          </span>
          <div>
            <h3>{t('apiDocumentation')}</h3>
            <p>{t('apiDocsSummary')}</p>
            <a href={tools.apiDocs} target="_blank" rel="noreferrer">
              {t('apiDocsLink')} <ExternalLink size={13} aria-hidden="true" />
              <span className="sr-only"> ({t('opensNewTab')})</span>
            </a>
          </div>
        </Card>
      </div>
    </section>
  );
}

export function DevelopmentHome() {
  const { t } = useTranslation();

  return (
    <div className="development-home">
      <header className="development-hero">
        <div className="development-hero-content">
          <p className="development-phase">{t('phase')}</p>
          <h1>{t('product')}</h1>
          <p className="development-summary">{t('summary')}</p>
        </div>
        <div className="development-hero-motif" aria-hidden="true">
          <span />
          <span />
          <span />
        </div>
      </header>
      <section className="verification-section" aria-labelledby="status-title">
        <h2 id="status-title">{t('systemStatus')}</h2>
        <div className="verification-grid">
          <Card className="verification-card">
            <div className="verification-card-header">
              <h3>{t('frontend')}</h3>
              <span className="verification-icon">
                <Monitor aria-hidden="true" size={18} />
              </span>
            </div>
            <p className="verification-state verification-state--success">
              <CheckCircle2 aria-hidden="true" size={16} />
              {t('frontendReady')}
            </p>
            <p className="verification-detail">
              {t('applicationVersion', { version: environment.version })}
            </p>
          </Card>
          <BackendStatus />
          <Card className="verification-card">
            <div className="verification-card-header">
              <h3>{t('designSystem')}</h3>
              <span className="verification-icon">
                <Layers3 aria-hidden="true" size={18} />
              </span>
            </div>
            <p className="verification-state verification-state--success">
              <CheckCircle2 aria-hidden="true" size={16} />
              {t('designSystemReady')}
            </p>
            <p className="verification-detail">{t('designSystemSummary')}</p>
          </Card>
        </div>
      </section>
      <DeveloperTools />
      <footer className="development-footer">
        <span>
          {t('product')} <span aria-hidden="true">·</span> v{environment.version}
        </span>
        <code>{environment.apiBase}</code>
      </footer>
    </div>
  );
}
