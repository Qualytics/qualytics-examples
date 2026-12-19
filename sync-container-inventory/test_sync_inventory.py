"""Offline API examples. Run with python3 -m unittest from this directory."""

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import sync_inventory as app


def datastore(number=7, platform="bigquery", **changes):
    return dict(
        {
            "id": number,
            "name": "Orders",
            "connection_id": 3,
            "type": platform,
            "store_type": "jdbc",
            "enrichment_only": False,
            "database": "demo-project",
            "schema": "sales",
            "jdbc_url": "sensitive",
            "parameters": {"key": "sensitive"},
        },
        **changes,
    )


def table(number, status, kind="table"):
    return {
        "id": number,
        "name": f"Orders/{number}",
        "container_type": "table",
        "table_type": kind,
        "status": status,
    }


def page(*rows, number=1, total=None):
    return {
        "page": number,
        "items": list(rows),
        "total": len(rows) if total is None else total,
    }


class InventoryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name) / "inventory.jsonl"
        self.output.write_text("previous")

    def export(self, sources=((7, ""),), export_only=False, with_fields=False):
        app.export(
            sources,
            self.output,
            export_only=export_only,
            timeout=60,
            with_fields=with_fields,
        )
        return [json.loads(line) for line in self.output.read_text().splitlines()]

    @patch.dict(
        os.environ, QUALYTICS_URL="https://demo.example/", QUALYTICS_API_TOKEN="private"
    )
    @patch("sync_inventory.time.sleep")
    @patch("sync_inventory.urlopen")
    def test_sync_then_paginate(self, urlopen, sleep):
        responses = [
            datastore(),
            {"id": 42},
            {"result": "queued"},
            {"result": "running", "status": {"containers_analyzed": 1}},
            {"result": "success"},
            page(table(1, "Available"), table(2, "Changed", "view"), total=4),
            page(table(3, "Inaccessible"), table(4, "Unloadable"), number=2, total=4),
        ]
        replies = [io.BytesIO(json.dumps(r).encode()) for r in responses]
        for reply in replies:
            reply.status = 200
        urlopen.side_effect = replies
        rows = self.export([(7, "sales prod")])
        calls = [call.args[0] for call in urlopen.call_args_list]
        self.assertEqual(
            [urlsplit(req.full_url).path for req in calls],
            ["/api/datastores/7", "/api/operations/run"]
            + ["/api/operations/42"] * 3
            + ["/api/containers"] * 2,
        )
        self.assertTrue(
            all(req.get_header("Authorization") == "Bearer private" for req in calls)
        )
        self.assertEqual(calls[1].get_method(), "POST")
        self.assertEqual(
            json.loads(calls[1].data),
            {
                "type": "sync",
                "datastore_id": 7,
                "include": ["table", "view"],
                "prune": False,
                "recreate": False,
                "collect_lineage": False,
            },
        )
        query = parse_qs(urlsplit(calls[-1].full_url).query)
        self.assertEqual(query["datastore"], ["7"])
        self.assertEqual(query["container_type"], ["table", "view"])
        self.assertEqual(query["page"], ["2"])
        self.assertEqual(
            [r["status"] for r in rows],
            ["Available", "Changed", "Inaccessible", "Unloadable"],
        )
        self.assertEqual(rows[1]["table_type"], "view")
        self.assertEqual(rows[1]["operation_id"], 42)
        self.assertEqual(
            rows[1]["uri"],
            "source:///bigquery/sales%20prod/demo-project/sales/Orders%2F2",
        )
        self.assertNotIn("sensitive", self.output.read_text())

    @patch("sync_inventory.request")
    def test_read_only_mapping_and_fields(self, request):
        field = {"id": 1, "name": "Order #", "container": {"id": 8}}
        request.side_effect = [
            datastore(7, "oracle"),
            datastore(8, "teradata"),
            page(table(8, "Available"), {"id": 9, "container_type": "computed_table"}),
            page(field, total=3),
            page(
                dict(field, id=2, computed_field={"id": 5}),
                dict(field, id=3, parent_field_id=1),
                number=2,
                total=3,
            ),
            page(table(10, "Unloadable")),
            page(),
        ]
        first, second = self.export(
            [(7, ""), (8, "")], export_only=True, with_fields=True
        )
        self.assertTrue(all("body" not in c.kwargs for c in request.call_args_list))
        self.assertIsNone(first["operation_id"])
        self.assertIsNone(first["catalog"])
        self.assertIsNone(second["catalog"])
        self.assertEqual(
            first["columns"],
            [
                {
                    "field_id": 1,
                    "column_name": "Order #",
                    "uri": "source:///oracle/3/sales/Orders%2F8/Order%20%23",
                }
            ],
        )
        self.assertEqual(second["columns"], [])

    @patch.dict(
        os.environ, QUALYTICS_URL="https://demo.example", QUALYTICS_API_TOKEN="private"
    )
    @patch("sync_inventory.request")
    def test_cli_preview(self, request):
        request.side_effect = [
            datastore(store_type="native", catalog="analytics"),
            page(table(8, "Available")),
        ]
        args = [
            "sync_inventory.py",
            "7=prod",
            "--export-only",
            "--output",
            str(self.output),
        ]
        with patch("sys.argv", args):
            app.main()
        row = json.loads(self.output.read_text())
        self.assertEqual(row["connection"], "prod")
        self.assertEqual(row["catalog"], "analytics")
        self.assertIsNone(row["operation_id"])

    @patch("sync_inventory.request")
    def test_error_after_first_datastore_keeps_previous_file(self, request):
        request.side_effect = [
            datastore(),
            datastore(8),
            {"id": 42},
            {"result": "success"},
            page(table(1, "Available")),
            {"id": 43},
            {"result": "success"},
            TimeoutError(),
        ]
        with self.assertRaises(TimeoutError):
            self.export([(7, ""), (8, "")])
        self.assertEqual(self.output.read_text(), "previous")

    @patch("sync_inventory.request")
    def test_preflight_before_any_sync(self, request):
        for invalid in [
            datastore(8, enrichment_only=True),
            datastore(8, store_type="dfs"),
        ]:
            request.side_effect = [datastore(), invalid]
            with self.assertRaises(ValueError):
                self.export([(7, ""), (8, "")])
        self.assertTrue(all("body" not in c.kwargs for c in request.call_args_list))

    @patch("sync_inventory.request")
    def test_unsuccessful_sync_preserves_snapshot(self, request):
        for result in ("failure", "aborted", "unknown"):
            request.side_effect = [datastore(), {"id": 42}, {"result": result}]
            with self.assertRaisesRegex(RuntimeError, result):
                self.export()
            self.assertEqual(self.output.read_text(), "previous")

    @patch("sync_inventory.time.monotonic", side_effect=[0, 61])
    @patch("sync_inventory.request", return_value={"id": 42})
    def test_timeout(self, request, clock):
        with self.assertRaises(TimeoutError):
            app.sync(7, 60)
        self.assertEqual(request.call_count, 1)

    @patch("sync_inventory.request")
    def test_bad_second_page_preserves_snapshot(self, request):
        row = table(1, "Available")
        request.side_effect = [
            datastore(),
            page(row, total=2),
            page(row, number=2, total=2),
        ]
        with self.assertRaisesRegex(RuntimeError, "Repeated"):
            self.export(export_only=True)
        self.assertEqual(self.output.read_text(), "previous")
