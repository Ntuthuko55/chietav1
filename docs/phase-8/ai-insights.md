# AI-assisted insights

No external AI provider is configured. The API reports `provider: deterministic` and `ai_provider_configured: false`. The fallback emits only a summary of stored target-risk classifications and includes the underlying current actual, annual target, estimate, method, sufficiency, financial year, origin and source record identifiers.

The interpretation explicitly states that records do not establish causation. The management consideration is a prompt to review source evidence and context, not an approved CHIETA decision. Insights are stored with their generation time and source IDs, then source visibility is rechecked before a read.

An optional provider is not required for core operation. If one is later approved, credentials must be server-only, requests should contain only the minimum permitted performance aggregates, and generated claims must remain traceable to the same stored facts. No API key or prompt is exposed in the frontend.
