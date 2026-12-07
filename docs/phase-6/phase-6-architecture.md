# Phase 6 architecture

## Screens and API

The five screen routes are E-02 `/performance/programmes/1`, E-03 `/performance/programmes/2`, E-04 `/performance/programmes/3`, E-05 `/performance/programmes/3/categories`, and E-06 `/performance/programmes/4`. One React dashboard supports all four programme numbers; E-05 uses the Programme 3 dashboard with a category filter selected from URL state.

The `/api/v1/programmes` router reads persisted `AppPerformanceRecord` rows through Phase 5's authorised record selection and classification/aggregation service. Programme matching uses the programme text present in those rows. Categories come from stored record category values. No dashboard fixture tables or new migration were added. Exports use the selected date, origin, version and category context, and use the existing PDF helper or workbook generation.

## Limits

The current APP record model has no approved strategic objective/description registry, indicator owner, cumulative target, reporting-frequency registry or standalone reporting-approval status. The screens show this context as unavailable and don't invent it. Additive target/actual summaries remain grouped by unit through Phase 5's aggregator; achievement percentages are not summed. Trends compare persisted values by indicator, financial year, period, unit and method.

Current permission checks require the existing `performance:read` or `app.records.read` grants and recheck dataset authorisation. Export additionally requires `app.validation.export`. Dashboard view and export events are sent through the existing audit service. Source evidence reuses the Phase 5 evidence endpoint and its permission check.
