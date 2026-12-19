# Running operations

Follow the [client setup instructions](../../README.md) first. From the
`python-client-examples` directory, replace `123` with a source datastore ID
and run

```bash
python3 use-cases/operations/create_operations.py sync 123 --timeout 600
```

Sync discovers tables and views with pruning and recreation disabled.
You can also choose `profile` or `scan`. The command runs a single operation
on the selected datastore. For a subset of containers, use the
`container_names` examples in [run_operation.py](run_operation.py).

The script polls the operation's top-level `result` while it is `queued` or
`running`. The `status` object contains progress details. Only `success` exits
normally. A timeout stops polling without cancelling the operation. Check
the printed operation ID in Qualytics before submitting another run.
