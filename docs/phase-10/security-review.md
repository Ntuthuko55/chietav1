# Security review

New write endpoints use the established authenticated onboarded actor and CSRF dependency, validate Pydantic inputs, check granular server permissions, and audit changes. Dataset quality issues and versioned catalogue findings are filtered through the catalogue access check; unversioned upload findings are visible only to their uploader with upload permission. Connection secrets are represented only by an optional reference; credentials are not accepted or returned by these endpoints. Storage-health checks reuse the configured storage adapter with bounded S3 timeouts.

Dependency scans during this implementation pass reported zero npm vulnerabilities and no known vulnerabilities in the local Python environment after updating its bundled pip. These scans do not replace review of production lockfiles/images or recurring CI security checks.

This is a feature-level review, not a full security certification. CSP/static-asset integrity review, penetration testing, identity-provider setup, key rotation, formal data-classification approval, approved malware-scanner evidence and organisational security sign-off still require deployment-specific review.
