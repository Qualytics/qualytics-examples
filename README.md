# Qualytics Examples

Start with the [API readiness check](api-readiness-check) to verify access to
your Qualytics instance. Then choose an example for the task you want to run.

| Example | What it does |
| --- | --- |
| [API readiness check](api-readiness-check) | Test connectivity and token access with four read-only calls in Python or curl. |
| [Sync and export a container inventory](sync-container-inventory) | Refresh source datastores and export table and view statuses, asset URIs and optional column names. Use `--export-only` for a read-only preview. |
| [Bulk Not Null checks](bulk-not-null-checks) | Create checks for columns in selected tables. |
| [Python requests](python-requests) | Explore individual calls for datastores, containers, operations and anomalies. |
| [Python client examples](python-client-examples) | Use the bundled generated client to call the API. |
| [Airflow medallion pipeline](airflow-medallion) | Run Qualytics scans during a multi-stage Snowflake load and handle anomalies. |

Some older examples use the former Catalog operation name. For the current
[Sync API](https://userguide.qualytics.io/operations/sync/sync/), see the
[standalone Python example](sync-container-inventory/sync_inventory.py).
