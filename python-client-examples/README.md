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

## Running Use Cases examples
Once your environment is properly configured, you can modify any of the payloads in the accompanying [use-cases](use-cases) or [python-requests](python-requests) folders to easily perform the operations described there. See the individual python scripts in those folders for more details and explanation.
