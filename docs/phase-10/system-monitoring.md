# System monitoring

The administration health endpoint reports the API process status, current database connectivity check, actual configured local/S3-compatible storage reachability, worker heartbeat and malware-scanner reachability. Resource utilisation and infrastructure logs are not exposed because no metrics/log collection provider has been configured. The app emits structured JSON logs to stdout for collection by a deployment platform, but no such platform/provider is selected here.

The endpoint does not expose environment variables, database URLs or secrets.
