import asyncio
from fastmcp import FastMCP

from tools.secretManagerTools import (
    create_secret,
    fetch_secrets,
    update_secret,
    delete_secret
)

mcp = FastMCP(
    name="Secretstore MCP",
    tools=[create_secret, fetch_secrets, update_secret,delete_secret]
)

async def main():
    await mcp.run_async(transport="http", host="0.0.0.0", port=9000, path="/secretstoremcp")

if __name__ == "__main__":
    asyncio.run(main())

