"""
Example script demonstrating how to run and manage operations using the Qualytics API swagger client.

This example uses old-style Swagger models (not Pydantic) since the operation models
were generated with the older Swagger Codegen tool. The CustomApiClient is used to
handle lenient deserialization of responses that may not match model validation.
"""

from __future__ import print_function
import sys
import os
import time
from pprint import pprint

# Add the parent directory to the path so we can import swagger_client
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import swagger_client
from swagger_client.rest import ApiException
from swagger_client.custom_api_client import CustomApiClient

# Configure API client with credentials from .env file
# The configuration reads PERSONAL_ACCESS_TOKEN (Personal Access Token) and API_BASE_URL from the environment
configuration = swagger_client.Configuration()

# Create an instance of the API class using CustomApiClient
# The CustomApiClient handles lenient deserialization to avoid validation errors
api_instance = swagger_client.OperationsApi(CustomApiClient(configuration))


def run_sync_operation_example(datastore_id, recreate=False, prune=False, include=None):
    """Discover tables and views without pruning or restoring containers by default."""
    # The bundled client predates Sync. Send the current JSON body as a dictionary.
    body = {
        "type": "sync",
        "datastore_id": datastore_id,
        "include": include or ["table", "view"],
        "prune": prune,
        "recreate": recreate,
        "collect_lineage": False,
    }
    operation = api_instance.create_operation(body=body, _request_timeout=30)
    operation_id = operation["id"] if isinstance(operation, dict) else operation.id
    print(f"Started Sync operation {operation_id}")
    return operation


def run_profile_operation_example(datastore_id, container_names=None,
                                   max_records_analyzed_per_partition=None):
    """
    Run a profile operation to analyze data quality and infer constraints.

    Args:
        datastore_id (int): The ID of the datastore to profile
        container_names (list): Optional list of specific container names to profile
        max_records_analyzed_per_partition (int): Optional limit on records to analyze per partition
    """
    # Create the old-style Swagger model instance
    body = swagger_client.CreateProfileOperation(
        type='profile',
        datastore_id=datastore_id,
        container_names=container_names,
        max_records_analyzed_per_partition=max_records_analyzed_per_partition
    )

    try:
        # Call the API using the swagger client
        api_response = api_instance.create_operation(body=body, _request_timeout=30)

        print(f"Successfully started profile operation for datastore {datastore_id}")

        # Handle response - could be an object or a dict
        if isinstance(api_response, dict):
            operation_id = api_response.get('id', 'N/A')
        elif hasattr(api_response, 'id'):
            operation_id = api_response.id
        else:
            operation_id = 'N/A'

        print(f"Operation ID: {operation_id}")
        pprint(api_response)
        return api_response
    except ApiException as e:
        print("Exception when calling OperationsApi->create_operation: %s\n" % e)
        return None


def run_scan_operation_example(datastore_id, container_names=None, incremental=True,
                                max_records_analyzed_per_partition=None):
    """
    Run a scan operation to check data against quality constraints.

    Args:
        datastore_id (int): The ID of the datastore to scan
        container_names (list): Optional list of specific container names to scan
        incremental (bool): Whether to scan only new/changed data since last scan
        max_records_analyzed_per_partition (int): Optional limit on records to analyze per partition
    """
    # Create the old-style Swagger model instance
    body = swagger_client.CreateScanOperation(
        type='scan',
        datastore_id=datastore_id,
        container_names=container_names,
        incremental=incremental,
        remediation=None,  # Omit the generated model's obsolete default.
        max_records_analyzed_per_partition=max_records_analyzed_per_partition
    )

    try:
        # Call the API using the swagger client
        api_response = api_instance.create_operation(body=body, _request_timeout=30)

        print(f"Successfully started scan operation for datastore {datastore_id}")

        # Handle response - could be an object or a dict
        if isinstance(api_response, dict):
            operation_id = api_response.get('id', 'N/A')
        elif hasattr(api_response, 'id'):
            operation_id = api_response.id
        else:
            operation_id = 'N/A'

        print(f"Operation ID: {operation_id}")
        pprint(api_response)
        return api_response
    except ApiException as e:
        print("Exception when calling OperationsApi->create_operation: %s\n" % e)
        return None


def get_operation_by_id_example(operation_id):
    """
    Get the status and details of a specific operation.

    Args:
        operation_id (int): The ID of the operation to retrieve
    """
    try:
        # Call the API using the swagger client
        api_response = api_instance.get_operation(id=operation_id)

        print(f"Retrieved operation {operation_id}")
        pprint(api_response)
        return api_response
    except ApiException as e:
        print("Exception when calling OperationsApi->get_operation: %s\n" % e)
        return None


def get_recent_operations_example(datastore_id=None, operation_type=None, finished=None,
                                   result=None, page=1, size=20):
    """
    Get a list of recent operations with optional filters.

    Args:
        datastore_id (int): Filter by datastore ID
        operation_type (str): Filter by operation type - 'sync', 'profile', or 'scan'
        finished (bool): Filter by finished status
        result (str): Filter by result - 'success' or 'failure'
        page (int): Page number for pagination (starts at 1, not 0)
        size (int): Number of results per page
    """
    try:
        # Build parameters dictionary
        params = {
            'page': page,
            'size': size,
        }

        # Add optional filters
        if datastore_id:
            params['datastore'] = datastore_id
        if operation_type:
            params['operation_type'] = operation_type
        if finished is not None:
            params['finished'] = finished
        if result:
            params['result'] = result

        # Call the API using the swagger client
        api_response = api_instance.get_operations(**params)

        # Handle response - could be an object or a dict
        if isinstance(api_response, dict):
            items_count = len(api_response.get('items', []))
        elif hasattr(api_response, 'items') and not callable(api_response.items):
            items_count = len(api_response.items)
        else:
            items_count = 'N/A'

        print(f"Retrieved {items_count} operations")
        pprint(api_response)
        return api_response
    except ApiException as e:
        print("Exception when calling OperationsApi->get_operations: %s\n" % e)
        return None


def abort_operation_example(operation_id):
    """
    Abort a running operation.

    Args:
        operation_id (int): The ID of the operation to abort
    """
    try:
        # Call the API using the swagger client
        api_response = api_instance.abort_operation(id=operation_id)

        print(f"Successfully aborted operation {operation_id}")
        pprint(api_response)
        return api_response
    except ApiException as e:
        print("Exception when calling OperationsApi->abort_operation: %s\n" % e)
        return None


def wait_for_operation_example(operation_id, poll_interval=5, timeout=300):
    """Return a successful operation or raise on failure, abort or timeout."""
    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(f"Timed out waiting for operation {operation_id}")
        # The client accepts a (connect, read) timeout pair in seconds.
        seconds = min(30, remaining)
        operation = api_instance.get_operation(
            id=operation_id, _request_timeout=(seconds, seconds)
        )
        # Progress lives in status. The lifecycle result is on the operation itself.
        result = operation.get("result") if isinstance(operation, dict) else operation.result
        print(f"Operation {operation_id}: {result}")
        if result == "success":
            return operation
        if result not in ("queued", "running"):
            raise RuntimeError(f"Operation {operation_id} returned result {result!r}")
        time.sleep(min(poll_interval, max(0, deadline - time.monotonic())))


if __name__ == '__main__':
    # Uncomment the example you want to run:

    # Example 1: Run Sync and wait for it to finish
    # operation = run_sync_operation_example(datastore_id=1734)
    # wait_for_operation_example(operation["id"])

    # Example 2: Run a profile operation
    # run_profile_operation_example(datastore_id=1734)

    # Example 3: Run a scan operation
    # run_scan_operation_example(datastore_id=1734, incremental=True)

    # Example 4: Run a scan on specific containers
    # run_scan_operation_example(datastore_id=1734, container_names=["CUSTOMER", "ORDERS"])

    # Example 5: Get a specific operation by ID
    # get_operation_by_id_example(76030)

    # Example 6: Get recent operations for a datastore
    # get_recent_operations_example(datastore_id=1734, size=10)

    # Example 7: Get all finished operations
    # get_recent_operations_example(finished=True, size=20)

    # Example 8: Abort a running operation
    # abort_operation_example(76042)

    print("\nPlease uncomment one of the example function calls above to run.")
