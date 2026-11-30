"""The SDK's low-level server over stdio. It wires `calls` to the SDK and holds no logic. Stdout carries protocol frames
only: every diagnostic goes to stderr."""

import anyio
import mcp_types as types
from mcp.server import Server
from mcp.server.stdio import stdio_server

from spark_mcp import calls


async def list_tools(ctx, params):
    return types.ListToolsResult(tools=[types.Tool.model_validate(tool) for tool in calls.listed()])


async def call_tool(ctx, params):
    text, envelope, is_error = calls.result_of(params.name, params.arguments)
    return types.CallToolResult(content=[types.TextContent(text=text)], structured_content=envelope, is_error=is_error)


async def list_resources(ctx, params):
    return types.ListResourcesResult(resources=[types.Resource(uri=calls.APP_URI, name="spark viewer", mime_type=calls.APP_MIME)])


async def read_resource(ctx, params):
    html = calls.app_html(str(params.uri))
    return types.ReadResourceResult(contents=[types.TextResourceContents(uri=calls.APP_URI, mime_type=calls.APP_MIME, text=html)])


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
