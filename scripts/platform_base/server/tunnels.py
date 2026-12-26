"""The tunnels of the port `tunnel`: how the internet reaches an app on the person's computer. `Tunnel` is the Strategy, `LocalhostRun`, `Funnel`
(Tailscale, a fixed host) and `Proxy` (a sidecar or proxy outside, for `--http`) are its members, and `TUNNELS` is the port's built-in table
(platform_base/ports.py). What a run needs to know of a tunnel is a fact of its class (`starts`, `fixed_host`, `port`, `turn_off`), so no caller asks its name.
Cut from `online.py`, which starts one and stops it. Stdlib only."""

import json
import queue
import re
import shutil
import subprocess
import threading
import time

from platform_base import ports
from platform_base.server.funnel import (FUNNEL_LOOPBACK, NO_FUNNEL_STATUS, PORT_BUSY, PORT_LEFTOVER, funnel_port, machine, ours, port_busy, tailscale_json)
from platform_base.server.http_settings import netloc
from platform_base.server.token_store import command_of, end_group, end_recorded, run_command, signal_group

#: A plain DNS name. localhost.run's output comes from outside, so its host is not trusted before it matches this.
HOST_SHAPE = re.compile(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", re.IGNORECASE)
#: The one line of localhost.run's output that names the host (pinned from a real run of 2026-12-07, step 0 of P1752).
HOST_LINE = re.compile(r"tunneled with tls termination, https://(\S*)\s*$")
LOCAL_PORT = re.compile(r"(?:127\.0\.0\.1|localhost):(\d+)")


class TunnelError(Exception):
    """Error: its text is the one sentence that is shown to the person: it holds no line of the tunnel's own output."""


def host_in(line):
    """The public host in one output line of localhost.run, or None."""
    found = HOST_LINE.search(line.strip())
    return found.group(1) if found and HOST_SHAPE.fullmatch(found.group(1)) else None


class Tunnel(ports.Adapter):
    """Strategy: one way to reach a loopback port from the internet. `record` is what another process needs to stop this tunnel, as plain JSON.
    `program` is the command it runs, which its probe looks for. The rest of what a run asks is a fact of the class, so a tunnel of another
    package needs no change here."""
    name = ""
    look = ""  # the command that shows whether this tunnel is still on
    program = None
    starts = True  # it opens the way in itself, for `--online`; False: something outside does, and the app serves with `--http`
    fixed_host = False  # its host is the same at each start, as a sign-in needs whose tokens name the host
    port = 443  # the port of its public address
    by_process = False  # it is a program that only `ps` knows, by the record's `pid` and `command`
    turn_off = None  # the command that turns it off by hand, for one that stays on with no program of the run

    def __init__(self, record=None):
        self.record = record

    @classmethod
    def of(cls, values):
        """The tunnel for one start, made from the values of its settings. A value that `refusal` refuses never comes here."""
        return cls()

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

    def known(self):
        """True when the record says enough to look for this tunnel again, so that a later stop can close what this one could not."""
        return True

    def left_on(self):
        """What a person reads after a stop that could not close it, and what to look at."""
        return "the public address was not closed. It can still be open. Look with %s, then stop again" % self.look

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
    by_process = True
    sleep = staticmethod(time.sleep)

    def __init__(self, record=None, runner=run_command, kill=signal_group, deadline=30):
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
            return self.child.poll() is not None
        record = self.record if isinstance(self.record, dict) else {}
        if record.get("command") and command_of(record["pid"], self.runner) == record["command"]:  # a reused pid or a zombie does not match
            return end_recorded(record["pid"], record["command"], self.runner, self.kill, self.sleep)
        return not self.record or bool(record.get("command"))  # a record with no command (a crash before the start ended) is not checked

    def known(self):
        return isinstance(self.record, dict) and bool(self.record.get("command"))

    def left_on(self):
        return "the public address was not closed: its ssh does not end. It can still be open. Look with ps -p %s, then stop again" % self.record["pid"]


class Funnel(Tunnel):
    """Strategy: Tailscale Funnel (P1755): a fixed host `<machine>.<tailnet>.ts.net`, so the connector is added once. TLS ends on this Mac.
    Its port is 443, or the `port` of its record (8443 or 10000) so that a second app on the machine has its own address, `<host>:<port>`.
    It turns the port off only while its handlers are exactly this run's one proxy, so a Funnel that the person set up stays on."""
    name = "funnel"
    summary = "Tailscale Funnel: a fixed host on the person's tailnet, so a connector is added once"
    cost, where, program = "free-tier", "mac", "tailscale"
    look = "tailscale funnel status"
    fixed_host = True
    settings = {"port": "with the funnel tunnel: its public port, 443 (the default), 8443 or 10000, so that a second app on this machine has its own address"}

    def __init__(self, record=None, runner=run_command):
        super().__init__(record)
        self.runner = runner
        self.ended = threading.Event()
        self.port = (record or {}).get("port") or 443
        self.turn_off = "tailscale funnel --https=%s off" % self.port

    @classmethod
    def of(cls, values):
        port = funnel_port(values.get("port"))[0]
        return cls() if port == 443 else cls({"port": port})

    def left_on(self):
        return ("the public address was not closed: Tailscale gave no answer, or it serves something else beside it. "
                "It can still be open. Look with tailscale funnel status, then stop again")

    def refusal(self, given):
        return funnel_port(given.values.get("port"))[1]

    def start(self, host, port):
        if host not in ("127.0.0.1", "localhost"):
            raise TunnelError(FUNNEL_LOOPBACK)
        me, refused = machine(self.runner)
        if refused:
            raise TunnelError(refused)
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
    starts, fixed_host = False, True
    settings = {"public_url": "with the proxy tunnel: the https address that callers use, such as https://app.example.org"}

    def refusal(self, given):
        return proxied_host(given.values.get("public_url"))[1]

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


def close(tunnel):
    """True when `tunnel` said that nothing of it is left on. A stop of another package that raises, or that says nothing, did not check."""
    try:
        return tunnel.stop() is True
    except Exception:  # noqa: BLE001  the caller says that it was not checked, and goes on to end the server
        return False


def tunnel_class(name):
    """The class of the tunnel `name`, built in or of another package, or None when there is none (`ports.adapter_of` says why)."""
    try:
        return ports.adapter_of("tunnel", ports.PortSettings(name)) if name and isinstance(name, str) else None
    except ValueError:
        return None
