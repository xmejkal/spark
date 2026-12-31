"""The two jobs of a start that an app with servers of its own runs from its own `main`: the Keychain's (`keychain_job`) and the
tunnel's (`OnlineJob`). `serve_app` in `command` runs them too. The standard library only, until the sign-in way needs more."""

import os
import sys

from platform_base import ports
from platform_base.server import sign_in
from platform_base.server.online import OAuthOnline, OnlineService, OnlineStopper, chosen_tunnel, kept_log, not_for_online, tunnel_of
from platform_base.server.token_commands import TokenMaker, make_path
from platform_base.server.token_store import PATH_ACCOUNT, KeychainToken, web_keeper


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
            web_token = web_keeper(names)  # one that --keep-token kept ends too
            try:
                web_token.delete()
                left = web_token.read() is not None
            except OSError:
                left = True
            if left:
                print("The web page's token is still kept: it could not be removed.", file=out)
        sys.exit(maker.revoke(out) or int(left))
    if arguments.make_path:
        sys.exit(make_path(names, KeychainToken(names.service, account=PATH_ACCOUNT), out))


class OnlineJob:
    """Service: `--online` of an app, `names`'s: its token store `tokens`, its state file `state`, and `out` for what it says. An app's own
    `main` runs one with its own server. `calls`: that server notes each call (`state.called`), so `online status` can say when the last one was."""

    def __init__(self, names, tokens, state, out, calls=False):
        self.names, self.tokens, self.state, self.out, self.calls = names, tokens, state, out, calls

    def run(self, arguments, serve, settings, refuse=sys.exit):
        """Start the tunnel of `arguments` (else the app's setting), serve `serve(settings, read_token)` behind it for
        `arguments.minutes` (60 when none, no end with `no_limit`) and exit with the run's code. With no tunnel, `refuse` gets the sentence and nothing
        starts: an app's own `main` passes its parser's `error`."""
        names = self.names
        tunnel = chosen_tunnel(arguments.tunnel, os.environ, names.tunnel_variable)
        if tunnel is None:
            return refuse("%s names no tunnel: use one of %s" % (names.tunnel_variable, ", ".join(sorted(ports.members("tunnel")))))
        way = sign_in.settings_of(arguments).way
        if refused := not_for_online(tunnel, way):
            return refuse(refused)
        no_limit = getattr(arguments, "no_limit", None) is True  # an app with its own parser may not have the flag
        if no_limit and way.guard != "resource":
            return refuse("--no-limit needs --auth oauth: an address that stays on needs a sign-in")
        keeper = KeychainToken(names.service, account=PATH_ACCOUNT) if way.keeps_path else None
        made = tunnel_of(tunnel, getattr(arguments, "tunnel_values", {}), refuse, getattr(arguments, "page", None) is True)
        if made is None:
            return None
        service = {"token": OnlineService, "resource": OAuthOnline}[way.guard](names, made, self.tokens, serve, self.state, OnlineStopper(self.state), path_keeper=keeper)
        service.kept = {"page": getattr(arguments, "page", None) is True, **({"calls": True} if self.calls else {})}
        with kept_log(self.state, self.out) as out:
            sys.exit(service.run(settings, None if no_limit else arguments.minutes or 60, out))
