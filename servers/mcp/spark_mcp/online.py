"""`--online` (P1752): one command starts a tunnel to the loopback port and serves `--http` behind it, and one stop path ends both, with
no SDK. `Tunnel` is the Strategy (`LocalhostRun` is its one member, `TUNNELS` its registry), `OnlineState` is the 0600 file that
`OnlineStopper` reads from another process, and `OnlineService` runs the steps. The URL goes to the clipboard and to the state file,
and to stderr only when it is a terminal, so no agent's transcript holds it. Nothing here prints or logs the bearer token."""

import json
import os
import queue
import re
import shlex
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta

from spark.core import zone_time
from spark.records import store

from spark_mcp import CHECKOUT
from spark_mcp.http_settings import HttpTransportSettings
from spark_mcp.token_commands import NO_TOKEN, start_refusal
from spark_mcp.token_store import run_security

#: A plain DNS name. localhost.run's output comes from outside spark, so its host is not trusted before it matches this.
HOST_SHAPE = re.compile(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", re.IGNORECASE)
#: The one line of localhost.run's output that names the host (pinned from a real run of 2026-12-07, step 0 of P1752).
HOST_LINE = re.compile(r"tunneled with tls termination, https://(\S*)\s*$")
STATE_FILE = "mcp-online.json"
STOP_SECONDS = 15


class TunnelError(Exception):
    """Its text is the one sentence that is shown to the person: it holds no line of the tunnel's own output."""


class OnlineStop(Exception):
    """A SIGTERM to the supervisor: a normal end, not an error."""


def host_in(line):
    """The public host in one output line of localhost.run, or None."""
    found = HOST_LINE.search(line.strip())
    return found.group(1) if found and HOST_SHAPE.fullmatch(found.group(1)) else None


def command_of(pid, runner=run_security):
    """What `ps` shows as the command of `pid` (its whole line), or None when no process has that pid."""
    code, said = runner(["ps", "-p", str(pid), "-o", "command="])
    return said.strip() or None if code == 0 else None


class Tunnel:
    """Strategy: one way to reach a loopback port from the internet. `record` is what another process needs to stop this tunnel."""
    name = ""

    def __init__(self, record=None):
        self.record = record

    def start(self, host, port):
        """The public host (a plain DNS name), or raises TunnelError."""
        raise NotImplementedError

    def wait(self, seconds):
        """True when the tunnel ended by itself before `seconds`, False at the limit."""
        raise NotImplementedError

    def stop(self):
        """Idempotent: stops what this instance started, or what `record` names."""
        raise NotImplementedError


class LocalhostRun(Tunnel):
    name = "localhost.run"

    def __init__(self, record=None, runner=run_security, kill=os.kill, deadline=30):
        super().__init__(record)
        self.runner, self.kill, self.deadline = runner, kill, deadline
        self.child = None

    def command(self, host, port):
        target = "[%s]" % host if ":" in host else host
        return ["ssh", "-T", "-o", "ExitOnForwardFailure=yes", "-o", "ServerAliveInterval=30", "-o", "StrictHostKeyChecking=accept-new",
                "-R", "80:%s:%d" % (target, port), "nokey@localhost.run"]

    def start(self, host, port):
        try:
            self.child = subprocess.Popen(self.command(host, port), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                          start_new_session=True)  # Ctrl-C then does not reach ssh: the run stops it itself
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
            if self.child.poll() is None:
                self.child.terminate()
                try:
                    self.child.wait(5)
                except subprocess.TimeoutExpired:
                    self.child.kill()
                    self.child.wait()
            self.child.stdin.close()
            return
        record = self.record or {}
        if record.get("command") and command_of(record["pid"], self.runner) == record["command"]:  # a reused pid or a zombie does not match
            self.kill(record["pid"], signal.SIGTERM)


TUNNELS = {LocalhostRun.name: LocalhostRun}


class OnlineState:
    """The 0600 file `<store>/mcp-online.json`: what `--online-stop` and the next `--online` need. It only reads, writes and removes."""

    def __init__(self, path=None):
        self.path = store.home() / STATE_FILE if path is None else path

    def write(self, data):
        store.write_file(self.path, json.dumps(data, indent=1) + "\n", private=True)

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

    def __init__(self, state, tunnels=TUNNELS, runner=run_security, kill=os.kill, sleep=time.sleep):
        self.state, self.tunnels, self.runner, self.kill, self.sleep = state, tunnels, runner, kill, sleep

    def alive(self, data):
        return data.get("command") is not None and command_of(data.get("pid"), self.runner) == data["command"]

    def stop(self, out):
        data = self.state.read()
        if data is None:
            print("nothing online", file=out)
            return 0
        self.state.write(dict(data, stopping=True))
        if data.get("tunnel") in self.tunnels:
            self.tunnels[data["tunnel"]](data.get("record")).stop()
        if not self.alive(data):
            self.state.remove()
            print("the run was gone already (its state was stale): the tunnel is closed and the state is removed", file=out)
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
    """The steps of one `--online` run. `serve` is `serve_http`; `stop_server` ends it from the watcher thread."""

    def __init__(self, tunnel, tokens, serve, state, stopper, copier=run_security, stop_server=None, signals=signal, clock=datetime.now,
                 runner=run_security, secret=None):
        self.tunnel, self.tokens, self.serve, self.state, self.stopper = tunnel, tokens, serve, state, stopper
        self.copier, self.signals, self.clock, self.runner, self.secret = copier, signals, clock, runner, secret  # secret=None: a new path on each start (P1755's seam)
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
        if start_refusal(self.tokens):
            print(NO_TOKEN, file=out)
            print("Run this in your own terminal, then start again:  PYTHONPATH=%s %s -m spark_mcp --make-token" %
                  (shlex.quote(str(CHECKOUT / "servers" / "mcp")), shlex.quote(sys.executable)), file=out)
            return 2
        held = self.state.read()
        if held and self.stopper.alive(held):
            print("already online until %s. Stop it with --online-stop." % held.get("ends"), file=out)
            return 2
        if held:
            self.stopper.stop(out)  # a run that was killed left its tunnel on: close it first
        try:
            public = self.tunnel.start(settings.host, settings.port)
        except TunnelError as failed:
            print(failed, file=out)
            return 1
        previous = None
        try:
            previous = self.signals.signal(signal.SIGTERM, self._on_term)
            served = HttpTransportSettings(settings.host, settings.port, allowed_hosts=[public], secret=self.secret)
            url = served.connector_url(public)
            now = self.clock()
            ends = zone_time.stamp(now + timedelta(minutes=minutes))
            copied = self.copier(["pbcopy"], url)[0] == 0
            self.state.write({"command": command_of(os.getpid(), self.runner), "pid": os.getpid(), "tunnel": self.tunnel.name,
                              "record": self.tunnel.record, "url": url, "started": zone_time.stamp(now), "ends": ends})
            self._start_line(out, url, copied, ends, minutes)
            self.watcher = threading.Thread(target=self._watch, args=(minutes * 60,), daemon=True)
            self.watcher.start()
            self.serve(served, self.tokens.read, announce=False, graceful_seconds=5)
        except OnlineStop:
            self.reason = self.reason or "stopped"
            return 0
        except KeyboardInterrupt:
            self.reason = "stopped"  # Ctrl-C reaches ssh too, so the watcher can see an ended tunnel: this is a stop
            return 0
        finally:
            # A second SIGTERM must not cut the clean-up halfway (ssh would stay on and the state would stay).
            self.signals.signal(signal.SIGTERM, signal.SIG_IGN)
            self.done.set()
            self.tunnel.stop()
            self.state.remove()
            if self.watcher is not None:
                self.watcher.join(timeout=5)
            print("online ended: %s. The tunnel is closed and the address is gone." % (self.reason or "the server ended"), file=out)
            self.signals.signal(signal.SIGTERM, previous if previous is not None else signal.SIG_DFL)
        return 0

    @staticmethod
    def _on_term(signum, frame):
        raise OnlineStop
