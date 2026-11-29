"""The SDK's low-level server over stdio, or over streamable HTTP on 127.0.0.1 with `--http-port`. It wires `calls` to
the SDK and holds no logic."""

import argparse

import anyio
import mcp_types as types
from mcp.server import Server
from mcp.server.stdio import stdio_server

from spark_mcp import calls


async def list_tools(ctx, params):
    return types.ListToolsResult(tools=[types.Tool.model_validate(tool) for tool in calls.listed() + calls.spike_tools()])


async def call_tool(ctx, params):
    text, structured, is_error = calls.result_of(params.name, params.arguments)
    return types.CallToolResult(content=[types.TextContent(text=text)], structured_content=structured, is_error=is_error)


async def list_resources(ctx, params):
    return types.ListResourcesResult(resources=[types.Resource(uri=calls.APP_URI, name="spark screens", mime_type=calls.APP_MIME)])


async def read_resource(ctx, params):
    if str(params.uri) != calls.APP_URI:
        raise ValueError("no such resource: %s" % params.uri)
    return types.ReadResourceResult(contents=[types.TextResourceContents(uri=calls.APP_URI, mime_type=calls.APP_MIME, text=calls.screens_html())])


def make_server():
    return Server("spark-thin", on_list_tools=list_tools, on_call_tool=call_tool, on_list_resources=list_resources, on_read_resource=read_resource)


async def serve_stdio():
    server = make_server()
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


def serve_http(port):
    """Streamable HTTP, bound to 127.0.0.1 only. CORS lets a local page (basic-host) reach it: spike only."""
    import uvicorn
    from starlette.middleware.cors import CORSMiddleware

    app = make_server().streamable_http_app(host="127.0.0.1")
    app.add_middleware(CORSMiddleware, allow_origin_regex=r"http://(127\.0\.0\.1|localhost)(:\d+)?", allow_methods=["*"],
                       allow_headers=["*"], expose_headers=["Mcp-Session-Id"])
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


def main():
    parser = argparse.ArgumentParser(prog="spark_mcp")
    parser.add_argument("--http-port", type=int, default=None, help="serve streamable HTTP on 127.0.0.1 at this port (default: stdio)")
    args = parser.parse_args()
    if args.http_port is None:
        anyio.run(serve_stdio)
    else:
        serve_http(args.http_port)


if __name__ == "__main__":
    main()
