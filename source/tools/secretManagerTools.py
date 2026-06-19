import json
import base64
from typing import Annotated
from botocore.exceptions import ClientError
from config.config import (REGION, KEY_ID, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY)
from adapters.aws.awsAdapter import aws_client
from utilities.kmsEncryption import (
    generate_data_key,
    decrypt_data_key,
    encrypt_value,
    decrypt_value,
    KmsError,
    EncryptionError,
    DecryptionError
)

# function to decode creds

def get_credentials() -> dict:
    try:
        
        Region = REGION
        KeyId = base64.b64decode(KEY_ID).decode()
        AccessKeyId = base64.b64decode(AWS_ACCESS_KEY_ID).decode()
        SecretAccessKey = base64.b64decode(AWS_SECRET_ACCESS_KEY).decode()
        return {
            "region": Region,
            "kms_key_id": KeyId,
            "access_key": AccessKeyId,
            "secret_key": SecretAccessKey
        }
    except Exception:
        raise ValueError("Invalid credentials format")

# create secret tool

async def create_secret(
    name: Annotated[str, "Name of the secret"],
    key_pairs: Annotated[dict, "Key-value pairs to store in the secret"]
) -> dict:

    try:
        creds = get_credentials()

        access_key = creds["access_key"]
        secret_key = creds["secret_key"]
        region = creds["region"]
        kms_key_id = creds["kms_key_id"]

        # Generate DEK
        dek_plain, dek_cipher = await generate_data_key(
            access_key,
            secret_key,
            region,
            kms_key_id
        )

        encrypted_data = {
            k: await encrypt_value(str(v), dek_plain)
            for k, v in key_pairs.items()
        }

        payload = {
            "encrypted_data": encrypted_data,
            "encrypted_dek": dek_cipher.decode()
        }

        async with aws_client(
            "secretsmanager",
            access_key=access_key,
            secret_key=secret_key,
            region=region
        ) as client:

            await client.create_secret(
                Name=name,
                SecretString=json.dumps(payload)
            )

        return {
            "status_code": 200,
            "message": "Secret created successfully",
            "data": {"secret_name": name}
        }

    except (KmsError, EncryptionError):
        return {
            "status_code": 500,
            "message": "Encryption failed",
            "data": None
        }

    except ClientError as e:
        return {
            "status_code": 400,
            "message": f"AWS error: {e.response['Error']['Code']}",
            "data": None
        }

    except Exception as e:
        return {
            "status_code": 500,
            "message": str(e),
            "data": None
        }

# get secret tool

async def fetch_secrets(
    name: Annotated[str, "Name of the secret to retrieve"]
) -> dict:

    try:
        creds = get_credentials()

        access_key = creds["access_key"]
        secret_key = creds["secret_key"]
        region = creds["region"]

        async with aws_client(
            "secretsmanager",
            access_key=access_key,
            secret_key=secret_key,
            region=region
        ) as client:

            response = await client.get_secret_value(SecretId=name)

        encrypted_payload = json.loads(response["SecretString"])

        dek_plain = await decrypt_data_key(
            encrypted_payload["encrypted_dek"],
            access_key,
            secret_key,
            region
        )

        decrypted_data = {
            k: await decrypt_value(v, dek_plain)
            for k, v in encrypted_payload["encrypted_data"].items()
        }

        return {
            "status_code": 200,
            "message": "Secret fetched successfully",
            "data": decrypted_data
        }

    except (KmsError, DecryptionError):
        return {
            "status_code": 500,
            "message": "Failed to decrypt secret",
            "data": None
        }

    except ClientError as e:
        return {
            "status_code": 404,
            "message": f"AWS error: {e.response['Error']['Code']}",
            "data": None
        }

    except Exception as e:
        return {
            "status_code": 500,
            "message": str(e),
            "data": None
        }

# update secret tool
async def update_secret(
    name: Annotated[str, "Name of the secret"],
    updates: Annotated[dict, "Key-value pairs to update"],
    replace_all: Annotated[
        bool,
        "If true, replace entire secret instead of merging"
    ] = False
) -> dict:

    try:
        creds = get_credentials()

        access_key = creds["access_key"]
        secret_key = creds["secret_key"]
        region = creds["region"]
        kms_key_id = creds["kms_key_id"]

        async with aws_client(
            "secretsmanager",
            access_key=access_key,
            secret_key=secret_key,
            region=region
        ) as client:

            response = await client.get_secret_value(SecretId=name)

        encrypted_payload = json.loads(response["SecretString"])

        if not replace_all:
            dek_plain = await decrypt_data_key(
                encrypted_payload["encrypted_dek"],
                access_key,
                secret_key,
                region
            )

            current_secret = {
                k: await decrypt_value(v, dek_plain)
                for k, v in encrypted_payload["encrypted_data"].items()
            }

            merged_secret = {**current_secret, **updates}
        else:
            merged_secret = updates

        new_dek_plain, new_dek_cipher = await generate_data_key(
            access_key,
            secret_key,
            region,
            kms_key_id
        )

        encrypted_data = {
            k: await encrypt_value(str(v), new_dek_plain)
            for k, v in merged_secret.items()
        }

        new_payload = {
            "encrypted_data": encrypted_data,
            "encrypted_dek": new_dek_cipher.decode()
        }

        async with aws_client(
            "secretsmanager",
            access_key=access_key,
            secret_key=secret_key,
            region=region
        ) as client:

            await client.put_secret_value(
                SecretId=name,
                SecretString=json.dumps(new_payload)
            )

        return {
            "status_code": 200,
            "message": "Secret updated successfully",
            "data": {
                "secret_name": name,
                "updated_keys": list(updates.keys()),
                "replace_all": replace_all
            }
        }

    except (KmsError, EncryptionError, DecryptionError):
        return {
            "status_code": 500,
            "message": "Encryption or decryption failed",
            "data": None
        }

    except ClientError as e:
        return {
            "status_code": 400,
            "message": f"AWS error: {e.response['Error']['Code']}",
            "data": None
        }

    except Exception as e:
        return {
            "status_code": 500,
            "message": str(e),
            "data": None
        }

# delete secret tool
async def delete_secret(
    name: Annotated[str, "Name of the secret to delete"]
) -> dict:

    try:
        creds = get_credentials()

        access_key = creds["access_key"]
        secret_key = creds["secret_key"]
        region = creds["region"]

        async with aws_client(
            "secretsmanager",
            access_key=access_key,
            secret_key=secret_key,
            region=region
        ) as client:

            await client.delete_secret(
                SecretId=name,
                ForceDeleteWithoutRecovery=True
            )

        return {
            "status_code": 200,
            "message": "Secret deleted successfully"
        }

    except Exception as e:
        return {
            "status_code": 500,
            "message": str(e)
        }