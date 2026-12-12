"""The rules of the MCP server's second transport, Streamable HTTP (P1451), with no SDK: `McpRunPolicy` holds the rules of a
call, this holds the rules of the address. It serves loopback only: a tunnel is how claude.ai reaches it. Two guards
stand against a tunnel: the secret path (new on each start unless the caller gives one: `--online` keeps its own), and the bearer token (`authenticator`, P1581). The SDK's Host check
is a DNS-rebinding guard, not a tunnel guard."""

import os
import secrets
import shlex
from pathlib import Path

from spark.records import store
from spark.records.brief import has_brief

from spark_mcp import CHECKOUT
from spark_mcp.policy import is_project

#: The SDK's own loopback list (mcp/server/lowlevel/server.py), which `allowed_hosts` extends.
LOOPBACK_PATTERNS = ["127.0.0.1:*", "localhost:*", "[::1]:*"]
#: The SDK's loopback origins. A tunnel host adds none: claude.ai sends no Origin (the spike P1449).
LOOPBACK_ORIGINS = ["http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*"]
#: A start on one project (`--web`, `--http`, `--online`) with no `--project` (P1687, P1943): the start's flag, twice.
NO_PROJECT = "%s needs --project: the folder of a spark project, one that init_project.py set up, for example: %s --project <folder>"
#: A start on a folder with neither the brief nor requirements.json (P1842): the flag and the line that sets it up.
NO_SPARK_PROJECT = "%s: the --project folder is no spark project yet: it holds no .spark/project.json and no requirements.json. Set it up with: %s"
#: A start on the home folder or one above it, the store, or spark's checkout (P1842): a place that is no one project.
NOT_ONE_PROJECT = "%s: the --project folder is %s, which is no one project's folder: name the folder of a project, or make one with: %s"
#: A start on a folder that is not on the store's list of projects (decision 15): the flag and the line that lists it.
NOT_LISTED = "%s: the --project folder is not on the store's list of projects; list it with: %s"


def netloc(host, port):
    """`host:port`, with an IPv6 host in brackets."""
    return "%s:%d" % ("[%s]" % host if ":" in host else host, port)


class HttpTransportSettings:
    LOOPBACK = ("127.0.0.1", "localhost", "::1")

    def __init__(self, host="127.0.0.1", port=3917, allowed_hosts=(), secret=None):
        self.host = host
        self.port = port
        self.extra_hosts = tuple(allowed_hosts)
        self.secret = secrets.token_urlsafe(24) if secret is None else secret

    def refusal(self):
        """None for a loopback host, else the one sentence that says why no other address is served."""
        if self.host in self.LOOPBACK:
            return None
        return ("spark's MCP server binds only to 127.0.0.1, localhost or ::1. Its tunnel is the way in, so it serves no other address. "
                "Run a tunnel to reach it from claude.ai (servers/mcp/README.md)")

    @property
    def path(self):
        return "/" + self.secret + "/mcp"

    def allowed_hosts(self):
        return LOOPBACK_PATTERNS + list(self.extra_hosts)

    def allowed_origins(self):
        return list(LOOPBACK_ORIGINS)

    def _netloc(self):
        return netloc(self.host, self.port)

    def local_url(self):
        return "http://%s%s" % (self._netloc(), self.path)

    def connector_url(self, host):
        return "https://%s%s" % (host, self.path)

    def web_hosts(self):
        """The Host values that a `--web` start lets in (P1687): the loopback names on its own port only."""
        return ["%s:%d" % (name, self.port) for name in ("127.0.0.1", "localhost", "[::1]")]

    def web_origins(self):
        """The Origins that a `--web` start lets in: its own page's, so a page on another loopback port is another site."""
        return ["http://" + host for host in self.web_hosts()]

    def web_url(self, token):
        """The address a `--web` start opens: the token in the fragment, which a browser sends to no server, log or Referer."""
        return "http://%s/#%s" % (self._netloc(), token)

    def web_start_line(self, token, shown, opened, url_file=None):
        """`(line, stops)`, the start line of `--web` and whether the start stops with 2 (P1819). The address carries its token only when `shown`
        (stderr is a terminal), as --online shows its URL, so no agent's transcript keeps it; with `url_file` it is written there instead and never shown;
        else the line holds the address alone and says whether the browser opened with the token. Nothing can reach the page when it did not: the start stops."""
        if url_file is not None:
            return "spark in a browser: open the address in %s. It holds this start's token and is private to you. Ctrl-C stops the server." % url_file, False
        if shown:
            return "spark in a browser: %s (the token in it is this start's; Ctrl-C stops the server)" % self.web_url(token), False
        bare = self.web_url(token).partition("#")[0]
        if opened:
            return ("spark in a browser: %s opened in your browser with this start's token, which is not shown here, so no transcript keeps it "
                    "(Ctrl-C stops the server)" % bare), False
        return ("spark in a browser: the browser did not open %s, and the token is shown only in a terminal: start --web in your own terminal, "
                "or add --url-file PATH and open the address in that file" % bare), True


class OneProject:
    """The one project of a start of `flag` (`--web`, `--http` or `--online`, P1687, P1943): `folder`, resolved once (None with no `--project`), and
    `refusal()`, the one sentence that stops the start, or None. The project holds its brief (`has_brief`) or requirements.json (`is_project`, the policy's own check) and is on the
    store's list of projects (decision 15), else the refusal names the `init_project.py` line. It is never the home folder or one above it, the store or
    spark's checkout (P1842)."""

    def __init__(self, given, flag):
        self.folder = None if given is None else Path(given).expanduser().resolve()
        self.flag = flag

    def refusal(self):
        if self.folder is None:
            return NO_PROJECT % (self.flag, self.flag)
        shared = self._shared_place()
        if shared:
            return NOT_ONE_PROJECT % (self.flag, shared, self._init_line("<new folder>"))
        if not (is_project(self.folder) or has_brief(self.folder)):
            return NO_SPARK_PROJECT % (self.flag, self._init_line())
        try:
            listed = store.find_listed_name(self.folder)
        except store.StoreError as broken:
            return "%s: %s" % (self.flag, broken)
        if listed is None:
            return NOT_LISTED % (self.flag, self._init_line())
        return None

    def _init_line(self, folder=None):
        return shlex.join([str(CHECKOUT / "scripts" / "init_project.py"), "--project", str(self.folder) if folder is None else folder])

    def _shared_place(self):
        """The name of the place that the folder is or lies above (the home folder, the store, spark's checkout), or None."""
        for name, place in (("the home folder or above it", Path.home()), ("the store or above it", store.home()), ("spark's checkout or above it", CHECKOUT)):
            if any(self._same(self.folder, each) for each in (place.resolve(), *place.resolve().parents)):
                return name
        return None

    @staticmethod
    def _same(folder, other):
        """Whether both are one folder by file identity, so a path in another case on a case-insensitive file system is the same; False when one is missing."""
        try:
            return os.path.samefile(folder, other)
        except OSError:
            return False
