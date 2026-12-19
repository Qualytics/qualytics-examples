# Qualytics API client

After setup, see [Running operations](use-cases/operations) to start a Sync, Profile or Scan and wait for its result.

## Installation & Configuration

### Creation of virtual environment & installation of requirements
```python
    python3 -m venv venv
    source venv/bin/activate
    pip3 install -r requirements.txt
```

### Create .env file with credentials
Using env-example as a template, create a `.env` file with appropriate values for the following required keys `DEPLOYMENT_NAME` and `PERSONAL_ACCESS_TOKEN`

## Run the examples

The [client examples](use-cases) use the settings in your `.env` file. The
[requests examples](../python-requests) have their own configuration in each
script. For Sync, see the [standalone inventory example](../sync-container-inventory).
