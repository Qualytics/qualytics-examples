"""Start one operation from the command line and wait for its result."""

import argparse


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["sync", "profile", "scan"])
    parser.add_argument("datastore_id", type=int)
    parser.add_argument("--timeout", type=int, default=300, help="Seconds to wait")
    args = parser.parse_args()
    if args.datastore_id <= 0 or args.timeout <= 0:
        parser.error("Supply a positive datastore ID and timeout")

    # Defer client configuration so --help works without credentials.
    import run_operation

    commands = {
        "sync": run_operation.run_sync_operation_example,
        "profile": run_operation.run_profile_operation_example,
        "scan": run_operation.run_scan_operation_example,
    }
    operation = commands[args.operation](args.datastore_id)
    if operation is None:
        raise SystemExit("Could not start the operation")
    operation_id = operation["id"] if isinstance(operation, dict) else operation.id
    run_operation.wait_for_operation_example(operation_id, timeout=args.timeout)


if __name__ == "__main__":
    main()
