import base64
from cryptography.fernet import Fernet, InvalidToken
from botocore.exceptions import ClientError, BotoCoreError
from adapters.aws.awsAdapter import aws_client


class EncryptionError(Exception):
    pass


class DecryptionError(Exception):
    pass


class KmsError(Exception):
    pass


async def generate_data_key(access_key: str, secret_key:str, region: str, kms_key_id: str):
    try:
        async with aws_client("kms", access_key=access_key, secret_key=secret_key,region=region) as kms:
            response = await kms.generate_data_key(
                KeyId=kms_key_id,
                KeySpec="AES_256"
            )

        return (
            base64.b64encode(response["Plaintext"]),
            base64.b64encode(response["CiphertextBlob"])
        )

    except ClientError as e:
        raise KmsError(
            f"KMS generate_data_key failed: {e.response['Error']['Code']}"
        )

    except BotoCoreError:
        raise KmsError("KMS client error during data key generation")

    except Exception:
        raise KmsError("Unexpected error generating data key")


async def decrypt_data_key(ciphertext_b64: str, access_key: str, secret_key:str, region: str):
    try:
        async with aws_client("kms", access_key=access_key,secret_key=secret_key,region=region ) as kms:
            response = await kms.decrypt(
                CiphertextBlob=base64.b64decode(ciphertext_b64)
            )

        return base64.b64encode(response["Plaintext"])

    except ClientError as e:
        raise KmsError(
            f"KMS decrypt failed: {e.response['Error']['Code']}"
        )

    except BotoCoreError:
        raise KmsError("KMS client error during decrypt")

    except Exception:
        raise KmsError("Unexpected error decrypting data key")


async def encrypt_value(value: str, dek_b64: bytes) -> str:
    try:
        fernet = Fernet(dek_b64)
        return fernet.encrypt(value.encode()).decode()

    except Exception:
        raise EncryptionError("Failed to encrypt value")


async def decrypt_value(ciphertext: str, dek_b64: bytes) -> str:
    try:
        fernet = Fernet(dek_b64)
        return fernet.decrypt(ciphertext.encode()).decode()

    except InvalidToken:
        raise DecryptionError("Invalid token or wrong encryption key")

    except Exception:
        raise DecryptionError("Failed to decrypt value")
