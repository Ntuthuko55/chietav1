# UAT test cases

These cases operationalize `uat-scenarios.md`. Replace placeholders with approved dataset IDs, test accounts and environment details. Do not store credentials in this document.

| Case | Preconditions | Steps | Expected result | Evidence / actual / status |
|---|---|---|---|---|
| UAT-01 | User account for target role | Sign in; complete MFA/onboarding; open protected route; sign out; retry route | Setup enforced; session revoked; retry denied | Pending execution |
| UAT-02 | Clean approved fixture; healthy scanner; uploader and owner accounts | Upload; select sheets; map required columns; set purpose/access; attach approved evidence; submit | Clean file can proceed; draft and review request persist; owner can find it | Pending execution |
| UAT-03 | Scanner test fixture or approved scanner test method | Upload test-detection fixture; retry scan while scanner unavailable | Infected file rejected; unavailable file remains quarantined; no bypass | Pending execution |
| UAT-04 | Pending owner request | Review as owner; approve or deny with rationale; inspect as uploader and unrelated user | Decision/history correct; unrelated user cannot view restricted source | Pending execution |
| UAT-05 | Approved APP fixture and permissioned users | Run validation; inspect finding evidence; assign/comment/resolve; download report | API and UI agree; source references and audit history persist | Pending execution |
| UAT-06 | Approved metric definitions and loaded period records | Compare dashboard values to independent approved calculation | Totals, filters, period context and missing values are correct | Pending execution |
| UAT-07 | Historical approved fixture | Create forecast and scenario; inspect assumptions, risks and export | Forecast provenance visible; actuals/targets unchanged | Pending execution |
| UAT-08 | Roles and lifecycle policy approved | Create intervention/action/plan; assign; transition; record decision/effectiveness | Only permitted transitions succeed; history/audit correct | Pending execution |
| UAT-09 | Supported rule and profile fixture | Create rule; execute; assign issue; resolve; inspect audit | Result uses supported profile fields and maintains provenance | Pending execution |
| UAT-10 | Monitoring and recovery services configured or explicitly absent | Inspect health/readiness; trigger safe test alert; inspect backup evidence | State reflects real provider; absent provider shown unavailable | Pending execution |
| UAT-11 | Restricted dataset and test accounts by role | Attempt read/write via UI and direct API as unauthorized roles | Server rejects access; no data leakage or unauthorized mutation | Pending execution |
| UAT-12 | Verified backup and isolated restore target | Restore backup; run DB integrity and application smoke checks; measure time | Approved RPO/RTO met; data consistent; evidence retained | Pending execution |
