"""Install python-client-examples/requirements.txt and run python -m unittest discover -s tests."""

import io
import json
import os
import sys
import unittest
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import requests
from urllib3 import HTTPResponse

ROOT = Path(__file__).resolve().parents[1]
with (
    patch.object(
        sys,
        "path",
        [
            str(ROOT / "python-requests"),
            str(ROOT / "bulk-not-null-checks"),
            str(ROOT / "airflow-medallion/qualytics/scan_functions"),
            str(ROOT / "python-client-examples/use-cases/operations"),
            *sys.path,
        ],
    ),
    patch.dict(
        os.environ, API_BASE_URL="https://demo.invalid", PERSONAL_ACCESS_TOKEN="test"
    ),
):
    import bulk_not_null_checks as bulk
    import create_operations
    import operations
    import run_operation as client
    import scan_data


def response(data, status=200):
    reply = requests.Response()
    reply.status_code = status
    reply._content = json.dumps(data).encode()
    return reply


def page(*rows, number=1, total=None):
    return response(
        {"page": number, "items": rows, "total": len(rows) if total is None else total}
    )


class ExampleTests(unittest.TestCase):
    def setUp(self):
        # Keep demo output out of the test log and intercept every requests call.
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(redirect_stdout(io.StringIO()))
        self.http = stack.enter_context(patch("requests.sessions.Session.request"))


class OperationTests(ExampleTests):
    def test_sync_and_poll(self):
        self.http.side_effect = [
            response({"id": 42}),
            response({"result": "queued"}),
            response({"result": "running", "status": {"finished": True}}),
            response({"result": "success", "status": {}}),
        ]
        operation = operations.run_sync_operation(7)
        final = operations.wait_for_operation(operation["id"], poll_interval=0)
        self.assertEqual(final["result"], "success")
        post, *polls = self.http.call_args_list
        self.assertEqual(
            post.kwargs["json"],
            {
                "type": "sync",
                "datastore_id": 7,
                "include": ["table", "view"],
                "prune": False,
                "recreate": False,
                "collect_lineage": False,
            },
        )
        self.assertTrue(all(c.kwargs["url"].endswith("/operations/42") for c in polls))

    def test_requests_failure_and_abort(self):
        for result in ("failure", "aborted", "unknown", None):
            with self.subTest(result=result):
                self.http.return_value = response(
                    {"result": result, "status": {"result": "success"}}
                )
                with self.assertRaisesRegex(RuntimeError, "42"):
                    operations.wait_for_operation(42)

    def test_profile_and_scan_target_named_containers(self):
        self.http.return_value = response({"id": 42})
        for start in (operations.run_profile_operation, operations.run_scan_operation):
            start(7, container_names=["orders"])
            body = self.http.call_args.kwargs["json"]
            self.assertEqual(body["container_names"], ["orders"])

    def test_recent_operations_query(self):
        self.http.return_value = page()
        operations.get_recent_operations(7, "sync", limit=3)
        self.assertEqual(
            self.http.call_args.kwargs["params"],
            {
                "operation_type": "sync",
                "size": 3,
                "datastore": 7,
                "sort_created": "desc",
            },
        )

    @patch("sys.argv", ["create_operations.py", "sync", "7"])
    @patch("time.sleep")
    def test_client_cli_with_real_serialization(self, sleep):
        # Mock only the transport. Exercise the bundled client's auth and JSON handling.
        pool = client.api_instance.api_client.rest_client.pool_manager
        with patch.object(pool, "request") as send:
            send.side_effect = [
                HTTPResponse(status=200, body=json.dumps(data).encode())
                for data in [{"id": 42}, {"result": "running"}, {"result": "success"}]
            ]
            create_operations.main()
        post, first, last = send.call_args_list
        self.assertEqual(post.args, ("POST", "https://demo.invalid/api/operations/run"))
        self.assertEqual(post.kwargs["headers"]["Authorization"], "Bearer test")
        body = json.loads(post.kwargs["body"])
        self.assertEqual(body["type"], "sync")
        self.assertEqual(body["datastore_id"], 7)
        self.assertFalse(body["prune"])
        self.assertEqual(first.args, ("GET", "https://demo.invalid/api/operations/42"))
        self.assertEqual(last.args, first.args)

    def test_client_profile_and_scan_payloads(self):
        pool = client.api_instance.api_client.rest_client.pool_manager
        for start, expected in (
            (client.run_scan_operation_example, {"type": "scan", "incremental": True}),
            (client.run_profile_operation_example, {"type": "profile"}),
        ):
            with patch.object(pool, "request") as send:
                send.return_value = HTTPResponse(status=200, body=b'{"id": 42}')
                start(7, container_names=["orders"])
                self.assertEqual(
                    json.loads(send.call_args.kwargs["body"]),
                    dict(expected, datastore_id=7, container_names=["orders"]),
                )

    def test_client_failure_and_abort(self):
        for operation in ({"result": "failure"}, SimpleNamespace(result="aborted")):
            with (
                patch.object(
                    client.api_instance, "get_operation", return_value=operation
                ),
                self.assertRaisesRegex(RuntimeError, "42"),
            ):
                client.wait_for_operation_example(42)

    def test_timeout_before_poll(self):
        for wait in (operations.wait_for_operation, client.wait_for_operation_example):
            with self.assertRaises(TimeoutError):
                wait(42, timeout=0)
        self.http.assert_not_called()


class BulkTests(ExampleTests):
    @patch.object(bulk, "TABLE_NAMES", ["orders", "customers"])
    @patch.object(bulk, "TAG_NAME", None)
    @patch.object(bulk, "MAX_CHECKS", 2)
    def test_later_table_and_field_pages_and_global_limit(self):
        self.http.side_effect = [
            page({"id": 1, "name": "skip"}, total=3),
            page(
                {"id": 2, "name": "ORDERS"},
                {"id": 3, "name": "CUSTOMERS"},
                number=2,
                total=3,
            ),
            page({"id": 11, "name": "id"}, total=2),
            page({"id": 12, "name": "date"}, number=2, total=2),
            page({"id": 13, "name": "email"}, {"id": 14, "name": "phone"}),
            response({"detail": "existing"}, 409),
            response({"id": 91}),
            response({"id": 92}),
        ]
        bulk.create_checks(bulk.extract_columns())
        calls = self.http.call_args_list
        queries = [c.kwargs["params"] for c in calls[:5]]
        self.assertEqual([q["page"] for q in queries], [1, 2, 1, 2, 1])
        self.assertEqual(
            [q.get("container_id") for q in queries], [None, None, 2, 2, 3]
        )
        self.assertEqual(queries[1]["datastore"], bulk.DATASTORE_ID)
        self.assertEqual(
            [c.kwargs["json"]["fields"] for c in calls[5:]],
            [["id"], ["date"], ["email"]],
        )

    def test_bad_later_page_stops_before_writes(self):
        column = {"id": 11, "name": "id"}
        for last in [
            page(column, number=2, total=2),
            page(number=2, total=2),
            response({}, 500),
        ]:
            self.http.side_effect = [
                page({"id": 2, "name": "orders"}),
                page(column, total=2),
                last,
            ]
            with self.assertRaises((RuntimeError, requests.HTTPError)):
                bulk.create_checks(bulk.extract_columns())
        self.assertTrue(
            all(c.kwargs["method"] == "get" for c in self.http.call_args_list)
        )

    def test_empty_datastore(self):
        self.http.return_value = page()
        with self.assertRaisesRegex(SystemExit, "No tables"):
            bulk.extract_columns()


class AirflowTests(ExampleTests):
    def scan(self, name="ALL"):
        return scan_data.run_scan("demo", name, "https://demo.invalid/api/", {})

    @patch("time.sleep")
    def test_returns_datastore_id_only_after_success(self, sleep):
        self.http.side_effect = [
            page({"id": 7}),
            response({"id": 42}),
            response({"result": "queued"}),
            response({"result": "running"}),
            response({"result": "success"}),
        ]
        self.assertEqual(self.scan('named "table"'), 7)
        self.assertEqual(
            self.http.call_args_list[1].kwargs["json"],
            {
                "type": "scan",
                "datastore_id": 7,
                "container_names": ['named "table"'],
                "incremental": True,
            },
        )
        self.assertEqual(sleep.call_count, 2)

    def test_finished_scan_can_still_fail(self):
        for result in ("failure", "aborted", None, "unknown"):
            self.http.side_effect = [
                page({"id": 7}),
                response({"id": 42}),
                response({"result": result, "end_time": "finished"}),
            ]
            with self.assertRaisesRegex(RuntimeError, "42"):
                self.scan()
            self.assertNotIn(
                "container_names", self.http.call_args_list[-2].kwargs["json"]
            )

    def test_http_errors_propagate_to_task(self):
        for step in range(3):
            self.http.side_effect = [page({"id": 7}), response({"id": 42})][:step] + [
                response({}, 403)
            ]
            with self.assertRaises(requests.HTTPError):
                self.scan()

    def test_no_datastore_does_not_start_scan(self):
        self.http.return_value = page()
        with self.assertRaisesRegex(RuntimeError, "demo"):
            self.scan()
        self.assertEqual(self.http.call_count, 1)

    @patch("time.monotonic", side_effect=[0, 3601])
    def test_timeout_fails_task(self, clock):
        self.http.side_effect = [page({"id": 7}), response({"id": 42})]
        with self.assertRaisesRegex(TimeoutError, "42"):
            self.scan()
