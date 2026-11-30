"""The SDK's low-level server over stdio. It wires `calls` to the SDK and holds no logic. Stdout carries protocol frames
only: every diagnostic goes to stderr."""

import anyio
import mcp_types as types
from mcp.server import Server
from mcp.shared.exceptions import MCPError
from mcp.server.stdio import stdio_server

from spark_mcp import calls


#: MCP's code for a resource that is not there (the spec's "resource not found"), not the SDK's 0 for any other error.
RESOURCE_NOT_FOUND = -32002


async def list_tools(ctx, params):
    return types.ListToolsResult(tools=[types.Tool.model_validate(tool) for tool in calls.listed()])


async def call_tool(ctx, params):
    texts, envelope, is_error = calls.result_of(params.name, params.arguments)
    return types.CallToolResult(content=[types.TextContent(text=text) for text in texts], structured_content=envelope, is_error=is_error)


async def list_resources(ctx, params):
    return types.ListResourcesResult(resources=[types.Resource(uri=uri, name="spark viewer", mime_type=calls.APP_MIME)
                                                for uri in dict.fromkeys(calls.APP_FOR.values())])


async def read_resource(ctx, params):
    uri = str(params.uri)
    try:
        html = calls.app_html(uri)
    except ValueError as unknown:
        raise MCPError(RESOURCE_NOT_FOUND, str(unknown)) from unknown
    return types.ReadResourceResult(contents=[types.TextResourceContents(uri=uri, mime_type=calls.APP_MIME, text=html)])


def make_server():
    return Server("spark", on_list_tools=list_tools, on_call_tool=call_tool, on_list_resources=list_resources, on_read_resource=read_resource)


async def serve_stdio():
    server = make_server()
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


def main():
    anyio.run(serve_stdio)


if __name__ == "__main__":
    main()
