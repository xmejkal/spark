"""The SDK's low-level server over stdio, or with `--http` over Streamable HTTP (P1451), or with `--web` for a browser on one project
(P1687). It wires `calls` to the SDK and holds no logic. Stdout carries protocol frames only: every diagnostic goes to stderr."""

import argparse
import functools
import os
import secrets
import shlex
import signal
import socket
import sys
import webbrowser
from pathlib import Path

import anyio
import uvicorn
import mcp_types as types
from mcp.server import Server
from mcp.shared.exceptions import MCPError
from mcp.server.stdio import stdio_server
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import HTMLResponse
from starlette.routing import Route

from spark.records import store
from spark_mcp import CHECKOUT, calls
from spark_mcp.authenticator import AuthMiddleware, BearerToken
from spark_mcp.http_settings import HttpTransportSettings
from spark_mcp.token_commands import TokenMaker, ignored_variable_line, start_refusal
from spark_mcp.token_store import KeychainToken, TokenStore


#: MCP's code for a resource that is not there (the spec's "resource not found"), not the SDK's 0 for any other error.
RESOURCE_NOT_FOUND = -32002


async def list_tools(ctx, params, **host):
    """`host` is a `--web` start's `make_policy` (P1687), or empty: stdio's and --http's."""
    return types.ListToolsResult(tools=[types.Tool.model_validate(tool) for tool in calls.listed(**host)])


#: Whether a tool call runs in the main thread now (`call_tool`): a SIGTERM interrupts only then (`on_quit`).
calling = False


async def call_tool(ctx, params, **host):
    global calling
    try:
        calling = True
        texts, envelope, is_error = calls.result_of(params.name, params.arguments, **host)
    finally:
        calling = False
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
    return types.ReadResourceResult(contents=[types.TextResourceContents(uri=uri, mime_type=calls.APP_MIME, text=html, meta=calls.APP_META)])


def make_server(**host):
    """The one server of every job; a `--web` start passes its `make_policy` (P1687)."""
    return Server("spark", on_list_tools=functools.partial(list_tools, **host), on_call_tool=functools.partial(call_tool, **host),
                  on_list_resources=list_resources, on_read_resource=read_resource)


def on_quit(signum, frame):
    """A SIGTERM (Claude Desktop quitting) during a call is the Ctrl-C of the run (P1661): the call runs in the main thread, so a deploy
    cut in its flash takes the interrupt path that writes "flash not finished" in the board log and the store (P1096). Between calls it
    is the default end, because an interrupt raised inside anyio's loop can break its task bookkeeping and leave the server hung."""
    if calling:
        raise KeyboardInterrupt
    signal.signal(signum, signal.SIG_DFL)
    os.kill(os.getpid(), signum)


def quit_as_interrupt():
    """Make SIGTERM `on_quit`."""
    signal.signal(signal.SIGTERM, on_quit)


async def serve_stdio():
    quit_as_interrupt()  # uvicorn's own handler lets a call of --http finish
    server = make_server()
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


def serve_http(settings, read_token, log_level="warning"):
    """Serve the same server over Streamable HTTP on the loopback address, at the secret path and behind the bearer token (P1581).
    The access log stays off, because it prints the path. The Authenticator is the seam: OAuth will replace `BearerToken` here."""
    security = TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=settings.allowed_hosts(),
                                         allowed_origins=settings.allowed_origins())
    app = make_server().streamable_http_app(streamable_http_path=settings.path, transport_security=security, host=settings.host)
    print("spark MCP, Streamable HTTP. Local URL: %s (token: set)" % settings.local_url(), file=sys.stderr)
    for host in settings.extra_hosts:
        print("Connector URL for claude.ai: %s" % settings.connector_url(host), file=sys.stderr)
    sys.stderr.flush()
    uvicorn.run(AuthMiddleware(app, BearerToken(read_token)), host=settings.host, port=settings.port, access_log=False, log_level=log_level)


def page(request):
    """The App's bundle, the file Claude Desktop shows as APP_URI: no data, no path and no token."""
    return HTMLResponse(calls.app_html(calls.APP_URI))


def serve_web(settings, project, log_level="warning"):
    """Serve the viewer and editor to a browser (P1687): the bundle at `/`, and the same server at /mcp, stateless and JSON, on the
    App's tools for `project` alone (`calls.web_policy`), behind a token made for this start, which goes in the address's fragment.
    Host and Origin are the start's own port. The port is bound before the browser opens, so the page's first request waits for it."""
    token = secrets.token_urlsafe(32)
    security = TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=settings.page_hosts(),
                                         allowed_origins=settings.page_origins())
    app = make_server(make_policy=calls.web_policy(project)).streamable_http_app(
        streamable_http_path="/mcp", json_response=True, stateless_http=True, custom_starlette_routes=[Route("/", page, methods=["GET"])],
        transport_security=security, host=settings.host)
    family = socket.AF_INET6 if ":" in settings.host else socket.AF_INET
    try:
        bound = socket.create_server((settings.host, settings.port), family=family)
    except OSError as taken:
        parser().error("--web cannot listen on port %d: %s" % (settings.port, taken.strerror))
    url = settings.page_url(token)
    print("spark in a browser: %s (the token in it is this start's; Ctrl-C stops the server)" % url, file=sys.stderr)
    sys.stderr.flush()
    webbrowser.open(url)
    config = uvicorn.Config(AuthMiddleware(app, BearerToken(token), open_paths=("/",)), access_log=False, log_level=log_level)
    uvicorn.Server(config).run(sockets=[bound])


def web_refusal(arguments):
    """The one sentence that stops a `--web` start, or None (P1687): a tunnel never carries the page's writes, and the project is one
    folder that holds requirements.json and is on the store's list of projects (decision 15), else the line that lists it."""
    if arguments.allowed_hosts:
        return "--web serves no tunnel, so --allow-host is for --http only"
    if arguments.project is None:
        return "--web needs --project: the folder of a built project, the one that holds requirements.json"
    if not (Path(arguments.project).expanduser() / "requirements.json").is_file():
        return "--web: the --project folder holds no requirements.json, so it is no project"
    folder = Path(arguments.project).expanduser().resolve()
    try:
        listed = store.find_listed_name(folder)
    except store.StoreError as broken:
        return "--web: %s" % broken
    if listed is None:
        line = shlex.join([str(CHECKOUT / "scripts" / "init_project.py"), "--project", str(folder)])
        return "--web: the --project folder is not on the store's list of projects; list it with: %s" % line
    return None


def parser():
    built = argparse.ArgumentParser(prog="python -m spark_mcp", description="spark's MCP server. With no flag it serves stdio, the entry of "
                                     "Claude Desktop and Claude Code.")
    one_job = built.add_mutually_exclusive_group()
    one_job.add_argument("--http", action="store_true", help="serve Streamable HTTP on 127.0.0.1 instead of stdio, at a secret path that "
                        "changes on each start and is printed once to stderr, and only with the bearer token (make it with --make-token)")
    one_job.add_argument("--web", action="store_true", help="serve the board viewer and editor to a browser on 127.0.0.1, for the one "
                        "project of --project: opens http://127.0.0.1:PORT/#TOKEN, with a token made for this start (no Keychain token)")
    one_job.add_argument("--make-token", action="store_true", help="make a new bearer token, keep it in the macOS Keychain, show it once and "
                        "copy it; only in a terminal (the environment variable SPARK_MCP_TOKEN, a token of 32 or more characters, wins over the Keychain)")
    one_job.add_argument("--revoke-token", action="store_true", help="remove the token from the Keychain; --http then refuses to start, and a running --http server refuses within about 5 seconds")
    built.add_argument("--project", help="with --web: the folder of a built project (it holds requirements.json); the page runs on it alone")
    built.add_argument("--host", default="127.0.0.1", help="the address to bind (default: 127.0.0.1; only 127.0.0.1, localhost and ::1 are served)")
    built.add_argument("--port", type=int, default=3917, help="the port (default: 3917)")
    built.add_argument("--allow-host", action="append", default=[], dest="allowed_hosts", metavar="HOST",
                        help="a tunnel's host that the Host check lets in, exactly (repeatable), such as abc.lhr.life")
    built.add_argument("--log-level", default="warning", help=argparse.SUPPRESS)  # for tests only: info makes uvicorn print its access lines
    return built


def main(argv=None):
    arguments = parser().parse_args(argv)
    tokens = TokenStore()
    if arguments.make_token or arguments.revoke_token:
        job = TokenMaker(KeychainToken(), os.environ)
        sys.exit(job.make(sys.stderr) if arguments.make_token else job.revoke(sys.stderr))
    if arguments.project is not None and not arguments.web:
        parser().error("--project is for --web only")
    if not (arguments.http or arguments.web):
        anyio.run(serve_stdio)
        return
    settings = HttpTransportSettings(host=arguments.host, port=arguments.port, allowed_hosts=arguments.allowed_hosts)
    if settings.refusal():
        parser().error(settings.refusal())
    if arguments.web:
        if web_refusal(arguments):
            parser().error(web_refusal(arguments))
        serve_web(settings, str(Path(arguments.project).expanduser().resolve()), arguments.log_level)
        return
    if ignored_variable_line(os.environ):
        print(ignored_variable_line(os.environ), file=sys.stderr)
    if start_refusal(tokens):
        parser().error(start_refusal(tokens))
    serve_http(settings, tokens.read, arguments.log_level)


if __name__ == "__main__":
    main()
