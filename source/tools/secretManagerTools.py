import json
import base64
import time
from typing import Annotated
from botocore.exceptions import ClientError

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
from config.config import REGION, KEY_ID
from utilities.observability import (
    log_dependency_call,
    log_request_completion,
    track_request,
)
  
# create secret tool

async def create_secret(
    name: Annotated[str, "Name of the secret"],
    key_pairs: Annotated[dict, "Key-value pairs to store in the secret"]
) -> dict:
    async with track_request("create_secret") as request_state:
        try:

            dek_plain, dek_cipher = await generate_data_key(
                REGION,
                KEY_ID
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
                region=REGION
            ) as client:
                aws_started = time.perf_counter()
                outcome = "success"

                try:
                    await client.create_secret(
                        Name=name,
                        SecretString=json.dumps(payload)
                    )
                except Exception:
                    outcome = "error"
                    raise
                finally:
                    log_dependency_call(
                        "secretsmanager.create_secret",
                        aws_started,
                        outcome
                    )

            response = {
                "status_code": 200,
                "message": "Secret created successfully",
                "data": {"secret_name": name}
            }

        except (KmsError, EncryptionError):
            response = {
                "status_code": 500,
                "message": "Encryption failed",
                "data": None
            }

        except ClientError as e:
            response = {
                "status_code": 400,
                "message": f"AWS error: {e.response['Error']['Code']}",
                "data": None
            }

        except Exception as e:
            response = {
                "status_code": 500,
                "message": str(e),
                "data": None
            }

        log_request_completion(request_state, int(response.get("status_code", 500)))
        return response

# get secret tool

async def fetch_secrets(
    name: Annotated[str, "Name of the secret to retrieve"]
) -> dict:
    async with track_request("fetch_secrets") as request_state:
        try:

            async with aws_client(
                "secretsmanager",
                region=REGION
            ) as client:
                aws_started = time.perf_counter()
                outcome = "success"

                try:
                    secret_response = await client.get_secret_value(SecretId=name)
                except Exception:
                    outcome = "error"
                    raise
                finally:
                    log_dependency_call(
                        "secretsmanager.get_secret_value",
                        aws_started,
                        outcome
                    )

            encrypted_payload = json.loads(secret_response["SecretString"])

            dek_plain = await decrypt_data_key(
                encrypted_payload["encrypted_dek"],
                REGION
            )

            decrypted_data = {
                k: await decrypt_value(v, dek_plain)
                for k, v in encrypted_payload["encrypted_data"].items()
            }

            response = {
                "status_code": 200,
                "message": "Secret fetched successfully",
                "data": decrypted_data
            }

        except (KmsError, DecryptionError):
            response = {
                "status_code": 500,
                "message": "Failed to decrypt secret",
                "data": None
            }

        except ClientError as e:
            response = {
                "status_code": 404,
                "message": f"AWS error: {e.response['Error']['Code']}",
                "data": None
            }

        except Exception as e:
            response = {
                "status_code": 500,
                "message": str(e),
                "data": None
            }

        log_request_completion(request_state, int(response.get("status_code", 500)))
        return response

# update secret tool
async def update_secret(
    name: Annotated[str, "Name of the secret"],
    updates: Annotated[dict, "Key-value pairs to update"],
    replace_all: Annotated[
        bool,
        "If true, replace entire secret instead of merging"
    ] = False
) -> dict:
    async with track_request("update_secret") as request_state:
        try:

            async with aws_client(
                "secretsmanager",
                region=REGION
            ) as client:
                aws_started = time.perf_counter()
                outcome = "success"

                try:
                    secret_response = await client.get_secret_value(SecretId=name)
                except Exception:
                    outcome = "error"
                    raise
                finally:
                    log_dependency_call(
                        "secretsmanager.get_secret_value",
                        aws_started,
                        outcome
                    )

            encrypted_payload = json.loads(secret_response["SecretString"])

            if not replace_all:
                dek_plain = await decrypt_data_key(
                    encrypted_payload["encrypted_dek"],
                    REGION
                )

                current_secret = {
                    k: await decrypt_value(v, dek_plain)
                    for k, v in encrypted_payload["encrypted_data"].items()
                }

                merged_secret = {**current_secret, **updates}
            else:
                merged_secret = updates

            new_dek_plain, new_dek_cipher = await generate_data_key(
                REGION,
                KEY_ID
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
                region=REGION
            ) as client:
                aws_started = time.perf_counter()
                outcome = "success"

                try:
                    await client.put_secret_value(
                        SecretId=name,
                        SecretString=json.dumps(new_payload)
                    )
                except Exception:
                    outcome = "error"
                    raise
                finally:
                    log_dependency_call(
                        "secretsmanager.put_secret_value",
                        aws_started,
                        outcome
                    )

            response = {
                "status_code": 200,
                "message": "Secret updated successfully",
                "data": {
                    "secret_name": name,
                    "updated_keys": list(updates.keys()),
                    "replace_all": replace_all
                }
            }

        except (KmsError, EncryptionError, DecryptionError):
            response = {
                "status_code": 500,
                "message": "Encryption or decryption failed",
                "data": None
            }

        except ClientError as e:
            response = {
                "status_code": 400,
                "message": f"AWS error: {e.response['Error']['Code']}",
                "data": None
            }

        except Exception as e:
            response = {
                "status_code": 500,
                "message": str(e),
                "data": None
            }

        log_request_completion(request_state, int(response.get("status_code", 500)))
        return response

# delete secret tool
async def delete_secret(
    name: Annotated[str, "Name of the secret to delete"]
) -> dict:
    async with track_request("delete_secret") as request_state:
        try:

            async with aws_client(
                "secretsmanager",
                region=REGION
            ) as client:
                aws_started = time.perf_counter()
                outcome = "success"

                try:
                    await client.delete_secret(
                        SecretId=name,
                        ForceDeleteWithoutRecovery=True
                    )
                except Exception:
                    outcome = "error"
                    raise
                finally:
                    log_dependency_call(
                        "secretsmanager.delete_secret",
                        aws_started,
                        outcome
                    )

            response = {
                "status_code": 200,
                "message": "Secret deleted successfully"
            }

        except Exception as e:
            response = {
                "status_code": 500,
                "message": str(e)
            }

        log_request_completion(request_state, int(response.get("status_code", 500)))
        return response