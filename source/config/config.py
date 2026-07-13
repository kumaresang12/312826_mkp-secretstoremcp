import os

REGION = os.getenv("REGION")
KEY_ID = os.getenv("KEY_ID")

try:
	AWS_MAX_POOL_CONNECTIONS = max(
		1,
		int(os.getenv("AWS_MAX_POOL_CONNECTIONS", "10"))
	)
except ValueError:
	AWS_MAX_POOL_CONNECTIONS = 10