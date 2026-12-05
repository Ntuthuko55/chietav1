# Validation exceptions

An authorised reviewer can request an exception with a meaningful rationale. Only the dataset's assigned Data Owner or active delegate with the required role/permission can accept or reject it. The system retains requester, decision maker, rationale, status, timestamps and finding history. Acceptance changes the finding state; it does not rewrite the source or remove the finding from the historical run.

Accepted exceptions keep readiness at `REVIEW_REQUIRED` so an approver does not silently convert an exception into clean data. Exceptions are scoped to the finding/run and are not copied to a later period. Attachments/supporting evidence and formal reporting restrictions require further implementation.

All use in this environment is synthetic development workflow testing. It is not an official CHIETA approval.
