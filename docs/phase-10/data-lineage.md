# Data lineage

The API reuses catalogue `DatasetLineageNode` records and dataset-version relationships. `GET /api/v1/governance/data-lineage/dataset/{id}` uses the catalogue's dataset visibility check before returning lineage. The screen accepts an authorised dataset UUID.

Only recorded nodes are shown. Transformations, calculations, forecasts, reports and interventions are listed as unrecorded stages where the existing modules have no lineage edge for that operation. No lineage edge is inferred from names or timestamps.
