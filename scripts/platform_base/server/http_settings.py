"""The address of an app's server over Streamable HTTP, with no SDK: the loopback names, the secret path and the URLs. A tunnel
is how a client on the internet reaches it, and two guards stand against it: the secret path and the bearer token
(`authenticator`). The SDK's Host check is a DNS-rebinding guard, not a tunnel guard. From spark's `servers/mcp/http_settings.py`."""

import re
import secrets

#: The names of this machine that a server binds to with no proxy in front.
LOOPBACK = ("127.0.0.1", "localhost", "::1")
#: Every IPv4 address of the machine, never `::`: only behind OAuth sign-in, on a host whose proxy ends TLS (`command.bind_of`).
ALL = "0.0.0.0"
#: The SDK's own loopback list, which `allowed_hosts` extends. A tunnel adds its host and no Origin: claude.ai sends none.
LOOPBACK_HOSTS = ["127.0.0.1:*", "localhost:*", "[::1]:*"]
LOOPBACK_ORIGINS = ["http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*"]


def netloc(host, port):
    """`host:port`, with an IPv6 host in brackets."""
    return "%s:%d" % ("[%s]" % host if ":" in host else host, port)


def named_host(text):
    """One host as a browser sends it in `Host` (`name` or `name:port`, with no 443), else a ValueError: a pattern such as
    `name:*` would let more than one host in."""
    host = text.lower()
    host = host[:-4] if host.endswith(":443") else host
    if not re.fullmatch(r"[a-z0-9]([a-z0-9.-]*[a-z0-9])?(:[0-9]{1,5})?", host):
        raise ValueError("%r is not one host: give a name such as mac.example.ts.net, with :PORT when it is not 443" % text)
    return host


class HttpTransportSettings:
    """Value: where the HTTP server listens, which host names it answers to and the secret in its path."""

    def __init__(self, host="127.0.0.1", port=3917, allowed_hosts=(), secret=None):
        self.host, self.port, self.extra_hosts = host, port, tuple(allowed_hosts)
        self.secret = secrets.token_urlsafe(24) if secret is None else secret

    @property
    def path(self):
        return "/" + self.secret + "/mcp"

    def local_url(self):
        return "http://%s%s" % (netloc(self.host, self.port), self.path)

    def connector_url(self, host):
        return "https://%s%s" % (host, self.path)
