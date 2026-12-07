# E-20 Status rules and four-robot configuration

Route: `/performance/configuration/status-rules`.

The page displays saved versions, provisional status, thresholds, labels, colours and direction. A change creates a new draft version. Rule testing sends a separate numeric test input and does not mutate APP records. The workflow is Draft → Under review → Approved → Active; approval requires the existing `reports:approve` permission, while rule creation/update and activation require the existing `rulesets.create` or `rulesets.update` grants.

The four IDs and default labels follow the design-system register: Achieved, Below target, Nil achievement and Future target. Thresholds seeded by the migration are explicitly provisional. The available source design reference in this repository confirms labels and colours but does not provide approved threshold policy. No approval is fabricated by migration or seed.
