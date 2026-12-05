import { useEffect, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { identityRequest } from '../../api/client/identity';
import { catalogueRequest } from '../../api/client/catalogue';
import {
  performanceRequest,
  type PerformanceDataset,
  type PerformanceDatasetVersion,
} from '../../api/client/performance';
import { useIdentity } from '../../app/providers/IdentityProvider';
import { Button } from '../../components/buttons';
import './validation-rules.css';

interface PermissionSet {
  permissions: string[];
}

interface ValidationRule {
  rule_id: string;
  name: string;
  description: string;
  dimension: string;
  severity: 'INFO' | 'WARNING' | 'CRITICAL';
  scope: string;
  applicable_fields: string[];
  evaluator_type: string;
  parameters: Record<string, unknown>;
  tolerance: string;
  enabled: boolean;
  publication_blocking: boolean;
}

interface ValidationRuleSet {
  id: string;
  code: string;
  name: string;
  description: string;
  applicable_dataset_type: string;
  version: number;
  status: 'draft' | 'active' | 'retired';
  last_executed_at?: string | null;
  last_run_results: Array<{ rule_id: string; status: string; finding_count: number }>;
  rules: ValidationRule[];
}

interface RulePreview {
  preview: boolean;
  rule_set_name: string;
  rule_set_version: number;
  summary: {
    indicator_count: number;
    finding_count: number;
    readiness: string;
    rules_passed: number;
    rules_total: number;
    rules_disabled: number;
    rules_not_applicable: number;
  };
  rule_results: Array<{ rule_id: string; status: string; finding_count: number }>;
  findings: Array<{
    rule_id: string;
    discrepancy_id: string;
    severity: string;
    description: string;
  }>;
}

const path = (value: string) => encodeURIComponent(value);

export function ValidationRulesPage() {
  const queryClient = useQueryClient();
  const { session } = useIdentity();
  const [selectedId, setSelectedId] = useState('');
  const [ruleSetName, setRuleSetName] = useState('');
  const [ruleSetDescription, setRuleSetDescription] = useState('');
  const [editingRules, setEditingRules] = useState<ValidationRule[]>([]);
  const [datasetId, setDatasetId] = useState('');
  const [versionId, setVersionId] = useState('');
  const [message, setMessage] = useState('');

  const permissions = useQuery({
    queryKey: ['permissions'],
    queryFn: () => identityRequest<PermissionSet>('/me/permissions'),
  });
  const allowed = permissions.data?.permissions ?? [];
  const mayRead = allowed.includes('rulesets.read');
  const mayCreate = allowed.includes('rulesets.create');
  const mayActivate = allowed.includes('rulesets.update');
  const mayTest = allowed.includes('rulesets.test');
  const ruleSets = useQuery({
    queryKey: ['app-validation-rule-sets'],
    queryFn: () => performanceRequest<ValidationRuleSet[]>('/rule-sets'),
    enabled: mayRead,
  });
  const activeSet = ruleSets.data?.find((ruleSet) => ruleSet.status === 'active');
  const selectedSet = ruleSets.data?.find((ruleSet) => ruleSet.id === selectedId) ?? activeSet;
  const datasets = useQuery({
    queryKey: ['performance-authorised-datasets'],
    queryFn: () => performanceRequest<PerformanceDataset[]>('/datasets'),
    enabled: mayTest,
  });
  const versions = useQuery({
    queryKey: ['app-rule-test-versions', datasetId],
    queryFn: () =>
      catalogueRequest<PerformanceDatasetVersion[]>(`/datasets/${path(datasetId)}/versions`),
    enabled: mayTest && Boolean(datasetId),
  });

  useEffect(() => {
    if (!selectedId && activeSet) setSelectedId(activeSet.id);
  }, [activeSet, selectedId]);
  useEffect(() => {
    if (!selectedSet) return;
    setRuleSetName(selectedSet.name);
    setRuleSetDescription(selectedSet.description);
    setEditingRules(selectedSet.rules.map((rule) => ({ ...rule })));
  }, [selectedSet]);

  const updateRule = (ruleId: string, changes: Partial<ValidationRule>) => {
    setEditingRules((rules) =>
      rules.map((rule) => (rule.rule_id === ruleId ? { ...rule, ...changes } : rule)),
    );
  };

  const saveVersion = useMutation({
    mutationFn: () => {
      if (!selectedSet) throw new Error('Select a rule-set version first.');
      return performanceRequest<ValidationRuleSet>(`/rule-sets/${path(selectedSet.id)}/versions`, {
        method: 'POST',
        csrfToken: session?.csrf_token,
        body: {
          name: ruleSetName,
          description: ruleSetDescription,
          rules: editingRules.map(
            ({
              rule_id,
              name,
              description,
              enabled,
              severity,
              dimension,
              tolerance,
              publication_blocking,
            }) => ({
              rule_id,
              name,
              description,
              enabled,
              severity,
              dimension,
              tolerance,
              publication_blocking,
            }),
          ),
        },
      });
    },
    onSuccess: async (created) => {
      queryClient.setQueryData<ValidationRuleSet[]>(['app-validation-rule-sets'], (current) =>
        [created, ...(current ?? []).filter((item) => item.id !== created.id)].sort(
          (left, right) => right.version - left.version,
        ),
      );
      setSelectedId(created.id);
      setMessage(`Draft version ${created.version} saved. Test it before activation.`);
      await queryClient.invalidateQueries({ queryKey: ['app-validation-rule-sets'] });
    },
    onError: (error) =>
      setMessage(error instanceof Error ? error.message : 'The draft could not be saved.'),
  });
  const activateVersion = useMutation({
    mutationFn: () => {
      if (!selectedSet) throw new Error('Select a draft version first.');
      return performanceRequest<ValidationRuleSet>(`/rule-sets/${path(selectedSet.id)}/activate`, {
        method: 'POST',
        csrfToken: session?.csrf_token,
      });
    },
    onSuccess: async (activated) => {
      setMessage(`Version ${activated.version} is now active for new validation runs.`);
      await queryClient.invalidateQueries({ queryKey: ['app-validation-rule-sets'] });
    },
    onError: (error) =>
      setMessage(error instanceof Error ? error.message : 'The version could not be activated.'),
  });
  const testRules = useMutation({
    mutationFn: () => {
      if (!selectedSet || !versionId)
        throw new Error('Select a saved rule set and workbook version.');
      return performanceRequest<RulePreview>(`/dataset-versions/${path(versionId)}/validate`, {
        method: 'POST',
        csrfToken: session?.csrf_token,
        body: { dry_run: true, rule_set_id: selectedSet.id },
      });
    },
    onError: (error) =>
      setMessage(error instanceof Error ? error.message : 'The rule test could not be completed.'),
  });

  const availableVersions = useMemo(
    () =>
      versions.data?.filter((version) =>
        ['xlsx', 'xlsm'].includes(version.file_format.toLowerCase()),
      ) ?? [],
    [versions.data],
  );

  if (permissions.isPending || ruleSets.isPending) {
    return (
      <main className="app-validation-page">
        <p role="status">Loading APP validation rules…</p>
      </main>
    );
  }
  if (!mayRead) {
    return (
      <main className="app-validation-page">
        <section className="app-access-card">
          <h1>Validation rules are unavailable</h1>
          <p>Your role does not include access to APP rule sets.</p>
        </section>
      </main>
    );
  }

  return (
    <main className="app-validation-page validation-rules-page">
      <header className="app-page-heading">
        <div>
          <p className="app-eyebrow">C-02 · APP-QPR</p>
          <h1>Validation rules</h1>
          <p>
            Review versioned APP checks, make a draft, test it against an authorised workbook and
            activate it for future runs.
          </p>
        </div>
      </header>

      {ruleSets.isError && <p role="alert">{ruleSets.error.message}</p>}
      {message && (
        <p className="app-toast" role="status">
          {message}
        </p>
      )}
      {!ruleSets.data?.length && (
        <section className="app-access-card">
          <h2>No rule set is available</h2>
          <p>The APP-QPR baseline must be installed by the Phase 4 database migration.</p>
        </section>
      )}

      {selectedSet && (
        <>
          <section className="app-source-panel" aria-labelledby="rule-set-title">
            <div className="app-section-heading">
              <div>
                <p className="app-eyebrow">Version history</p>
                <h2 id="rule-set-title">
                  {selectedSet.name} · v{selectedSet.version}
                </h2>
                <p>
                  Dataset type: {selectedSet.applicable_dataset_type} · Last execution:{' '}
                  {selectedSet.last_executed_at
                    ? new Intl.DateTimeFormat('en-ZA', {
                        dateStyle: 'medium',
                        timeStyle: 'short',
                      }).format(new Date(selectedSet.last_executed_at))
                    : 'No saved execution'}
                </p>
              </div>
              <label className="app-field">
                <span>Version</span>
                <select
                  value={selectedSet.id}
                  onChange={(event) => setSelectedId(event.currentTarget.value)}
                >
                  {ruleSets.data?.map((item) => (
                    <option key={item.id} value={item.id}>
                      v{item.version} · {item.status}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <div className="app-rule-set-fields">
              <label className="app-field">
                <span>Rule-set name</span>
                <input
                  value={ruleSetName}
                  maxLength={180}
                  disabled={!mayCreate}
                  onChange={(event) => setRuleSetName(event.currentTarget.value)}
                />
              </label>
              <label className="app-field">
                <span>Description</span>
                <textarea
                  value={ruleSetDescription}
                  maxLength={4000}
                  rows={2}
                  disabled={!mayCreate}
                  onChange={(event) => setRuleSetDescription(event.currentTarget.value)}
                />
              </label>
            </div>
            <p className="app-muted">
              Saving creates a new immutable draft version. Existing validation runs retain the
              exact rule snapshot they used.
            </p>
          </section>

          <section className="app-summary-grid" aria-label="Rule set summary">
            <article>
              <span>Total rules</span>
              <strong>{selectedSet.rules.length}</strong>
            </article>
            <article>
              <span>Enabled</span>
              <strong>{selectedSet.rules.filter((rule) => rule.enabled).length}</strong>
            </article>
            <article>
              <span>Disabled</span>
              <strong>{selectedSet.rules.filter((rule) => !rule.enabled).length}</strong>
            </article>
            <article>
              <span>Rules passed</span>
              <strong>
                {selectedSet.last_run_results.filter((result) => result.status === 'passed').length}
              </strong>
            </article>
            <article>
              <span>Rules failed</span>
              <strong>
                {selectedSet.last_run_results.filter((result) => result.status === 'failed').length}
              </strong>
            </article>
          </section>

          <section className="app-results-section" aria-labelledby="rule-editor-title">
            <div className="app-section-heading">
              <div>
                <p className="app-eyebrow">Rule editor</p>
                <h2 id="rule-editor-title">Eight supported APP checks</h2>
              </div>
            </div>
            <div className="app-rule-list">
              {editingRules.map((rule) => {
                const isMandatory = ['R-01', 'R-02'].includes(rule.rule_id);
                return (
                  <article className="app-rule-card" key={rule.rule_id}>
                    <div className="app-rule-heading">
                      <div>
                        <span className="app-rule-code">{rule.rule_id}</span>
                        <p className="app-muted">{rule.description}</p>
                        <small>
                          Scope: {rule.scope.replaceAll('_', ' ').toLowerCase()} · Fields:{' '}
                          {rule.applicable_fields.join(', ')} · Evaluator: {rule.evaluator_type} ·
                          Last result:{' '}
                          {selectedSet.last_run_results
                            .find((result) => result.rule_id === rule.rule_id)
                            ?.status.replaceAll('_', ' ') ?? 'Not run'}{' '}
                          (
                          {selectedSet.last_run_results.find(
                            (result) => result.rule_id === rule.rule_id,
                          )?.finding_count ?? 0}{' '}
                          findings)
                        </small>
                        <details>
                          <summary>Rule parameters</summary>
                          <pre>{JSON.stringify(rule.parameters, null, 2)}</pre>
                        </details>
                      </div>
                      <label className="app-checkbox">
                        <input
                          type="checkbox"
                          checked={rule.enabled}
                          disabled={!mayCreate || isMandatory}
                          onChange={(event) =>
                            updateRule(rule.rule_id, { enabled: event.currentTarget.checked })
                          }
                        />
                        <span>Enabled</span>
                      </label>
                    </div>
                    <div className="app-rule-controls">
                      <label className="app-field">
                        <span>Name</span>
                        <input
                          value={rule.name}
                          maxLength={180}
                          disabled={!mayCreate}
                          onChange={(event) =>
                            updateRule(rule.rule_id, { name: event.currentTarget.value })
                          }
                        />
                      </label>
                      <label className="app-field">
                        <span>Severity</span>
                        <select
                          value={rule.severity}
                          disabled={!mayCreate || isMandatory}
                          onChange={(event) =>
                            updateRule(rule.rule_id, {
                              severity: event.currentTarget.value as ValidationRule['severity'],
                            })
                          }
                        >
                          <option value="INFO">Info</option>
                          <option value="WARNING">Warning</option>
                          <option value="CRITICAL">Critical</option>
                        </select>
                      </label>
                      <label className="app-field">
                        <span>Dimension</span>
                        <select
                          value={rule.dimension}
                          disabled={!mayCreate}
                          onChange={(event) =>
                            updateRule(rule.rule_id, { dimension: event.currentTarget.value })
                          }
                        >
                          <option value="validity">Validity</option>
                          <option value="consistency">Consistency</option>
                          <option value="uniqueness">Uniqueness</option>
                          <option value="completeness">Completeness</option>
                          <option value="timeliness">Timeliness</option>
                        </select>
                      </label>
                      <label className="app-field">
                        <span>Numeric tolerance</span>
                        <input
                          type="number"
                          min="0"
                          step="0.0001"
                          value={rule.tolerance}
                          disabled={!mayCreate || isMandatory}
                          onChange={(event) =>
                            updateRule(rule.rule_id, { tolerance: event.currentTarget.value })
                          }
                        />
                      </label>
                      <label className="app-checkbox">
                        <input
                          type="checkbox"
                          checked={rule.publication_blocking}
                          disabled={!mayCreate || isMandatory}
                          onChange={(event) =>
                            updateRule(rule.rule_id, {
                              publication_blocking: event.currentTarget.checked,
                            })
                          }
                        />
                        <span>Blocks publication when critical</span>
                      </label>
                    </div>
                  </article>
                );
              })}
            </div>
            <p className="app-muted">
              Formula and numeric integrity checks (R-01 and R-02) stay enabled, critical and
              publication-blocking.
            </p>
            <div className="app-action-row">
              {mayCreate && (
                <Button
                  type="button"
                  onClick={() => saveVersion.mutate()}
                  disabled={
                    saveVersion.isPending || !ruleSetName.trim() || !ruleSetDescription.trim()
                  }
                >
                  {saveVersion.isPending ? 'Saving draft…' : 'Save as new draft version'}
                </Button>
              )}
              {mayActivate && selectedSet.status === 'draft' && (
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => activateVersion.mutate()}
                  disabled={activateVersion.isPending}
                >
                  {activateVersion.isPending ? 'Activating…' : 'Activate this version'}
                </Button>
              )}
            </div>
          </section>

          {mayTest && (
            <section className="app-source-panel" aria-labelledby="rule-test-title">
              <div className="app-section-heading">
                <div>
                  <p className="app-eyebrow">Dry run</p>
                  <h2 id="rule-test-title">Test against an authorised workbook</h2>
                  <p>No validation run, finding or catalogue status is saved by this test.</p>
                </div>
              </div>
              <div className="app-rule-test-controls">
                <label className="app-field">
                  <span>APP dataset</span>
                  <select
                    value={datasetId}
                    onChange={(event) => {
                      setDatasetId(event.currentTarget.value);
                      setVersionId('');
                    }}
                  >
                    <option value="">Select an authorised dataset</option>
                    {datasets.data?.map((dataset: PerformanceDataset) => (
                      <option key={dataset.id} value={dataset.id}>
                        {dataset.name} · {dataset.sensitivity}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="app-field">
                  <span>Workbook version</span>
                  <select
                    value={versionId}
                    disabled={!datasetId || !availableVersions.length}
                    onChange={(event) => setVersionId(event.currentTarget.value)}
                  >
                    <option value="">Select a workbook version</option>
                    {availableVersions.map((version: PerformanceDatasetVersion) => (
                      <option key={version.id} value={version.id}>
                        v{version.version_number} · {version.original_filename}
                      </option>
                    ))}
                  </select>
                </label>
                <Button
                  type="button"
                  onClick={() => testRules.mutate()}
                  disabled={!versionId || testRules.isPending}
                >
                  {testRules.isPending ? 'Testing rules…' : 'Test selected version'}
                </Button>
              </div>
              <p className="app-muted">
                Narrative and register sources are not included in this dry run. Rules that need
                them will report as not applicable.
              </p>
              {testRules.isError && <p role="alert">{testRules.error.message}</p>}
              {testRules.data && (
                <div className="app-rule-test-result" aria-live="polite">
                  <h3>
                    Preview · {testRules.data.rule_set_name} v{testRules.data.rule_set_version}
                  </h3>
                  <p>
                    {testRules.data.summary.finding_count} finding(s) ·{' '}
                    {testRules.data.summary.rules_passed} of {testRules.data.summary.rules_total}{' '}
                    applicable rules passed ·{' '}
                    {testRules.data.summary.readiness.replaceAll('_', ' ')}
                  </p>
                  <ul>
                    {testRules.data.rule_results.map((result) => (
                      <li key={result.rule_id}>
                        <strong>{result.rule_id}</strong>: {result.status.replaceAll('_', ' ')} (
                        {result.finding_count} finding(s))
                      </li>
                    ))}
                  </ul>
                  {testRules.data.findings.length > 0 && (
                    <ul>
                      {testRules.data.findings.slice(0, 20).map((finding, index) => (
                        <li key={`${finding.rule_id}-${finding.discrepancy_id}-${index}`}>
                          <strong>
                            {finding.rule_id} · {finding.severity}
                          </strong>{' '}
                          — {finding.description}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </section>
          )}
        </>
      )}
    </main>
  );
}
