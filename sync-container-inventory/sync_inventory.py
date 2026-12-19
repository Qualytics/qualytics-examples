#!/usr/bin/env python3
"""Sync selected Qualytics source datastores and export table/view metadata as JSON Lines."""

import argparse
import json
import os
import sys
import tempfile
import time
from http.client import HTTPException
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen


def request(path, *, body=None, timeout=30, **params):
    base = os.environ["QUALYTICS_URL"].rstrip("/")
    url = f"{base}/api/{path}"
    if params:
        url += "?" + urlencode(params, doseq=True)
    req = Request(url, headers={"Accept": "application/json"})
    req.add_unredirected_header(
        "Authorization", "Bearer " + os.environ["QUALYTICS_API_TOKEN"]
    )
    if body is not None:
        req.data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    with urlopen(req, timeout=timeout) as response:
        if response.status == 204:
            raise RuntimeError(f"{path} returned no data")
        data = json.load(response)
        if not isinstance(data, dict):
            raise TypeError(f"Expected a JSON object from {path}")
        return data


def items(path, **filters):
    """Read every page and check for duplicate IDs and changes in the total."""
    seen = set()
    total = None
    page = 1
    while True:
        data = request(path, page=page, size=100, **filters)
        if total is None:
            total = data["total"]
        if data["page"] != page or data["total"] != total:
            raise RuntimeError(f"Inconsistent {path} page {page}")
        for item in data["items"]:
            if item["id"] in seen:
                raise RuntimeError(f"Repeated {path} ID {item['id']} on page {page}")
            seen.add(item["id"])
            yield item
        if len(seen) == total:
            return
        if not data["items"] or len(seen) > total:
            raise RuntimeError(f"Unexpected {path} count on page {page}")
        page += 1


def sync(datastore_id, timeout):
    operation = request(
        "operations/run",
        body={
            "type": "sync",
            "datastore_id": datastore_id,
            "include": ["table", "view"],
            "prune": False,
            "recreate": False,
            "collect_lineage": False,
        },
    )
    operation_id = operation["id"]
    print(f"Datastore {datastore_id}, Sync {operation_id}", file=sys.stderr)
    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(
                f"Timed out waiting for Sync {operation_id}. Check the run before retrying."
            )
        operation = request(f"operations/{operation_id}", timeout=min(30, remaining))
        result = operation["result"]
        if result == "success":
            return operation_id
        if result not in ("queued", "running"):
            raise RuntimeError(f"Sync {operation_id} ended with result {result!r}")
        time.sleep(min(5, max(0, deadline - time.monotonic())))


def source(datastore_id, alias):
    ds = request(f"datastores/{datastore_id}")
    if ds["enrichment_only"] or ds["store_type"] not in ("jdbc", "native"):
        raise ValueError(f"Datastore {datastore_id} must be a JDBC or native source")
    platform = ds["type"]
    # Oracle and Teradata use a single namespace. BigQuery uses project.dataset.
    catalog = ds.get("database") if ds["store_type"] == "jdbc" else ds["catalog"]
    if platform in ("oracle", "teradata"):
        catalog = None
    return {
        "datastore_id": ds["id"],
        "datastore_name": ds["name"],
        "connection_id": ds["connection_id"],
        "connection": alias or str(ds["connection_id"]),
        "platform": platform,
        "catalog": catalog,
        "namespace": ds.get("schema"),
    }


def asset_uri(src, name):
    """Replace this convention with your catalog's identifiers if needed."""
    parts = [src["platform"], src["connection"], src["catalog"], src["namespace"], name]
    return "source:///" + "/".join(quote(part, safe="") for part in parts if part)


def inventory(src, operation_id, with_fields):
    datastore_id = src["datastore_id"]
    rows = {}
    for container in items(
        "containers",
        datastore=datastore_id,
        container_type=["table", "view"],
        sort_id="asc",
    ):
        # Views also use container_type "table". table_type distinguishes them.
        if container["container_type"] != "table":
            continue
        name = container["name"]
        rows[container["id"]] = {
            **src,
            "operation_id": operation_id,
            "container_id": container["id"],
            "table_type": container["table_type"],
            "table_name": name,
            "status": container["status"],
            "uri": asset_uri(src, name),
        }
    if with_fields and rows:
        for row in rows.values():
            row["columns"] = []
        for field in items(
            "fields", datastore=datastore_id, status=["active", "masked"]
        ):
            row = rows.get(field["container"]["id"])
            if row is None or field.get("computed_field") is not None:
                continue
            if field.get("parent_field_id") is not None:
                continue
            if field.get("column_origin") in ("projected", "map_key"):
                continue
            row["columns"].append(
                {
                    "field_id": field["id"],
                    "column_name": field["name"],
                    "uri": row["uri"] + "/" + quote(field["name"], safe=""),
                }
            )
    return rows.values()


def export(sources, output, *, export_only, timeout, with_fields):
    # Verify all selected datastores and open a temporary file before starting any runs.
    if output.is_dir():
        raise ValueError(f"Choose a file inside {output}")
    selected = [source(ds_id, alias) for ds_id, alias in sources]
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        snapshot = Path(directory) / "inventory.jsonl"
        snapshot.touch(mode=0o600)
        with snapshot.open("w", encoding="utf-8") as stream:
            for src in selected:
                ds_id = src["datastore_id"]
                operation_id = None if export_only else sync(ds_id, timeout)
                rows = inventory(src, operation_id, with_fields)
                for row in rows:
                    print(json.dumps(row, ensure_ascii=False), file=stream)
                print(
                    f"Datastore {ds_id}, {len(rows)} tables and views", file=sys.stderr
                )
        snapshot.replace(output)


def parse_source(value):
    number, separator, alias = value.partition("=")
    if not number.isdecimal() or int(number) <= 0 or (separator and not alias.strip()):
        raise argparse.ArgumentTypeError(
            "Use a positive datastore ID, optionally followed by =connection-alias"
        )
    return int(number), alias


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "sources",
        nargs="+",
        metavar="ID[=ALIAS]",
        type=parse_source,
        help="datastore ID with optional external connection alias",
    )
    parser.add_argument(
        "--export-only",
        action="store_true",
        help="read existing metadata without running Sync",
    )
    parser.add_argument(
        "--with-fields", action="store_true", help="include known source columns"
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=1800,
        help="seconds to wait per Sync (default 1800)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("inventory.jsonl"),
        help="snapshot to replace on success",
    )
    args = parser.parse_args()
    if len(dict(args.sources)) != len(args.sources) or args.timeout <= 0:
        parser.error("Supply each datastore ID once and use a positive timeout")
    base = urlsplit(os.getenv("QUALYTICS_URL", ""))
    if (
        base.scheme != "https"
        or not base.hostname
        or base.path.rstrip("/")
        or base.query
        or base.fragment
        or base.username
    ):
        parser.error("Set QUALYTICS_URL to the HTTPS instance URL without /api")
    if not os.getenv("QUALYTICS_API_TOKEN"):
        parser.error("Set QUALYTICS_API_TOKEN")
    try:
        export(**vars(args))
    except (
        OSError,
        HTTPException,
        RuntimeError,
        KeyError,
        TypeError,
        ValueError,
    ) as exc:
        sys.exit(f"Export failed ({exc}). Snapshot unchanged.")
    print(f"Wrote {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
