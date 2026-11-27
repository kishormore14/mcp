
import asyncio
import os
import sys

from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters


async def main():

    server_params = StdioServerParameters(
    command="cmd",
    args=[
        "/c",
        "uvx",
        "--with",
        "duckduckgo-mcp-server[browser]",
        "duckduckgo-mcp-server",
        "--search-backend",
        "curl"
    ],
    env=os.environ.copy()
    )

    print("Starting DuckDuckGo MCP server...")

    try:
        async with stdio_client(server_params) as (read, write):

            async with ClientSession(read, write) as session:

                # Initialize MCP connection
                await session.initialize()

                print("\nConnected to DuckDuckGo MCP server!")

                # Discover available tools
                response = await session.list_tools()

                print("\nAvailable MCP tools:")

                for tool in response.tools:
                    print(f"\nTool name: {tool.name}")
                    print(f"Description: {tool.description}")
                    print(f"Input schema: {tool.inputSchema}")

                # Find DuckDuckGo search tool dynamically
                search_tool = next(
                    (
                        tool for tool in response.tools
                        if "search" in tool.name.lower()
                    ),
                    None
                )

                if search_tool is None:
                    print("\nERROR: No search tool found.")
                    return

                print("\nSelected search tool:", search_tool.name)

                # Inspect accepted arguments
                properties = search_tool.inputSchema.get(
                    "properties", {}
                )

                if "query" not in properties:
                    print("\nERROR: Search tool does not accept 'query'.")
                    return

                print("\n--- Testing DuckDuckGo Search ---")

                search_arguments = {
                    "query": "Model Context Protocol Python tutorial"
                }

                # Execute search
                result = await session.call_tool(
                    search_tool.name,
                    arguments=search_arguments
                )

                print("\nSearch results:")

                if result.isError:
                    print("Search tool returned an error.")

                for item in result.content:
                    if hasattr(item, "text"):
                        print(item.text)

                print("\nDuckDuckGo MCP test completed.")

    except Exception as error:
        print("\nMCP connection failed:")
        print(f"{type(error).__name__}: {error}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
