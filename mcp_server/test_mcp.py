
import asyncio
import os
import sys

from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters


async def main():

    # Start the MCP server as a separate process
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.server"],
        env=os.environ.copy()
    )

    print("Connecting to MCP server...")

    async with stdio_client(server_params) as (read, write):

        async with ClientSession(read, write) as session:

            # Initialize MCP connection
            await session.initialize()

            print("\nMCP server connected!")

            # Discover available tools
            tools = await session.list_tools()

            print("\nAvailable MCP tools:")

            for tool in tools.tools:
                print(f"- {tool.name}: {tool.description}")

            # Test contacts tool
            print("\n--- Testing get_contacts ---")

            result = await session.call_tool(
                "get_contacts",
                arguments={}
            )

            for content in result.content:
                if content.type == "text":
                    print(content.text)

            # Test task retrieval
            print("\n--- Testing get_tasks ---")

            result = await session.call_tool(
                "get_tasks",
                arguments={"status": "pending"}
            )

            for content in result.content:
                if content.type == "text":
                    print(content.text)


if __name__ == "__main__":
    asyncio.run(main())
