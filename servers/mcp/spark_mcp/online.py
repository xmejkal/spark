"""`--online`: one command starts a tunnel to the loopback port and serves HTTP behind it, and one stop path ends both, with no SDK.
`Tunnel` is the Strategy (`LocalhostRun`, `Funnel` (Tailscale, a fixed host) and `Proxy` (a sidecar or proxy outside, for `--http`) are its members, `TUNNELS` the built-in table of the
port `tunnel` in platform_base/ports.py), `OnlineState`
is the 0600 file that `OnlineStopper` reads from another process, and `OnlineService` runs the steps. The URL goes to the clipboard and to
the state file, and to stderr only when it is a terminal, so no agent's transcript holds it. Nothing here prints or logs the bearer token.
From spark's `servers/mcp/online.py`, with its names as parameters, and an ssh tunnel that ends its whole process group."""

import contextlib
import json
import os
import queue
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta

from spark.base import ports
from spark.core import zone_time
from spark.base.server.authenticator import no_owner
from spark_mcp.funnel import (FUNNEL_LOOPBACK, FUNNEL_OFF, FUNNEL_PORTS, NO_FUNNEL_STATUS, NO_TAILSCALE, PORT_BUSY,  # noqa: F401  as before
                                         PORT_LEFTOVER, SIGNED_OUT_STATES, TAILSCALE_SIGNED_OUT, TAILSCALE_STOPPED, funnel_port, ours,
                                         port_busy, tailscale_json)
from spark_mcp.http_settings import HttpTransportSettings, netloc
from spark_mcp.token_commands import kept_secret_path, no_token, start_refusal
from spark_mcp.token_store import end_group, run_command, write_private

#: A plain DNS name. localhost.run's output comes from outside, so its host is not trusted before it matches this.
HOST_SHAPE = re.compile(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", re.IGNORECASE)
#: The one line of localhost.run's output that names the host (pinned from a real run of 2026-12-07, step 0 of P1752).
HOST_LINE = re.compile(r"tunneled with tls termination, https://(\S*)\s*$")
STATE_FILE = "mcp-online.json"
LOG_FILE = "mcp-online.log"
#: shortcut: the log of one run stops growing at 1 MB, upgrade: rotate it when a run of months writes that much.
LOG_MOST = 1_000_000
ADDRESS = re.compile(r"\bhttps?://\S+|\b[\w-]+(?:\.[\w-]+)*\.(?:ts\.net|lhr\.life)\S*|\buser_\w+|[^\s<>]+@[^\s<>]+|(?<![\w.<])(?:~|/[^\s/\"',]+)/[^\s\"',]*", re.IGNORECASE)
STOP_SECONDS = 15
LOCAL_PORT = re.compile(r"(?:127\.0\.0\.1|localhost):(\d+)")


class TunnelError(Exception):
    """Its text is the one sentence that is shown to the person: it holds no line of the tunnel's own output."""


class OnlineStop(Exception):
    """A SIGTERM or SIGHUP to the supervisor: a normal end, not an error."""


def without_addresses(text):
    """`text` with no web address, tailnet name, login ID, mail address or path, so that a log line can stand in a chat."""
    return ADDRESS.sub("<not shown>", text)


class RunLog:
    """Adapter: a stream that writes to `shown` as before, and keeps the same words without addresses and paths in the 0600 file `path`, new at each run."""

    def __init__(self, path, shown):
        write_private(path, "")
        self.file, self.shown, self.kept = open(path, "a", encoding="utf-8", buffering=1), shown, 0  # noqa: SIM115  `close` ends it

    def write(self, text):
        self.kept += len(text)
        if self.kept <= LOG_MOST:
            with contextlib.suppress(OSError, ValueError):  # a full disk or a closed log never stops the server
                self.file.write(without_addresses(text))
        return self.shown.write(text)

    def close(self):
        self.file.close()

    def __getattr__(self, name):
        return getattr(self.shown, name)


def port_used(port):
    """True when a program of this computer answers on the loopback `port`."""
    with socket.socket() as asked:
        asked.settimeout(1)
        return asked.connect_ex(("127.0.0.1", port)) == 0


@contextlib.contextmanager
def kept_log(state, out):
    """`out`, or the RunLog around it for a new run. A run that is on keeps its own log, and a store that takes no file gets none."""
    held, screen, log = state.read(), sys.stderr, None
    if not (held and OnlineStopper(state).alive(held)):
        with contextlib.suppress(OSError, ValueError):
            log = RunLog(state.path.with_name(LOG_FILE), out)
    if log is not None and out is screen:
        sys.stderr = log  # the server's own warnings go there too
    try:
        yield log or out
    finally:
        sys.stderr = screen
        if log is not None:
            log.close()


def host_in(line):
    """The public host in one output line of localhost.run, or None."""
    found = HOST_LINE.search(line.strip())
    return found.group(1) if found and HOST_SHAPE.fullmatch(found.group(1)) else None


def command_of(pid, runner=run_command):
    """What `ps` shows as the command of `pid` (its whole line), or None when no process has that pid."""
    code, said = runner(["ps", "-p", str(pid), "-o", "command="])
    return said.strip() or None if code == 0 else None


def ps_answers(runner=run_command):
    return runner(["ps", "-p", str(os.getpid()), "-o", "command="])[0] != 127  # then `command_of` gives None for a process that runs, too


class Tunnel(ports.Adapter):
    """Strategy: one way to reach a loopback port from the internet. `record` is what another process needs to stop this tunnel.
    `program` is the command it runs, which its probe looks for."""
    name = ""
    look = ""  # the command that shows whether this tunnel is still on
    program = None

    def __init__(self, record=None):
        self.record = record

    def start(self, host, port):
        """The public host (a plain DNS name), or raises TunnelError."""
        raise NotImplementedError

    def wait(self, seconds):
        """True when the tunnel ended by itself before `seconds`, False at the limit."""
        raise NotImplementedError

    def stop(self):
        """Idempotent: stops what this instance started, or what `record` names. True when nothing of it is left on, False when it could
        not check (the caller then says so, and does not say that the tunnel is closed)."""
        raise NotImplementedError

    def probe(self):
        if not self.program:
            return "warn", "the %s tunnel names no program to look for" % self.name
        if shutil.which(self.program):
            return "pass", "the %s command is there" % self.program
        return "fail", "no %s command: the %s tunnel runs it" % (self.program, self.name)


class LocalhostRun(Tunnel):
    """Strategy: an ssh tunnel to localhost.run, with no account; its host changes at each start (the default)."""
    name = "localhost.run"
    summary = "an ssh tunnel to localhost.run, no account; a new host at each start (default)"
    cost, where, program = "free", "mac", "ssh"
    look = "ps -p <pid of ssh>"

    def __init__(self, record=None, runner=run_command, kill=os.killpg, deadline=30):
        super().__init__(record)
        self.runner, self.kill, self.deadline = runner, kill, deadline
        self.child, self.ended = None, False

    def command(self, host, port):
        return ["ssh", "-T", "-o", "ExitOnForwardFailure=yes", "-o", "ServerAliveInterval=30", "-o", "StrictHostKeyChecking=accept-new",
                "-R", "80:" + netloc(host, port), "nokey@localhost.run"]

    def start(self, host, port):
        try:
            self.child = subprocess.Popen(self.command(host, port), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                          start_new_session=True)  # Ctrl-C then does not reach ssh: the run stops it itself
            self.ended = False
        except OSError:
            raise TunnelError("ssh could not start: localhost.run needs the ssh program") from None
        found = queue.Queue()
        threading.Thread(target=self._read, args=(found,), daemon=True).start()
        try:
            public = found.get(timeout=self.deadline)
        except queue.Empty:
            public = None
        if public is None:
            self.stop()
            raise TunnelError("localhost.run gave no host: ssh ended or stayed silent for %d seconds (is ssh out to port 22 allowed?)" % self.deadline)
        self.record = {"pid": self.child.pid, "command": command_of(self.child.pid, self.runner)}
        return public

    def _read(self, found):
        """The first host goes to `found`; the rest is read and dropped, so the pipe never fills and blocks ssh. Nothing is printed."""
        sent = False
        for line in self.child.stdout:
            if not sent and host_in(line):
                found.put(host_in(line))
                sent = True
        self.child.stdout.close()
        if not sent:
            found.put(None)

    def wait(self, seconds):
        try:
            self.child.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            return False
        return True

    def stop(self):
        if self.child is not None:
            if not self.ended:  # once: after that its pid can be another's
                self.ended = True
                end_group(self.child)  # all that it started, also when ssh itself is gone
                self.child.stdin.close()
            return True
        record = self.record if isinstance(self.record, dict) else {}
        if record.get("command") and command_of(record["pid"], self.runner) == record["command"]:  # a reused pid or a zombie does not match
            self.kill(record["pid"], signal.SIGTERM)  # the group: `start_new_session` made the pid its leader
        return not self.record or bool(record.get("command"))  # a record with no command (a crash before the start ended) is not checked


class Funnel(Tunnel):
    """Strategy: Tailscale Funnel (P1755): a fixed host `<machine>.<tailnet>.ts.net`, so the connector is added once. TLS ends on this Mac.
    Its port is 443, or the `port` of its record (8443 or 10000) so that a second app on the machine has its own address, `<host>:<port>`.
    It turns the port off only while its handlers are exactly this run's one proxy, so a Funnel that the person set up stays on."""
    name = "funnel"
    summary = "Tailscale Funnel: a fixed host on the person's tailnet, so a connector is added once"
    cost, where, program = "free-tier", "mac", "tailscale"
    look = "tailscale funnel status"
    settings = {"port": "with the funnel tunnel: its public port, 443 (the default), 8443 or 10000, so that a second app on this machine has its own address"}

    def __init__(self, record=None, runner=run_command):
        super().__init__(record)
        self.runner = runner
        self.ended = threading.Event()
        self.port = (record or {}).get("port") or 443

    def refusal(self, given):
        return funnel_port(given.get("port"))[1]

    def start(self, host, port):
        if host not in ("127.0.0.1", "localhost"):
            raise TunnelError(FUNNEL_LOOPBACK)
        code, status = tailscale_json(self.runner, "status", "--json")
        if code == 127:
            raise TunnelError(NO_TAILSCALE)
        if code != 0 or status is None:
            raise TunnelError(TAILSCALE_STOPPED)
        if status.get("BackendState") in SIGNED_OUT_STATES:
            raise TunnelError(TAILSCALE_SIGNED_OUT)
        if status.get("BackendState") != "Running":
            raise TunnelError(TAILSCALE_STOPPED)
        me = status.get("Self") or {}
        if not {"funnel", "https"} <= set(me.get("CapMap") or {}):
            raise TunnelError(FUNNEL_OFF)
        public = str(me.get("DNSName", "")).rstrip(".")
        if not HOST_SHAPE.fullmatch(public):
            raise TunnelError("Tailscale gave no usable host name: look with tailscale status")
        local = "http://" + netloc(host, port)
        code, config = tailscale_json(self.runner, "funnel", "status", "--json")
        if code != 0 or config is None:
            raise TunnelError(NO_FUNNEL_STATUS)
        if port_busy(config, self.port):
            raise TunnelError((PORT_LEFTOVER if ours(config, local, self.port) else PORT_BUSY) % (self.port, self.port))
        self.record = dict({"local": local}, **({} if self.port == 443 else {"port": self.port}))
        code, _ = self.runner(["tailscale", "funnel", "--bg", "--https=%d" % self.port, local])
        if code != 0:
            self.stop()
            raise TunnelError("tailscale funnel did not start (exit %d): only what it turned on is turned off" % code)
        return public if self.port == 443 else "%s:%d" % (public, self.port)

    def wait(self, seconds):
        # shortcut: a Funnel turned off outside this run, or Tailscale that stops in the run, is seen only at the time limit; upgrade: poll
        return self.ended.wait(seconds)

    def stop(self):
        self.ended.set()
        local = (self.record or {}).get("local")
        if not local:
            return True
        code, config = tailscale_json(self.runner, "funnel", "status", "--json")
        if code != 0 or config is None:
            return False
        if not port_busy(config, self.port):
            return True
        if ours(config, local, self.port) is None:
            # only another app's proxy: nothing of ours is left. Ours beside a mount of the person's, or no proxy named: not checked
            said = json.dumps(config)
            return '"Proxy"' in said and LOCAL_PORT.search(local).group(1) not in LOCAL_PORT.findall(said)
        return self.runner(["tailscale", "funnel", "--https=%d" % self.port, "off"])[0] == 0


class Proxy(Tunnel):
    """Strategy: something outside this app ends TLS and forwards to its loopback port: a sidecar (Tailscale, cloudflared)
    or a host's reverse proxy. It starts nothing, so it serves with `--http`, with no time limit; `public_url` names the
    address callers use, which gives the allowed host and, with OAuth, the token's audience (`proxied_host`)."""
    name = "proxy"
    summary = "with --http: a sidecar or reverse proxy ends TLS and forwards here; <APP>_TUNNEL_PUBLIC_URL names its https address"
    cost, where = "free", "both"
    look = "the sidecar or proxy itself"
    settings = {"public_url": "with the proxy tunnel: the https address that callers use, such as https://app.example.org"}

    def refusal(self, given):
        return proxied_host(given.get("public_url"))[1]

    def start(self, host, port):
        raise TunnelError(PROXY_NOT_ONLINE)

    def wait(self, seconds):
        return True

    def stop(self):
        return True

    def probe(self):
        return "pass", "it runs nothing: the sidecar or proxy outside this app is checked from outside (reach_check)"


PROXY_NOT_ONLINE = "the proxy tunnel is for --http, not --online: something outside this app ends TLS, so nothing is started here"


def proxied_host(url):
    """(the plain host of the proxy's public `url`, None) or (None, the sentence that refuses it). Only `https://<host>`,
    with no port, path, query or user: the host names the tokens' audience, so nothing else may ride along."""
    from urllib.parse import urlsplit
    try:
        parts = urlsplit(url or "")
        port = parts.port
    except ValueError:
        parts, port = None, None
    if (not parts or parts.scheme != "https" or not HOST_SHAPE.fullmatch(parts.hostname or "") or port not in (None, 443)
            or parts.username or parts.password or parts.path not in ("", "/") or parts.query or parts.fragment):
        return None, ("the proxy tunnel needs public_url (<APP>_TUNNEL_PUBLIC_URL): https://<host>, with no other port and no path, "
                      "such as https://app.example.org")
    return parts.hostname.lower(), None


TUNNELS = {LocalhostRun.name: LocalhostRun, Funnel.name: Funnel, Proxy.name: Proxy}
DEFAULT = LocalhostRun.name


def chosen_tunnel(given, environ, variable):
    """The tunnel's name: `--tunnel`, else the environment's `variable`, else localhost.run. None for a name that is no tunnel."""
    name = given or environ.get(variable, "").strip() or DEFAULT
    return name if name in TUNNELS else None


def tunnel_of(name, port, refuse, page=False):
    """The tunnel `name`, made; Funnel with the `port` of its settings, where a wrong one goes to `refuse` and nothing starts.
    Nor does the `page` online on another port than 443."""
    if name != Funnel.name:
        return ports.pick("tunnel", ports.PortSettings(name))
    port, refused = funnel_port(port)
    if not refused and page and port != 443:
        # a browser's cookies ignore the port, so two apps' pages on one host would sign each other out
        refused = "--page is for the app on port 443: the pages of two apps on one host would sign each other out"
    return refuse(refused) if refused else ports.pick("tunnel", ports.PortSettings(name), made_with=() if port == 443 else ({"port": port},))


def without_foreign_port(tunnel):
    """The tunnel's settings; without `port` when the tunnel is not Funnel, whose setting it is: a start with another
    tunnel, or with none (stdio), leaves a lower layer's port unused, as a typed `--auth` does with another way's settings."""
    if tunnel.use == Funnel.name:
        return tunnel
    return ports.PortSettings(tunnel.use, {key: value for key, value in tunnel.values.items() if key != "port"})


class OnlineState:
    """The 0600 file `<store>/mcp-online.json`: what `--online-stop` and the next `--online` need. It only reads, writes and removes."""

    def __init__(self, path):
        self.path = path

    def write(self, data):
        write_private(self.path, json.dumps(data, indent=1) + "\n")

    def read(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None

    def remove(self):
        self.path.unlink(missing_ok=True)


class OnlineStopper:
    """Ends a run from another process: the tunnel first (the public way in closes in every case), then the supervisor, which is
    signalled only when its whole `ps` command is the one it wrote in the state. Never `pkill`. A Funnel that it could not close keeps the
    state, so that a later stop can try again."""
    used = staticmethod(port_used)

    def __init__(self, state, tunnels=TUNNELS, runner=run_command, kill=os.kill, sleep=time.sleep):
        self.state, self.tunnels, self.runner, self.kill, self.sleep = state, tunnels, runner, kill, sleep

    def alive(self, data):
        return data.get("command") is not None and command_of(data.get("pid"), self.runner) == data["command"]

    def _close(self, data):
        """True when the tunnel of `data` is closed, False when that could not be checked, None when it leads to another program now."""
        if data.get("tunnel") not in self.tunnels:
            return False
        at = LOCAL_PORT.search(str(data.get("record")))
        if data["tunnel"] == Funnel.name and at and not self.alive(data) and self.used(int(at.group(1))):
            return None
        tunnel = self.tunnels[data["tunnel"]](data.get("record"))
        if self.tunnels is TUNNELS:
            tunnel.runner = self.runner
        return tunnel.stop()

    def _still_open(self, data, closed, out):
        """The exit code 1, for a Funnel that this stop did not close."""
        at = LOCAL_PORT.search(str(data.get("record")))
        print("the run is gone, but another program uses port %s now, so its public address is left on and leads to that program. "
              "Stop that program, then stop this one again. Or close the address with tailscale funnel --https=%s off"
              % (at.group(1), (data.get("record") or {}).get("port") or 443) if closed is None else "the public address was not closed: Tailscale gave no answer, or it serves something else beside it. "
              "It can still be open. Look with tailscale funnel status, then stop again", file=out)
        return 1

    def stop(self, out):
        data = self.state.read()
        if data is None:
            print("nothing online", file=out)
            return 0
        if data.get("tunnel") == LocalhostRun.name and not ps_answers(self.runner):  # its ssh and its server are both known by `ps` only
            print("nothing is stopped: this computer gives no answer about its processes (ps), so the tunnel can still be open. Stop again in your own terminal", file=out)
            return 1
        with contextlib.suppress(OSError, ValueError):  # no mark, such as in a git work tree: the tunnel closes in every case
            self.state.write(dict(data, stopping=True))
        closed = self._close(data)
        kept = not closed and data.get("tunnel") == Funnel.name
        if not self.alive(data):
            if kept:
                return self._still_open(data, closed, out)
            self.state.remove()
            if closed:
                print("the run was gone already (its state was stale): the tunnel is closed and the state is removed", file=out)
            else:
                print("the run was gone already (its state was stale) and the state is removed, but its tunnel (%s) was not checked and "
                      "can still be on: look with `ps -p <pid>` (localhost.run) or `tailscale funnel status` (funnel)" % data.get("tunnel"), file=out)
            return 0
        self.kill(data["pid"], signal.SIGTERM)
        for _ in range(STOP_SECONDS):
            if not self.alive(data):
                if kept:
                    return self._still_open(data, closed, out)
                self.state.remove()
                print("stopped: the tunnel and the local server are closed", file=out)
                return 0
            self.sleep(1)
        if kept:
            self._still_open(data, closed, out)
        print("%sThe local server is still stopping: a tool call runs, and the server ends after it."
              % ("" if kept else "the tunnel is closed. "), file=out)
        return int(kept)


class OnlineService:
    """The steps of one `--online` run. `serve(settings, read_token)` serves HTTP until a stop; `stop_server` ends it from the watcher thread."""
    kept = {}  # what a restart needs beside the time limit, for the state file

    def __init__(self, names, tunnel, tokens, serve, state, stopper, copier=run_command, stop_server=None, signals=signal, clock=datetime.now,
                 runner=run_command, path_keeper=None):
        self.names, self.tunnel, self.tokens, self.serve, self.state, self.stopper = names, tunnel, tokens, serve, state, stopper
        self.copier, self.signals, self.clock, self.runner, self.path_keeper = copier, signals, clock, runner, path_keeper  # path_keeper=None: a path that is new on each start
        self.stop_server = stop_server or (lambda: os.kill(os.getpid(), signal.SIGTERM))
        self.done = threading.Event()
        self.reason = None
        self.watcher = None

    def _watch(self, seconds):
        ended = self.tunnel.wait(seconds)
        if not self.done.is_set():
            held = self.state.read() or {}
            # `--online-stop` marks the state before it closes the tunnel, so that this end is a stop, not the tunnel's own end
            self.reason = self.reason or ("stopped" if held.get("stopping") else "the tunnel ended" if ended else "the time limit")
            if not ended:
                self.tunnel.stop()  # the public way in closes first
            self.stop_server()

    def _start_line(self, out, url, copied, ends, minutes):
        lines = ["online with no time limit. Stop it with: --online-stop" if minutes is None else
                 "online for %d minutes, until %s. Stop it with: --online-stop" % (minutes, ends)]
        lines.append("The connector URL is on your clipboard and in %s." % self.state.path if copied else
                     "The connector URL could not be copied (pbcopy failed): it is in %s." % self.state.path)
        if out.isatty():
            lines.append(url)
        else:
            lines.append("It is not shown here, so no transcript keeps it.")
        print("\n".join(lines), file=out)
        out.flush()

    def run(self, settings, minutes, out):
        """The exit code; `minutes=None` has no time limit. SIGTERM is `OnlineStop` here, not `on_quit`: `on_quit` turns SIGTERM into stdio's interrupt of a call."""
        if refused := self._refusal():
            print(refused, file=out)
            return 2
        held = self.state.read()
        if held and self.stopper.alive(held):
            print("already online until %s. Stop it with --online-stop." % held["ends"] if held.get("ends") else
                  "already online with no time limit. Stop it with --online-stop." if held.get("started") else
                  "already online (starting). Stop it with --online-stop.", file=out)
            return 2
        if held and self.stopper.stop(out):  # a run that was killed left its tunnel on: close it first
            return 1
        # SIGHUP is a closed terminal. Both are set before the start, so that a stop during its 30 seconds ends it cleanly.
        previous = {number: self.signals.signal(number, handler)
                    for number, handler in ((signal.SIGTERM, self._on_term), (signal.SIGHUP, self._on_hangup))}
        local = "http://" + netloc(settings.host, settings.port)
        opened = False
        try:
            me = {"command": command_of(os.getpid(), self.runner), "pid": os.getpid(), "tunnel": self.tunnel.name}
            try:
                self.state.write(dict(me, record=dict(self.tunnel.record or {}, local=local)))  # so that --online-stop finds a tunnel that a crash in the start left on
            except ValueError as refused:  # the store is inside a git work tree: nothing is opened yet
                print(refused, file=out)
                return 1
            public = self.tunnel.start(settings.host, settings.port)
            opened = True
            served, url = self._address(settings, public, out)
            now = self.clock()
            ends = None if minutes is None else zone_time.stamp(now + timedelta(minutes=minutes))
            copied = self.copier(["pbcopy"], url)[0] == 0
            self.state.write(dict(me, record=dict(self.tunnel.record or {}, local=local), url=url, started=zone_time.stamp(now), ends=ends, minutes=minutes, **self.kept))
            self._start_line(out, url, copied, ends, minutes)
            self.watcher = threading.Thread(target=self._watch, args=(None if minutes is None else minutes * 60,), daemon=True)
            self.watcher.start()
            self.serve(served, self.tokens.read)
        except TunnelError as failed:
            print(failed, file=out)
            return 1
        except OnlineStop:
            self.reason = self.reason or ("stopped" if opened else "stopped during the tunnel's start")
            return 0
        except KeyboardInterrupt:
            self.reason = "stopped" if opened else "stopped during the tunnel's start"  # Ctrl-C is the person's stop (the tunnel's own session never sees it)
            return 0
        finally:
            # A second signal must not cut the clean-up halfway (ssh would stay on and the state would stay).
            for number in previous:
                self.signals.signal(number, signal.SIG_IGN)
            self.done.set()
            closed = self.tunnel.stop()
            if closed is not False:
                self.state.remove()  # an unchecked stop keeps the state, so --online-stop can try again
            if self.watcher is not None:
                self.watcher.join(timeout=5)
            if opened or self.reason:  # a refused start prints only its sentence
                with contextlib.suppress(OSError):  # the terminal that hung up takes no line
                    print("online ended: %s. %s" % (self.reason or "the server ended", "The tunnel is closed and the address is gone."
                          if closed is not False else "The tunnel was not checked: look with %s." % self.tunnel.look), file=out)
            for number, handler in previous.items():
                self.signals.signal(number, handler if handler is not None else signal.SIG_DFL)
        return 0

    def _refusal(self):
        """The sentence that refuses the start, or None: a server over HTTP needs its bearer token."""
        return no_token(self.names) if start_refusal(self.tokens, self.names) else None

    def _address(self, settings, public, out):
        """(the settings served behind the tunnel's `public` host, the connector URL), with the kept secret path or a new one."""
        secret = kept_secret_path(self.path_keeper) if self.path_keeper else None
        if self.path_keeper and secret is None:
            print("the Keychain keeps no secret path, so this connector URL is new on each start", file=out)
        served = HttpTransportSettings(settings.host, settings.port, allowed_hosts=[public], secret=secret)
        return served, served.connector_url(public)

    def _on_hangup(self, signum, frame):
        """A closed terminal. The server takes no SIGHUP, so an exception here would land inside its event loop and could be
        lost: the public way in closes first, then the server stops as at the time limit."""
        self.reason = self.reason or "stopped"
        self.tunnel.stop()
        self.stop_server()

    @staticmethod
    def _on_term(signum, frame):
        raise OnlineStop


class OAuthOnline(OnlineService):
    """Service: an `--online` run behind OAuth 2.1 (`--auth oauth`): no bearer token and no secret path, because the access
    token is the guard and the resource URL is public. The connector URL is `https://<host>/mcp`, the same on each start of a
    tunnel with a fixed host."""

    def _refusal(self):
        """The sentence that refuses the start, or None: with OAuth `/mcp` lets in only the owner, so one must be named."""
        return no_owner()

    def _address(self, settings, public, out):
        return HttpTransportSettings(settings.host, settings.port, allowed_hosts=[public]), "https://%s/mcp" % public


if __name__ == "__main__":  # the commands of tools/online.sh, for an app with no checkout of platform-base
    from spark_mcp.phone import main
    main()
