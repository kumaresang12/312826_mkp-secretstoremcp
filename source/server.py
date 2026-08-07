import asyncio
from fastmcp import FastMCP

from tools.secretManagerTools import (
    create_secret, fetch_secrets, update_secret, delete_secret
)

mcp = FastMCP(name="Secretstore MCP")

# fastmcp 3.x: register imported functions as tools
mcp.tool(create_secret)
mcp.tool(fetch_secrets)
mcp.tool(update_secret)
mcp.tool(delete_secret)

async def main():
    await mcp.run_async(transport="http", host="0.0.0.0", port=9000, path="/secretstoremcp")

if __name__ == "__main__":
    asyncio.run(main())