"""The SDK's low-level server over stdio, or with `--http` over Streamable HTTP on one project (P1451, P1943), or with `--web` for a browser on
one project (P1687). It wires `calls` to the SDK and holds no logic. Stdout carries protocol frames only: every diagnostic goes to stderr."""

import argparse
import functools
import os
import secrets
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
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

from spark.core.text_style import is_terminal
from spark.records import store
from spark_mcp import spark_calls as calls
from spark_mcp.authenticator import AuthMiddleware, BearerToken
from spark_mcp.http_settings import LOOPBACK_HOSTS, LOOPBACK_ORIGINS
from spark_mcp.names import NAMES
from spark_mcp.online import TUNNELS, OnlineService, OnlineStopper, chosen_tunnel
from spark_mcp.start_rules import OneProject, StartSettings, online_state
from spark_mcp.token_commands import TokenMaker, make_path, ignored_variable_line, start_refusal
from spark_mcp.token_store import PATH_ACCOUNT, KeychainToken, TokenStore


#: MCP's code for a resource that is not there (the spec's "resource not found"), not the SDK's 0 for any other error.
RESOURCE_NOT_FOUND = -32002


async def list_tools(ctx, params, make_policy=calls.McpRunPolicy):
    """`make_policy` is the host's: McpRunPolicy for stdio, a `calls.HttpPolicy` for --http and --online (P1942, P1943), a `--web` start's `calls.WebPolicy` (P1687)."""
    return types.ListToolsResult(tools=[types.Tool.model_validate(tool) for tool in calls.listed(make_policy)])


#: Whether a tool call runs in the main thread now (`call_tool`): a SIGTERM interrupts only then (`on_quit`).
calling = False


async def call_tool(ctx, params, make_policy=calls.McpRunPolicy):
    """One call under the host's `make_policy`. Stdio's and --http's (and --online's, an `HttpPolicy`) call `result_of` with their `make_policy`, in the main
    thread with `calling` set (P1661, P1942). A `--web` start runs each call in a worker thread (P1690, decision 13), so a build of 72 s holds
    no other request: a read answers at once, and `ProjectWriteLock` refuses a second write."""
    global calling
    if isinstance(make_policy, calls.WebPolicy):
        texts, envelope, is_error = await anyio.to_thread.run_sync(calls.web_result_of, params.name, params.arguments, make_policy)
    else:
        try:
            calling = True
            texts, envelope, is_error = calls.result_of(params.name, params.arguments, make_policy)
        finally:
            calling = False
    return types.CallToolResult(content=[types.TextContent(text=text) for text in texts], structured_content=envelope, is_error=is_error)


async def list_resources(ctx, params):
    return types.ListResourcesResult(resources=[types.Resource(uri=uri, name="spark viewer", mime_type=calls.APP_MIME, meta=calls.APP_META)
                                                for uri in dict.fromkeys(calls.APP_FOR.values())])


async def read_resource(ctx, params):
    uri = str(params.uri)
    try:
        html = calls.app_html(uri)
    except ValueError as unknown:
        raise MCPError(RESOURCE_NOT_FOUND, str(unknown)) from unknown
    return types.ReadResourceResult(contents=[types.TextResourceContents(uri=uri, mime_type=calls.APP_MIME, text=html, meta=calls.APP_META)])


def make_server(make_policy=calls.McpRunPolicy):
    """The one server of every job; a `--web` start passes its `make_policy` (P1687)."""
    return Server("spark", on_list_tools=functools.partial(list_tools, make_policy=make_policy),
                  on_call_tool=functools.partial(call_tool, make_policy=make_policy),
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


def http_app(server, settings, hosts, origins, **transport):
    """The SDK's Streamable HTTP app of `server` on `settings.host`, with the Host and Origin checks on `hosts` and `origins`: the one
    builder of --http and --web, which differ by their path, their lists and `transport` (P1687)."""
    security = TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=hosts, allowed_origins=origins)
    return server.streamable_http_app(transport_security=security, host=settings.host, **transport)


def serve_http(settings, read_token, project, log_level="warning", announce=True, graceful_seconds=None):
    """Serve the server of `project` alone (`calls.HttpPolicy`, P1943) over Streamable HTTP on the loopback address, at the secret path and behind
    the bearer token (P1581).
    The access log stays off, because it prints the path. The Authenticator is the seam: OAuth will replace `BearerToken` here.
    `--online` (P1752) passes `announce=False`, because it shows the connector URL itself and only to a terminal, and `graceful_seconds`, the
    time a stop waits for open connections (uvicorn's timeout_graceful_shutdown), because an open event stream would hold it for good."""
    app = http_app(make_server(make_policy=calls.HttpPolicy(project)), settings, LOOPBACK_HOSTS + list(settings.extra_hosts), list(LOOPBACK_ORIGINS), streamable_http_path=settings.path)
    if announce:
        print("spark MCP, Streamable HTTP. Local URL: %s (token: set)" % settings.local_url(), file=sys.stderr)
        for host in settings.extra_hosts:
            print("Connector URL for claude.ai: %s" % settings.connector_url(host), file=sys.stderr)
        sys.stderr.flush()
    uvicorn.run(AuthMiddleware(app, BearerToken(read_token)), host=settings.host, port=settings.port, access_log=False, log_level=log_level,
                timeout_graceful_shutdown=graceful_seconds)


def page(request):
    """The App's bundle, the file Claude Desktop shows as APP_URI, its body marked as a page (P1730): no data, no path and no token."""
    return HTMLResponse(calls.web_html())


def progress(request, make_policy):
    """The build's stage rows (P1700): `{"state": "none" | "running" | "ended", "stages": [...]}`, behind the start's token."""
    return JSONResponse(calls.web_progress(make_policy))


def serve_web(settings, project, log_level="warning", url_file=None):
    """Serve spark's journey to a browser (P1687, P1688): the bundle at `/`, and the same server at /mcp, stateless and JSON, on
    every tool (deploy as its dry run) for `project` alone (`calls.WebPolicy`), behind a token made for this start, which goes in the address's fragment.
    Host and Origin are the start's own port. The port is bound before the browser opens, so the page's first request waits for it."""
    token = secrets.token_urlsafe(32)
    policy = calls.WebPolicy(project)
    app = http_app(make_server(make_policy=policy), settings, settings.web_hosts(), settings.web_origins(), streamable_http_path="/mcp",
                   json_response=True, stateless_http=True, custom_starlette_routes=[
                       Route("/", page, methods=["GET"]), Route("/progress", functools.partial(progress, make_policy=policy), methods=["GET"])])
    family = socket.AF_INET6 if ":" in settings.host else socket.AF_INET
    try:
        bound = socket.create_server((settings.host, settings.port), family=family)
    except OSError as taken:
        parser().error("--web cannot listen on port %d: %s" % (settings.port, taken.strerror))
    url = settings.web_url(token)
    shown = is_terminal(sys.stderr)
    if url_file is not None:
        try:
            store.write_file(url_file, url + "\n", private=True)  # the one place the token goes besides a terminal; no browser opens
        except (OSError, store.StoreError) as unwritten:
            parser().error("--url-file cannot write %s: %s" % (url_file, unwritten))
    opened = url_file is None and webbrowser.open(url)
    line, stops = settings.web_start_line(token, shown, opened, url_file)
    print(line, file=sys.stderr)
    sys.stderr.flush()
    if stops:
        sys.exit(2)
    config = uvicorn.Config(AuthMiddleware(app, BearerToken(token), open_paths=("/",)), access_log=False, log_level=log_level)
    uvicorn.Server(config).run(sockets=[bound])


def positive_int(text):
    if not text.isdigit() or int(text) < 1:
        raise argparse.ArgumentTypeError("%r is not a whole number of 1 or more" % text)
    return int(text)


def parser():
    built = argparse.ArgumentParser(prog="python -m spark_mcp", description="spark's MCP server. With no flag it serves stdio, the entry of "
                                     "Claude Desktop and Claude Code.")
    one_job = built.add_mutually_exclusive_group()
    one_job.add_argument("--http", action="store_true", help="serve Streamable HTTP on 127.0.0.1 instead of stdio, for the one project of --project, which every "
                        "call reaches alone, at a secret path that changes on each start and is printed once to stderr, and only with the bearer token (make it with --make-token); "
                        "%s are served as their dry runs only (P1942)" % " and ".join(sorted(calls.HTTP_DRY_ONLY)))
    one_job.add_argument("--web", action="store_true", help="serve spark's journey to a browser on 127.0.0.1, for the one project of "
                        "--project: every served tool (%s as their dry runs only), from where the project stands (show-flow) to the board and the "
                        "firmware check; opens http://127.0.0.1:PORT/#TOKEN, with a token made for this start (no Keychain token), shown on stderr only in a "
                        "terminal (see --url-file)" % " and ".join(sorted(calls.HTTP_DRY_ONLY)))
    one_job.add_argument("--online", action="store_true", help="start the tunnel (--tunnel) to the port and "
                        "serve --http behind it on the one project of --project, in one process: needs a token (--make-token), puts the connector URL on the clipboard and in a "
                        "0600 file in the store, and shows it on stderr only in a terminal; stops at the time limit, on Ctrl-C, or with --online-stop")
    one_job.add_argument("--online-stop", action="store_true", help="stop the --online run that is on: its tunnel first, then its local server")
    one_job.add_argument("--make-path", action="store_true", help="make a new secret path for --online and keep it in the macOS Keychain. "
                        "Then remove claude.ai's connector and add it again")
    one_job.add_argument("--make-token", action="store_true", help="make a new bearer token, keep it in the macOS Keychain, show it once and "
                        "copy it; only in a terminal (the environment variable SPARK_MCP_TOKEN, a token of 32 or more characters, wins over the Keychain; "
                        "it is for a test or an automated run only)")
    one_job.add_argument("--revoke-token", action="store_true", help="remove the token from the Keychain; --http then refuses to start, and a running --http server refuses within about 5 seconds")
    built.add_argument("--project", help="with --web, --http or --online: the folder of a spark project (init_project.py set it up, or it holds "
                       "requirements.json), on the store's list. The server serves it alone")
    built.add_argument("--url-file", metavar="PATH", help="with --web: write the address with this start's token to PATH (mode 0600) and never to stderr; no "
                       "browser opens, and the caller opens the address. Without it the token is shown on stderr only in a terminal, else the browser "
                       "opens with it, or the start stops with 2")
    built.add_argument("--minutes", type=positive_int, help="with --online: how long it stays online (default: 60)")
    built.add_argument("--tunnel", choices=sorted(TUNNELS), help="with --online: the tunnel (default: the setting SPARK_MCP_TUNNEL, else localhost.run). funnel is Tailscale "
                       "Funnel, with a fixed host, so a claude.ai connector is added once (needs Tailscale signed in and Funnel on). "
                       "localhost.run is free with no account, and its host is new on each start")
    built.add_argument("--host", default="127.0.0.1", help="the address to bind (default: 127.0.0.1; only 127.0.0.1, localhost and ::1 are served)")
    built.add_argument("--port", type=int, default=3917, help="the port (default: 3917)")
    built.add_argument("--allow-host", action="append", default=[], dest="allowed_hosts", metavar="HOST",
                        help="a tunnel's host that the Host check lets in, exactly (repeatable), such as abc.lhr.life")
    built.add_argument("--log-level", default="warning", help=argparse.SUPPRESS)  # for tests only: info makes uvicorn print its access lines
    return built


def main(argv=None):
    arguments = parser().parse_args(argv)
    tokens = TokenStore.of(NAMES)
    if arguments.make_token or arguments.revoke_token:
        job = TokenMaker(NAMES, KeychainToken(NAMES.service), os.environ)
        sys.exit(job.make(sys.stderr) if arguments.make_token else job.revoke(sys.stderr))
    if arguments.make_path:
        sys.exit(make_path(NAMES, KeychainToken(NAMES.service, account=PATH_ACCOUNT), sys.stderr))
    if arguments.project is not None and not (arguments.web or arguments.http or arguments.online):
        parser().error("--project is refused unless --web, --http or --online")
    if arguments.url_file is not None and not arguments.web:
        parser().error("--url-file is for --web only")
    if arguments.online_stop:
        sys.exit(OnlineStopper(online_state()).stop(sys.stderr))
    if (arguments.minutes is not None or arguments.tunnel is not None) and not arguments.online:
        parser().error("--minutes and --tunnel are for --online only")
    if not (arguments.http or arguments.web or arguments.online):
        anyio.run(serve_stdio)
        return
    settings = StartSettings(host=arguments.host, port=arguments.port, allowed_hosts=arguments.allowed_hosts)
    if settings.refusal():
        parser().error(settings.refusal())
    if arguments.web:
        if arguments.allowed_hosts:
            parser().error("--web serves no tunnel, so --allow-host is for --http only")
    if arguments.online and arguments.allowed_hosts:
        parser().error("--online reads its tunnel's host, so --allow-host is for --http only")
    project = OneProject(arguments.project, "--web" if arguments.web else "--online" if arguments.online else "--http")
    if project.refusal():  # before any Keychain read and before a tunnel starts (P1943)
        parser().error(project.refusal())
    if arguments.web:
        if arguments.url_file is not None and store.inside_git(Path(arguments.url_file).resolve()):
            parser().error("--url-file %s is inside a git work tree, where its token could be committed: name a path outside it" % arguments.url_file)
        serve_web(settings, str(project.folder), arguments.log_level, arguments.url_file)
        return
    if ignored_variable_line(NAMES, os.environ):
        print(ignored_variable_line(NAMES, os.environ), file=sys.stderr)
    if arguments.online:
        stopper = OnlineStopper(online_state())
        name = chosen_tunnel(arguments.tunnel, os.environ, NAMES.tunnel_variable)
        if name is None:
            parser().error("%s names no tunnel: use one of %s" % (NAMES.tunnel_variable, ", ".join(sorted(TUNNELS))))
        serve = functools.partial(serve_http, project=str(project.folder), announce=False, graceful_seconds=5)
        service = OnlineService(NAMES, TUNNELS[name](), tokens, serve, online_state(), stopper, path_keeper=KeychainToken(NAMES.service, account=PATH_ACCOUNT))
        sys.exit(service.run(settings, arguments.minutes or 60, sys.stderr))
    if start_refusal(tokens, NAMES):
        parser().error(start_refusal(tokens, NAMES))
    serve_http(settings, tokens.read, str(project.folder), arguments.log_level)


if __name__ == "__main__":
    main()
