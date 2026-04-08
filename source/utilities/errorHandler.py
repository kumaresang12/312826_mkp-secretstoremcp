from pydantic import BaseModel
from typing import Optional

class SecretResponse(BaseModel):
    status_code: int
    status_message: str
    data: Optional[dict] = None

def successResponse(message: str, data=None):
    return SecretResponse(
        status_code=200,
        status_message=message,
        data=data
    )

def failureResponse(message: str, error=None):
    return SecretResponse(
        status_code=500,
        status_message=message,
        data={"error": str(error)} if error else None
    )
