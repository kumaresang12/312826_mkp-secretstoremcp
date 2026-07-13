import aioboto3
from botocore.exceptions import ClientError, BotoCoreError
from botocore.config import Config

from config.config import AWS_MAX_POOL_CONNECTIONS

class AwsConnectorError(Exception):
    pass

_session = aioboto3.Session()
_client_config = Config(max_pool_connections=AWS_MAX_POOL_CONNECTIONS)

def aws_client(service_name: str, region: str):
    try:
        return _session.client(
            service_name=service_name,
            region_name=region,
            config=_client_config
        )

    except (ClientError, BotoCoreError) as e:
        raise AwsConnectorError(
            f"Failed to create AWS client for {service_name}: {str(e)}"
        )

    except Exception as e:
        raise AwsConnectorError(
            f"Unexpected error while creating AWS client for {service_name}: {str(e)}"
        )
