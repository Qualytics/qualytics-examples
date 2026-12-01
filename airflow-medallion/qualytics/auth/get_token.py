"""
builds the authorization header from a Qualytics API token
"""

import os
from dotenv import find_dotenv, load_dotenv


load_dotenv(find_dotenv())


def get_token():
    return {'authorization': 'Bearer ' + os.environ['QUALYTICS_API_TOKEN']}
