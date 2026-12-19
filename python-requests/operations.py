"""Examples for starting, listing, polling and aborting Qualytics operations."""

import time

import requests

BASE_URL = "YOUR_DEPLOYMENT_URL"  # e.g. https://acme.qualytics.io/api
PERSONAL_ACCESS_TOKEN = "YOUR_TOKEN_HERE"


def _get_default_headers():
    return {"Authorization": f"Bearer {PERSONAL_ACCESS_TOKEN}"}


def _run(body):
    response = requests.post(
        f"{BASE_URL}/operations/run",
        headers=_get_default_headers(),
        json=body,
        timeout=30,
    )
    response.raise_for_status()
    operation = response.json()
    print(f"Started {body['type']} operation {operation['id']}")
    return operation


def run_sync_operation(datastore_id):
    """Discover tables and views without pruning or restoring containers."""
    return _run(
        {
            "type": "sync",
            "datastore_id": datastore_id,
            "include": ["table", "view"],
            "prune": False,
            "recreate": False,
            "collect_lineage": False,
        }
    )


def run_profile_operation(datastore_id, container_names=None):
    """Profile the selected containers or the whole datastore."""
    body = {"type": "profile", "datastore_id": datastore_id}
    if container_names:
        body["container_names"] = container_names
    return _run(body)


def run_scan_operation(datastore_id, container_names=None, incremental=True):
    """Run an incremental or full scan, optionally scoped to named containers."""
    body = {"type": "scan", "datastore_id": datastore_id, "incremental": incremental}
    if container_names:
        body["container_names"] = container_names
    return _run(body)


def get_operation_status(operation_id, timeout=30):
    """Return the operation. Its top-level result gives the lifecycle state."""
    response = requests.get(
        f"{BASE_URL}/operations/{operation_id}",
        headers=_get_default_headers(),
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()


def get_recent_operations(datastore_id=None, operation_type=None, limit=20):
    """Return a page of operations, optionally filtered by datastore and type."""
    params = {"size": limit, "sort_created": "desc"}
    if datastore_id is not None:
        params["datastore"] = datastore_id
    if operation_type:
        params["operation_type"] = operation_type
    response = requests.get(
        f"{BASE_URL}/operations",
        headers=_get_default_headers(),
        params=params,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def wait_for_operation(operation_id, timeout=300, poll_interval=10):
    """Return a successful operation or raise on failure, abort or timeout."""
    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(f"Timed out waiting for operation {operation_id}")
        operation = get_operation_status(operation_id, timeout=min(30, remaining))
        result = operation.get("result")
        print(f"Operation {operation_id}: {result}")
        if result == "success":
            return operation
        if result not in ("queued", "running"):
            raise RuntimeError(f"Operation {operation_id} returned result {result!r}")
        time.sleep(min(poll_interval, max(0, deadline - time.monotonic())))


def abort_operation(operation_id):
    """Abort a running operation."""
    response = requests.put(
        f"{BASE_URL}/operations/abort/{operation_id}",
        headers=_get_default_headers(),
        timeout=30,
    )
    response.raise_for_status()
    print(f"Requested abort for operation {operation_id}")


def main():
    # Set BASE_URL and PERSONAL_ACCESS_TOKEN, then uncomment the calls you need.

    # operation = run_sync_operation(datastore_id=1734)
    # wait_for_operation(operation["id"], timeout=600)

    # run_profile_operation(datastore_id=1734, container_names=["ORDERS"])
    # run_scan_operation(datastore_id=1734, incremental=True)
    # run_scan_operation(datastore_id=1734, container_names=["ORDERS"], incremental=False)

    # print(get_operation_status(operation_id=75962))
    # print(get_recent_operations(datastore_id=1734, operation_type="sync", limit=5))
    # abort_operation(operation_id=75962)
    print("Select an example in main() to run.")


if __name__ == "__main__":
    main()
