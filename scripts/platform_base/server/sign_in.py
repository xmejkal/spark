"""The table of sign-in ways of a served app (specs/auth/design.md, step 6). `SignInWay` is the Strategy, `BearerWay` and
`OAuthWay` its members, `WAYS` the built-in table of the port `sign_in` (platform_base/ports.py, which also reads the ways
of other packages), and `SignInSettings` the one place a run's sign-in settings are read. `--auth` lists the table. How a person proves who they are (Google, passkeys, company SSO) is not here: that is the login service's
part, and every way below only checks what reaches the server. Guide: docs/auth.md."""

import shutil
from dataclasses import dataclass

from platform_base import ports
from platform_base.server.token_store import KeychainToken, key_place
from platform_base.server.tunnels import PROXY_NOT_ONLINE, Tunnel, tunnel_class


class SignInWay(ports.Adapter):
    """Strategy: one way a caller signs in to an app served over HTTP. `settings` maps each flag it reads (with no `--`) to
    its help; `serve_app`'s parser adds them. `fixed_host` says that its tokens name the server's host, so the tunnel's
    host must not change; `keeps_path` that the secret path is kept over restarts; `guard` which online
    service serves it: "token" (the bearer token and a secret path) or "resource" (an OAuth protected resource at /mcp)."""

    fixed_host = keeps_path = False
    guard = "token"

    def prepared(self, given, refuse):
        """None to guard with the bearer token; else a function that makes the guard of a public host. Work that can fail
        (fetching keys) runs here, before any tunnel starts, and a failure goes to `refuse`."""
        return None


class BearerWay(SignInWay):
    """Strategy: a bearer token kept in the safe place of the system, behind a secret path (the default)."""

    name = "bearer"
    summary = "the bearer token that this computer keeps (default)"
    cost, where = "free", "mac"
    keeps_path = True

    def probe(self):
        place = key_place("app-mcp")
        if isinstance(place, KeychainToken) and not shutil.which("security"):
            return "fail", "no security command: the bearer token is kept in the macOS Keychain"
        return "pass", "the bearer token is kept in %s" % place.kind


class OAuthWay(SignInWay):
    """Strategy: an OAuth 2.1 access token from an outside authorization server, such as WorkOS AuthKit (server/oauth.py)."""

    name = "oauth"
    summary = ("an OAuth 2.1 access token of --issuer (needs a host that does not change: --online on --tunnel funnel, or --http "
               "behind the proxy tunnel)")
    settings = {"issuer": "with --auth oauth: the authorization server's issuer URL (https), such as your AuthKit domain"}
    cost, where = "free-tier", "mac"
    fixed_host = True
    guard = "resource"

    def refusal(self, given):
        tunnel = (tunnel_class(given.tunnel) or Tunnel) if given.tunnel else None  # a name that no tunnel has is refused as one with a changing host
        if not ((given.online or given.http) and given.values.get("issuer")):
            return "--auth oauth is for --online or --http, with --issuer"
        if given.http and tunnel and tunnel.starts:
            return ("--http --auth oauth needs the proxy tunnel (<APP>_TUNNEL_USE=proxy and <APP>_TUNNEL_PUBLIC_URL): a token "
                    "names the server's host, so the host must not change")
        if given.online and tunnel and not tunnel.starts:
            return PROXY_NOT_ONLINE
        if given.online and tunnel and not tunnel.fixed_host:
            return "--auth oauth needs --tunnel funnel: a token names the server's host, so the host must not change"
        return None

    def prepared(self, given, refuse):
        from platform_base.server.oauth import discover, resource_for
        issuer = given.values["issuer"]
        try:
            keys = discover(issuer)
        except ValueError as refused:
            return refuse(str(refused))
        return lambda host, page=None: resource_for(host, issuer, keys, page)


DEFAULT = BearerWay.name
WAYS = {way.name: way for way in (BearerWay, OAuthWay)}


@dataclass(frozen=True)
class SignInSettings:
    """Value: the sign-in settings of one run, read in one place: its way, the values of every way's settings, whether it
    goes online, the tunnel it named (None when the app's own setting picks it), and whether it serves `--http`."""

    way: SignInWay
    values: dict
    online: bool
    tunnel: "str | None"
    http: bool = False

    @property
    def use(self):
        """The name of the way, as in the `PortSettings` that the adapters of the other ports get."""
        return self.way.name

    def refusal(self):
        """The one sentence that refuses these settings, or None. A setting of another way names its owner."""
        for name, value in self.values.items():
            owner = ports.owner_of("sign_in", name)
            if value is not None and owner != self.way.name:
                return "--%s is for --auth %s only" % (name, owner)
        return self.way.refusal(self)

    def prepared(self, refuse):
        return self.way.prepared(self, refuse)


def settings_of(arguments):
    """The `SignInSettings` of parsed `arguments`, with the way that `auth` names made (the default when it names none).
    An `auth` in no table is a ValueError that lists the names there are: the parser offers only the table, so only an
    app's own `main` can pass another."""
    values = {name: getattr(arguments, name, None) for way in WAYS.values() for name in way.settings}
    way = ports.pick("sign_in", ports.PortSettings(getattr(arguments, "auth", None)))
    return SignInSettings(way, values, bool(getattr(arguments, "online", False)),
                          getattr(arguments, "tunnel", None), bool(getattr(arguments, "http", False)))


def auth_help():
    """The help of `--auth`: each way of the table, in one line."""
    return "with --online: who may call. " + "; ".join("%s: %s" % (way.name, way.summary) for way in WAYS.values())
