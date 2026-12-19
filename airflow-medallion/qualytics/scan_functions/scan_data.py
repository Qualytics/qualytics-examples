"""Airflow PythonOperator callable for a Qualytics scan."""

import time

import requests


def get_datastore_details(datastore_name, api_url, auth_header):
    response = requests.get(
        f"{api_url.rstrip('/')}/datastores",
        params={"name": datastore_name},
        headers=auth_header,
        timeout=30,
    )
    response.raise_for_status()
    matches = response.json()["items"]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one source datastore named {datastore_name!r}")
    return matches[0]["id"]


def run_scan(datastore_name, container_name, api_url, auth_header, timeout=3600):
    """Return the datastore ID only on success. Exceptions fail the Airflow task."""
    if timeout <= 0:
        raise ValueError("Scan timeout must be positive")
    ds_id = get_datastore_details(datastore_name, api_url, auth_header)
    body = {"type": "scan", "datastore_id": ds_id, "incremental": True}
    if container_name.upper() != "ALL":
        body["container_names"] = [container_name]

    operations_url = f"{api_url.rstrip('/')}/operations"
    response = requests.post(
        f"{operations_url}/run", json=body, headers=auth_header, timeout=30
    )
    response.raise_for_status()
    operation_id = response.json()["id"]
    print(f"Started scan {operation_id} on datastore {ds_id}")

    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(f"Timed out waiting for scan {operation_id}")
        response = requests.get(
            f"{operations_url}/{operation_id}",
            headers=auth_header,
            timeout=min(30, remaining),
        )
        response.raise_for_status()
        result = response.json().get("result")
        if result == "success":
            return ds_id
        if result not in ("queued", "running"):
            raise RuntimeError(f"Scan {operation_id} returned result {result!r}")
        time.sleep(min(10, max(0, deadline - time.monotonic())))
