"""`--online`: one command starts a tunnel to the loopback port and serves HTTP behind it, and one stop path ends both, with no SDK.
`Tunnel` is the Strategy (`LocalhostRun` and `Funnel` (Tailscale, a fixed host) are its members, `TUNNELS` its registry), `OnlineState`
is the 0600 file that `OnlineStopper` reads from another process, and `OnlineService` runs the steps. The URL goes to the clipboard and to
the state file, and to stderr only when it is a terminal, so no agent's transcript holds it. Nothing here prints or logs the bearer token.
From spark's `servers/mcp/online.py`, with its names as parameters, and an ssh tunnel that ends its whole process group."""

import contextlib
import json
import os
import queue
import re
import signal
import subprocess
import threading
import time
from datetime import datetime, timedelta

from spark.core import zone_time
from spark_mcp.http_settings import HttpTransportSettings, netloc
from spark_mcp.token_commands import kept_secret_path, no_token, start_refusal
from spark_mcp.token_store import end_group, run_command, write_private

#: A plain DNS name. localhost.run's output comes from outside, so its host is not trusted before it matches this.
HOST_SHAPE = re.compile(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", re.IGNORECASE)
#: The one line of localhost.run's output that names the host (pinned from a real run of 2026-12-07, step 0 of P1752).
HOST_LINE = re.compile(r"tunneled with tls termination, https://(\S*)\s*$")
STATE_FILE = "mcp-online.json"
STOP_SECONDS = 15


class TunnelError(Exception):
    """Its text is the one sentence that is shown to the person: it holds no line of the tunnel's own output."""


class OnlineStop(Exception):
    """A SIGTERM or SIGHUP to the supervisor: a normal end, not an error."""


def host_in(line):
    """The public host in one output line of localhost.run, or None."""
    found = HOST_LINE.search(line.strip())
    return found.group(1) if found and HOST_SHAPE.fullmatch(found.group(1)) else None


def command_of(pid, runner=run_command):
    """What `ps` shows as the command of `pid` (its whole line), or None when no process has that pid."""
    code, said = runner(["ps", "-p", str(pid), "-o", "command="])
    return said.strip() or None if code == 0 else None


class Tunnel:
    """Strategy: one way to reach a loopback port from the internet. `record` is what another process needs to stop this tunnel."""
    name = ""
    look = ""  # the command that shows whether this tunnel is still on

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


class LocalhostRun(Tunnel):
    name = "localhost.run"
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
        record = self.record or {}
        if record.get("command") and command_of(record["pid"], self.runner) == record["command"]:  # a reused pid or a zombie does not match
            self.kill(record["pid"], signal.SIGTERM)  # the group: `start_new_session` made the pid its leader
        return not self.record or bool(record.get("command"))  # a record with no command (a crash before the start ended) is not checked


FUNNEL_LOOPBACK = ("--tunnel funnel serves 127.0.0.1 or localhost only: Tailscale loses the brackets of an IPv6 address. "
                   "Start without --host ::1")
NO_TAILSCALE = ("the tailscale command did not answer: install Tailscale (tailscale.com/download) with its command line and sign in, "
                "or use --tunnel localhost.run")
TAILSCALE_STOPPED = ("Tailscale is not connected: open the Tailscale app and connect, then start again "
                     "(from an agent's sandbox, run it in your own terminal)")
TAILSCALE_SIGNED_OUT = "Tailscale is not signed in: sign in in the Tailscale app, then start again"
FUNNEL_OFF = ("Funnel is not on for your tailnet: in Tailscale's admin console turn on HTTPS certificates (DNS) and the funnel attribute "
              "(Access controls), then start again")
PORT_443_LEFTOVER = ("port 443 already proxies to this server's port: probably a leftover of a run that ended hard. "
                     "Turn it off with tailscale funnel --https=443 off, then start again")
PORT_443_BUSY = ("port 443 of this Mac's Tailscale already serves something that this server did not start, so it is left on. "
                 "Look with tailscale funnel status. If you no longer need it, turn it off yourself (tailscale funnel --https=443 off), "
                 "then start again")
NO_FUNNEL_STATUS = "tailscale funnel status gave no answer that can be read, so nothing is started on port 443"
SIGNED_OUT_STATES = ("NeedsLogin", "NeedsMachineAuth", "NoState")


def tailscale_json(runner, *arguments):
    """(exit code, the parsed JSON object or None) of one `tailscale` command."""
    code, said = runner(["tailscale", *arguments])
    try:
        found = json.loads(said)
    except ValueError:
        return code, None
    return code, found if isinstance(found, dict) else None


def port_443_busy(config):
    """True when 443 is served, in the background (`TCP`) or by a foreground session (`Foreground[*].TCP`)."""
    return any("443" in (c.get("TCP") or {}) for c in [config, *(config.get("Foreground") or {}).values()])


def ours(config, local):
    """The `Web` key of 443 whose handlers are exactly one proxy to `local`, else None: only that one is ours to turn off."""
    return next((key for key, web in (config.get("Web") or {}).items() if key.endswith(":443") and
                 (web or {}).get("Handlers") == {"/": {"Proxy": local}}), None)


class Funnel(Tunnel):
    """Tailscale Funnel (P1755): a fixed host `<machine>.<tailnet>.ts.net` on 443, so the connector is added once. TLS ends on this Mac.
    It turns 443 off only while its handlers are exactly this run's one proxy, so a Funnel that the person set up stays on."""
    name = "funnel"
    look = "tailscale funnel status"

    def __init__(self, record=None, runner=run_command):
        super().__init__(record)
        self.runner = runner
        self.ended = threading.Event()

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
        if port_443_busy(config):
            raise TunnelError(PORT_443_LEFTOVER if ours(config, local) else PORT_443_BUSY)
        self.record = {"local": local}
        code, _ = self.runner(["tailscale", "funnel", "--bg", "--https=443", local])
        if code != 0:
            self.stop()
            raise TunnelError("tailscale funnel did not start (exit %d): only what it turned on is turned off" % code)
        return public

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
        if not port_443_busy(config):
            return True
        if ours(config, local) is None:
            return False  # something else is on 443, or ours beside a mount of the person's: it is left as it is
        return self.runner(["tailscale", "funnel", "--https=443", "off"])[0] == 0


TUNNELS = {LocalhostRun.name: LocalhostRun, Funnel.name: Funnel}


def chosen_tunnel(given, environ, variable):
    """The tunnel's name: `--tunnel`, else the environment's `variable`, else localhost.run. None for a name that is no tunnel."""
    name = given or environ.get(variable, "").strip() or LocalhostRun.name
    return name if name in TUNNELS else None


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
    signalled only when its whole `ps` command is the one it wrote in the state. Never `pkill`."""

    def __init__(self, state, tunnels=TUNNELS, runner=run_command, kill=os.kill, sleep=time.sleep):
        self.state, self.tunnels, self.runner, self.kill, self.sleep = state, tunnels, runner, kill, sleep

    def alive(self, data):
        return data.get("command") is not None and command_of(data.get("pid"), self.runner) == data["command"]

    def stop(self, out):
        data = self.state.read()
        if data is None:
            print("nothing online", file=out)
            return 0
        with contextlib.suppress(OSError, ValueError):  # no mark, such as in a git work tree: the tunnel closes in every case
            self.state.write(dict(data, stopping=True))
        known = data.get("tunnel") in self.tunnels
        closed = known and self.tunnels[data["tunnel"]](data.get("record")).stop()
        if not self.alive(data):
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
                self.state.remove()
                print("stopped: the tunnel and the local server are closed", file=out)
                return 0
            self.sleep(1)
        print("the tunnel is closed. The local server is still stopping: a tool call runs, and the server ends after it.", file=out)
        return 0


class OnlineService:
    """The steps of one `--online` run. `serve(settings, read_token)` serves HTTP until a stop; `stop_server` ends it from the watcher thread."""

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
        lines = ["online for %d minutes, until %s. Stop it with: --online-stop" % (minutes, ends)]
        lines.append("The connector URL is on your clipboard and in %s." % self.state.path if copied else
                     "The connector URL could not be copied (pbcopy failed): it is in %s." % self.state.path)
        if out.isatty():
            lines.append(url)
        else:
            lines.append("It is not shown here, so no transcript keeps it.")
        print("\n".join(lines), file=out)
        out.flush()

    def run(self, settings, minutes, out):
        """The exit code. SIGTERM is `OnlineStop` here, not `on_quit`: `on_quit` turns SIGTERM into stdio's interrupt of a call."""
        if refused := self._refusal():
            print(refused, file=out)
            return 2
        held = self.state.read()
        if held and self.stopper.alive(held):
            print("already online until %s. Stop it with --online-stop." % held["ends"] if held.get("ends") else
                  "already online (starting). Stop it with --online-stop.", file=out)
            return 2
        if held:
            self.stopper.stop(out)  # a run that was killed left its tunnel on: close it first
        # SIGHUP is a closed terminal. Both are set before the start, so that a stop during its 30 seconds ends it cleanly.
        previous = {number: self.signals.signal(number, handler)
                    for number, handler in ((signal.SIGTERM, self._on_term), (signal.SIGHUP, self._on_hangup))}
        local = "http://" + netloc(settings.host, settings.port)
        opened = False
        try:
            me = {"command": command_of(os.getpid(), self.runner), "pid": os.getpid(), "tunnel": self.tunnel.name}
            try:
                self.state.write(dict(me, record={"local": local}))  # so that --online-stop finds a tunnel that a crash in the start left on
            except ValueError as refused:  # the store is inside a git work tree: nothing is opened yet
                print(refused, file=out)
                return 1
            public = self.tunnel.start(settings.host, settings.port)
            opened = True
            served, url = self._address(settings, public, out)
            now = self.clock()
            ends = zone_time.stamp(now + timedelta(minutes=minutes))
            copied = self.copier(["pbcopy"], url)[0] == 0
            self.state.write(dict(me, record=dict(self.tunnel.record or {}, local=local), url=url, started=zone_time.stamp(now), ends=ends))
            self._start_line(out, url, copied, ends, minutes)
            self.watcher = threading.Thread(target=self._watch, args=(minutes * 60,), daemon=True)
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
        return None

    def _address(self, settings, public, out):
        return HttpTransportSettings(settings.host, settings.port, allowed_hosts=[public]), "https://%s/mcp" % public
