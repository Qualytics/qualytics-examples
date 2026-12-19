# Sync tables and views and export their status

Use [sync_inventory.py](sync_inventory.py) to refresh the metadata for one or
more **existing** Qualytics source datastores and match their tables and views
to an external catalog. The script writes one JSON object per container to
`inventory.jsonl`. It uses only the Python 3 standard library.

## Try it on one datastore

Use a token with read access to the datastore, operations and containers.
Running Sync also requires the Sync grant. Find the datastore ID in the URL
when you open the datastore in Qualytics. Replace `123` below with that ID.

In Bash, set the instance URL without `/api` and enter the token at the prompt.
For scheduled runs, inject both variables from your environment or secret manager.

```bash
export QUALYTICS_URL=https://your-instance.qualytics.io
read -rsp 'Qualytics API token: ' QUALYTICS_API_TOKEN
echo
export QUALYTICS_API_TOKEN

# Preview the current Qualytics inventory without starting a Sync.
python3 sync_inventory.py 123 --export-only --output preview.jsonl

# Run Sync, wait for success and export the refreshed inventory.
python3 sync_inventory.py 123

# Sync two sources in sequence and include known columns and external connection aliases.
python3 sync_inventory.py 123=warehouse-prod 456=reporting-prod --with-fields
```

Only the listed IDs are in scope. The script checks each ID with
`GET /api/datastores/{id}` before starting any runs. An invalid ID,
a file datastore or an enrichment-only datastore stops the batch.

## API sequence

For each selected datastore, the script submits `POST /api/operations/run` once.

```json
{
  "type": "sync",
  "datastore_id": 123,
  "include": ["table", "view"],
  "prune": false,
  "recreate": false,
  "collect_lineage": false
}
```

This updates Qualytics metadata. It keeps missing containers for review,
leaves archived containers archived and skips lineage collection. Native
connectors determine their own discovery scope. The export always selects
physical tables and views.

The script polls `GET /api/operations/{id}` using the returned operation ID.
It waits through `queued` and `running` and proceeds only on `result: "success"`.
The operation's `status` object reports progress. The **container** `status`
below describes the asset.

It then reads every page of
`GET /api/containers?datastore=123&container_type=table&container_type=view&page=1&size=100&sort_id=asc`.
This captures unchanged containers too. Archived and computed containers are
outside the export. Both tables and views have `container_type: "table"`.
Use `table_type` to tell them apart.

| Container status | How to interpret the snapshot |
| --- | --- |
| Available | Qualytics could analyze the asset and saw no field changes. |
| Changed | The fields changed. Consider profiling again to refresh metadata and checks. |
| Inaccessible | The source listing omitted the asset. Check access and renames before treating it as deleted. |
| Unloadable | The listing included the asset, but analysis failed. Investigate permissions or format. |

See [Sync Operation](https://userguide.qualytics.io/operations/sync/sync/) for the full lifecycle.
Keep all statuses for reconciliation. For example, to select only the
successfully analyzed entries from the snapshot with `jq`, run

```bash
jq -c 'select(.status == "Available" or .status == "Changed")' inventory.jsonl
```

## Match assets by name

Here is one output record, formatted for readability.

```json
{
  "datastore_id": 123,
  "datastore_name": "Sales reporting",
  "connection_id": 17,
  "connection": "warehouse-prod",
  "platform": "bigquery",
  "catalog": "demo-project",
  "namespace": "sales",
  "operation_id": 801,
  "container_id": 42,
  "table_type": "view",
  "table_name": "open_orders",
  "status": "Changed",
  "uri": "source:///bigquery/warehouse-prod/demo-project/sales/open_orders"
}
```

| Source | Catalog | Namespace |
| --- | --- | --- |
| Oracle | `null` | Oracle schema |
| Teradata | `null` | Teradata database (Qualytics `schema`) |
| BigQuery | Project ID (Qualytics `database`) | Dataset ID |
| Other JDBC | `database` when present | `schema` when present |
| Native | `catalog` | `schema` when present |

`connection` defaults to the Qualytics connection ID as text. Supply
`ID=ALIAS` to use a stable external connection name across systems. Give
different source systems distinct aliases. Use a non-secret label, never a
connection string. The export omits credentials, JDBC URLs and connection parameters.

The example URI joins platform, connection, catalog, namespace and container
name in that order. It omits empty components, preserves case and percent-encodes
each component separately. Adapt `source()` and `asset_uri()` to your catalog's
rules. Keep the Qualytics IDs for lookups within the same instance.

`--with-fields` pages through `GET /api/fields` by datastore and adds a
`columns` array to each record. Each entry has `field_id`, `column_name` and a
URI ending in the encoded column name. Only active or masked top-level source
fields are included. These are the fields Qualytics currently knows. They can
be stale or empty, especially for inaccessible or unloadable containers.
The script runs no Profile or Scan operations.

## Operating notes

- A successful export replaces the destination file, even for an empty inventory.
  Keep the file private. It contains source object names.
- Errors stop the batch with a nonzero exit and leave the previous file in place.
  Completed Syncs remain in effect. The default wait is 1,800 seconds per run.
  Use `--timeout 3600` to allow an hour. A timeout does not cancel a run.
  Check the operation in Qualytics before resubmitting.
- `--export-only` sets `operation_id` to `null`. Use it to pull the latest inventory
  after a separately scheduled Sync has finished.
- Run `python3 -m unittest -v` in this directory for offline tests with synthetic data.
