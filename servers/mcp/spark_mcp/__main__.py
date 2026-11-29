"""The SDK's low-level server over stdio. It wires `calls` to the SDK and holds no logic."""

import anyio
import mcp_types as types
from mcp.server import Server
from mcp.server.stdio import stdio_server

from spark_mcp import calls


async def list_tools(ctx, params):
    return types.ListToolsResult(tools=[types.Tool.model_validate(tool) for tool in calls.listed()])


async def call_tool(ctx, params):
    text, is_error = calls.call(params.name, params.arguments)
    return types.CallToolResult(content=[types.TextContent(text=text)], is_error=is_error)


async def main():
    server = Server("spark-thin", on_list_tools=list_tools, on_call_tool=call_tool)
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    anyio.run(main)
