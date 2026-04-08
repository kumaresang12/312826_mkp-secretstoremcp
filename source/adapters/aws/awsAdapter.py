import aioboto3
import os
from botocore.exceptions import ClientError, BotoCoreError

class AwsConnectorError(Exception):
    pass

_session = aioboto3.Session()

def aws_client(service_name: str, access_key: str, secret_key: str, region: str):
    try:
        return _session.client(
            service_name=service_name,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region
        )

    except (ClientError, BotoCoreError) as e:
        raise AwsConnectorError(
            f"Failed to create AWS client for {service_name}: {str(e)}"
        )

    except Exception as e:
        raise AwsConnectorError(
            f"Unexpected error while creating AWS client for {service_name}: {str(e)}"
        )
