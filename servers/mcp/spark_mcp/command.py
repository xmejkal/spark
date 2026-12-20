"""One call gives an app every way in: `serve_app(catalogue, outside_for, policy, "my-app")` is the whole `__main__` of its server. With
no flag it serves stdio; the flags give the web page, HTTP, the tunnel, the token jobs and the app's map. Needs `platform-base[server]` to serve; the
token jobs and `--online-stop` need the standard library only."""

import argparse
import json
import os
import secrets
import socket
import sys
from pathlib import Path

from spark.base.memory.store import home_of
from spark_mcp.http_settings import LOOPBACK, HttpTransportSettings, named_host
from spark_mcp.online import STATE_FILE, TUNNELS, Funnel, OAuthOnline, OnlineService, OnlineState, OnlineStopper, chosen_tunnel
from spark_mcp.token_commands import TokenMaker, ignored_variable_line, make_path, start_refusal
from spark_mcp.token_store import PATH_ACCOUNT, WEB_ACCOUNT, AppNames, KeychainToken, TokenStore

#: A day: a longer run is a server, not a while online (and a huge number overflows the watcher's wait).
MAX_MINUTES = 1440


def minutes(text):
    if not text.isdigit() or not 1 <= int(text) <= MAX_MINUTES:
        raise argparse.ArgumentTypeError("%r is not a whole number from 1 to %d" % (text, MAX_MINUTES))
    return int(text)


def parser(app):
    built = argparse.ArgumentParser(description="%s's MCP server. With no flag it serves stdio, for Claude in the app and the terminal." % app)
    job = built.add_mutually_exclusive_group()
    job.add_argument("--web", action="store_true", help="the web page on 127.0.0.1, with a token made for this start (see --keep-token)")
    job.add_argument("--http", action="store_true", help="Streamable HTTP behind the bearer token, for your own tunnel or proxy")
    job.add_argument("--agent", action="store_true", help="the app's agent on this computer: the person's other apps can ask it over A2A for the Operations that name the role `agent`")
    job.add_argument("--online", action="store_true", help="start a tunnel and serve HTTP behind it: THIS OPENS THIS MACHINE TO THE INTERNET")
    job.add_argument("--online-stop", action="store_true", help="stop the --online run that is on: its tunnel first, then its server")
    job.add_argument("--map", action="store_true", help="print what the app can do as JSON: each Operation, the notes it serves and where it shows")
    job.add_argument("--version", action="store_true", help="print as JSON which platform this app runs: version, commit and modules")
    job.add_argument("--make-token", action="store_true", help="make a new bearer token, keep it in the macOS Keychain and show it once (terminal only)")
    job.add_argument("--revoke-token", action="store_true", help="remove the token from the Keychain")
    job.add_argument("--make-path", action="store_true", help="make a new secret path for --online and keep it in the macOS Keychain")
    built.add_argument("--minutes", type=minutes, help="with --online: how long it stays online (default: 60, at most %d)" % MAX_MINUTES)
    built.add_argument("--tunnel", choices=sorted(TUNNELS), help="with --online: the tunnel (default: localhost.run; funnel is Tailscale Funnel)")
    built.add_argument("--url-file", help="with --web: write the address with its token to this file (0600) and open no browser")
    built.add_argument("--auth", choices=("bearer", "oauth"), default="bearer",
                       help="with --online: who may call, the bearer token (default) or an OAuth 2.1 access token of --issuer "
                            "(needs --tunnel funnel, whose host does not change)")
    built.add_argument("--issuer", help="with --auth oauth: the authorization server's issuer URL (https), such as your AuthKit domain")
    built.add_argument("--host", default="127.0.0.1", help="with --http and --online: the loopback address to bind")
    built.add_argument("--port", type=int, default=3917)
    built.add_argument("--allow-host", action="append", default=[],
                       help="with --http: a tunnel's or proxy's host that may call (repeatable); with --web: your private proxy's one host. "
                            "With --web, a Tailscale Funnel or another public tunnel on that name exposes every tool to whoever has the address")
    built.add_argument("--role", help="serve only what this role can do: the Operations that name it in their `roles`")
    built.add_argument("--keep-token", action="store_true",
                       help="with --web: keep the page's token in the macOS Keychain, so its address stays the same over restarts")
    return built


def port_free(host, port):
    """False when something else listens there: a tunnel to it would put that on the internet."""
    try:
        socket.create_server((host, port), family=socket.AF_INET6 if ":" in host else socket.AF_INET).close()
    except OSError:
        return False
    return True


def keychain_job(arguments, names, out, kept_web_token=True):
    """Run the Keychain job that `arguments` name (`--make-token`, `--revoke-token` or `--make-path`) and exit with its code, or return
    when they name none. An app's own `main` calls it too. With `kept_web_token` a revoke also ends the token that `--keep-token` kept:
    an app with no `--keep-token` passes False, so no `security` call asks for an item that is never there."""
    if arguments.make_token or arguments.revoke_token:
        maker = TokenMaker(names, KeychainToken(names.service), os.environ)
        if arguments.make_token:
            sys.exit(maker.make(out))
        left = False
        if kept_web_token:
            web_token = KeychainToken(names.service, account=WEB_ACCOUNT)  # one that --keep-token kept ends too
            web_token.delete()
            left = web_token.read() is not None
            if left:
                print("The web page's token is still in the macOS Keychain: `security` did not remove it.", file=out)
        sys.exit(maker.revoke(out) or int(left))
    if arguments.make_path:
        sys.exit(make_path(names, KeychainToken(names.service, account=PATH_ACCOUNT), out))


class OnlineJob:
    """Service: `--online` of an app, `names`'s: its token store `tokens`, its state file `state`, and `out` for what it says. An app's own
    `main` runs one with its own server."""

    def __init__(self, names, tokens, state, out):
        self.names, self.tokens, self.state, self.out = names, tokens, state, out

    def run(self, arguments, serve, settings, refuse=sys.exit):
        """Start the tunnel of `arguments` (else the app's setting), serve `serve(settings, read_token)` behind it for
        `arguments.minutes` (60 when none) and exit with the run's code. With no tunnel, `refuse` gets the sentence and nothing
        starts: an app's own `main` passes its parser's `error`."""
        names = self.names
        tunnel = chosen_tunnel(arguments.tunnel, os.environ, names.tunnel_variable)
        if tunnel is None:
            return refuse("%s names no tunnel: use one of %s" % (names.tunnel_variable, ", ".join(sorted(TUNNELS))))
        oauth = getattr(arguments, "auth", "bearer") == "oauth"
        if oauth and tunnel != Funnel.name:
            return refuse("--auth oauth needs --tunnel %s: a token names the server's host, so the host must not change" % Funnel.name)
        keeper = None if oauth else KeychainToken(names.service, account=PATH_ACCOUNT)
        service = (OAuthOnline if oauth else OnlineService)(names, TUNNELS[tunnel](), self.tokens, serve, self.state,
                                                            OnlineStopper(self.state), path_keeper=keeper)
        sys.exit(service.run(settings, arguments.minutes or 60, self.out))


def oauth_of(arguments, refuse):
    """None for `--auth bearer`; for `--auth oauth`, the function that makes the `OAuthResource` of a public host, with the
    keys found in `--issuer`'s metadata now, before any tunnel starts. A bad issuer goes to `refuse` in one sentence."""
    if arguments.auth != "oauth":
        return None
    from spark_mcp.oauth import discover, resource_for
    try:
        keys = discover(arguments.issuer)
    except ValueError as refused:
        return refuse(str(refused))
    return lambda host: resource_for(host, arguments.issuer, keys)


def http_server(app, name, declared, oauth=None):
    """`serve(settings, read_token)` of the app `(catalogue, outside_for, policy)`: behind the bearer token, or with `oauth`
    behind the OAuthResource of the settings' public host."""
    from spark_mcp.http import serve_http

    def serve(settings, read_token):
        guard = read_token if oauth is None else oauth(settings.extra_hosts[0])
        serve_http(*app, guard, settings.secret, name, settings.extra_hosts, settings.host, settings.port, **declared)
    return serve


def state_of(name, store, stops):
    """Where an --online run writes its state; a run that `stops` also looks where one from before `home_of` wrote it."""
    state = OnlineState(Path(store or home_of(name)).expanduser() / STATE_FILE)
    if stops and store is None and not state.path.exists():
        old = OnlineState(Path.home() / ".local" / "share" / name / STATE_FILE)
        state = old if old.path.exists() else state
    return state


def arguments_of(app, argv):
    """(the parser, the arguments). A flag that the job ignores is refused: `--http --minutes 30` would else run with no time limit."""
    built = parser(app)
    arguments = built.parse_args(argv)
    if (arguments.minutes is not None or arguments.tunnel is not None) and not arguments.online:
        built.error("--minutes and --tunnel are for --online only")
    if arguments.url_file is not None and not arguments.web:
        built.error("--url-file is for --web only")
    if arguments.keep_token and not arguments.web:
        built.error("--keep-token is for --web only")
    if arguments.allow_host and not (arguments.http or arguments.web):
        built.error("--allow-host is for --http and --web only")
    if arguments.web and arguments.allow_host:
        if len(arguments.allow_host) > 1:
            built.error("--web takes one --allow-host only")
        try:
            named_host(arguments.allow_host[0])
        except ValueError as refused:
            built.error(str(refused))
    if arguments.auth == "oauth" and not (arguments.online and arguments.issuer):
        built.error("--auth oauth is for --online, with --issuer")
    if arguments.auth == "oauth" and arguments.tunnel not in (None, "funnel"):
        built.error("--auth oauth needs --tunnel funnel: a token names the server's host, so the host must not change")
    if arguments.issuer is not None and arguments.auth != "oauth":
        built.error("--issuer is for --auth oauth only")
    if arguments.agent and arguments.role is None:
        arguments.role = "agent"  # other apps get only what this app opens to them
    if arguments.role is not None and (arguments.make_token or arguments.revoke_token or arguments.make_path or arguments.online_stop
                                       or arguments.version):
        built.error("--role is for a job that serves, and for --map")
    return built, arguments


def agent_too(app, name, declared, out):
    """Start the agent of the app `(catalogue, outside_for, policy)` beside the server that runs next. Without the extra `a2a` the app works as before, and `out` says what is missing."""
    from spark_mcp.roles import for_role
    catalogue, outside_for, policy = app
    try:
        opened, kept = for_role(catalogue, declared, "agent")
    except ValueError:
        return print("The agent of %s does not run: no Operation names the role `agent`, so there is nothing to open." % name, file=out)
    try:
        from spark_mcp.agent import agent_beside
    except ImportError as missing:
        return print("The agent of %s does not run: it needs the extra `platform-base[a2a]` (%s)." % (name, missing), file=out)
    agent_beside(opened, outside_for, policy, name, **kept)


def serve_app(catalogue, outside_for, policy, name, store=None, argv=None, command=None, **declared):
    """Run one job of the app `name` by the command line, and exit with its code. `store` is the app's private folder, outside every git
    work tree (default `home_of(name)`); `command` is the line that the sentences name; `declared` is `Tools`'s `cards`,
    `page`, `glance`, `adds` and `app_only`. With `agent=True` in it, the page and the stdio server also run the app's agent, as `--agent` does."""
    agent = declared.pop("agent", False)
    names = AppNames(name, command)
    built, arguments = arguments_of(name, argv)
    if arguments.role is not None or arguments.map:
        from spark_mcp.calls import Tools  # an app with its own servers (spark) copies this file and not calls.py
    if arguments.role is not None:
        from spark_mcp.roles import for_role
        Tools(catalogue, outside_for, policy, **declared)  # a wrong name in `declared` is refused here, before the role cuts it away
        try:
            catalogue, declared = for_role(catalogue, declared, arguments.role)
        except ValueError as refused:
            built.error(str(refused))
    if arguments.version:
        from platform_base import running  # here for the same reason
        return print(json.dumps({"app": name, "platform": running()}, indent=2))
    if arguments.map:
        return print(json.dumps(Tools(catalogue, outside_for, policy, **declared).mapped(name), indent=2))
    state = state_of(name, store, arguments.online_stop)
    out = sys.stderr
    keychain_job(arguments, names, out)
    if arguments.online_stop:
        sys.exit(OnlineStopper(state).stop(out))
    if agent and arguments.role is None and not (arguments.http or arguments.online):
        agent_too((catalogue, outside_for, policy), name, declared, out)
    if arguments.web:
        from spark_mcp.web import serve_web
        from spark_mcp.calls import PAGE
        keeper = KeychainToken(names.service, account=WEB_ACCOUNT) if arguments.keep_token else None
        return serve_web(catalogue, outside_for, policy, name, arguments.port, arguments.url_file, page=declared.get("page", PAGE),
                         allow_host=next(iter(arguments.allow_host), None), keeper=keeper)
    if arguments.agent:
        try:
            from spark_mcp.agent import serve_agent
        except ImportError as missing:
            sys.exit("--agent needs the extra `platform-base[a2a]`: %s" % missing)
        return serve_agent(catalogue, outside_for, policy, name, **declared)
    if not (arguments.http or arguments.online):
        from spark_mcp.stdio import serve_stdio
        return serve_stdio(catalogue, outside_for, policy, name, **declared)
    if arguments.host not in LOOPBACK:  # before any tunnel starts: it would forward to another machine
        sys.exit("--host is one of %s: a tunnel or a proxy is the way in" % ", ".join(LOOPBACK))
    tokens = TokenStore.of(names)
    ignored = ignored_variable_line(names, os.environ)
    if ignored:
        print(ignored, file=out)
    serve = http_server((catalogue, outside_for, policy), name, declared, oauth_of(arguments, built.error))

    if not port_free(arguments.host, arguments.port):
        sys.exit("port %d is in use: stop what listens there (an --online run stops with --online-stop), or give --port"
                 % arguments.port)
    if arguments.online:
        OnlineJob(names, tokens, state, out).run(arguments, serve, HttpTransportSettings(arguments.host, arguments.port))
    refusal = start_refusal(tokens, names)  # --online asks this itself, before its tunnel starts
    if refusal:
        sys.exit(refusal)
    # a new path on each start, and no Keychain: it is shown once, as spark shows it, so an agent's transcript would keep it
    settings = HttpTransportSettings(arguments.host, arguments.port, arguments.allow_host, secrets.token_urlsafe(32))
    for url in [settings.local_url()] + [settings.connector_url(host) for host in settings.extra_hosts]:
        print("%s: %s (with the token)" % (name, url), file=out, flush=True)
    serve(settings, tokens.read)
