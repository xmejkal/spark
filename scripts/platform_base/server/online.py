"""`--online`: one command starts a tunnel to the loopback port and serves HTTP behind it, and one stop path ends both, with no SDK.
The tunnels are the port `tunnel` (`tunnels.py`, and those of other packages), `OnlineState`
is the 0600 file that `OnlineStopper` reads from another process, and `OnlineService` runs the steps. The URL goes to the clipboard and to
the state file, and to stderr only when it is a terminal, so no agent's transcript holds it. Nothing here prints or logs the bearer token.
From spark's `servers/mcp/online.py`, with its names as parameters, and an ssh tunnel that ends its whole process group."""

import contextlib
import json
import os
import re
import signal
import socket
import sys
import threading
import time
from datetime import datetime, timedelta

from platform_base import ports
from platform_base.core import zone_time
from platform_base.server.authenticator import no_owner
from platform_base.server.funnel import (FUNNEL_LOOPBACK, FUNNEL_OFF, FUNNEL_PORTS, NO_FUNNEL_STATUS, NO_TAILSCALE, PORT_BUSY,  # noqa: F401  as before
                                         PORT_LEFTOVER, SIGNED_OUT_STATES, TAILSCALE_SIGNED_OUT, TAILSCALE_STOPPED, funnel_port, machine, ours,
                                         port_busy, tailscale_json)
from platform_base.server.http_settings import HttpTransportSettings, netloc
from platform_base.server.token_commands import kept_secret_path, no_token, start_refusal
from platform_base.server.token_store import command_of, end_group, end_recorded, ps_answers, run_command, write_private  # noqa: F401  as before
from platform_base.server.tunnels import (DEFAULT, HOST_LINE, HOST_SHAPE, LOCAL_PORT, PROXY_NOT_ONLINE, TUNNELS, Funnel, LocalhostRun, Proxy,  # noqa: F401  as before
                                          Tunnel, TunnelError, close, host_in, proxied_host, tunnel_class)

STATE_FILE = "mcp-online.json"
LOG_FILE = "mcp-online.log"
#: A log that would grow past this keeps its newest half: a caller with no sign-in can make the server write lines, and they must not end the log.
LOG_MOST = 1_000_000
#: The Mac's own folder "Application Support" is the one name with a space that a path goes on after. shortcut: another folder's name after a space stays.
ADDRESS = re.compile(r"\bhttps?://\S+|\b[\w-]+(?:\.[\w-]+)*\.(?:ts\.net|lhr\.life)\S*|\buser_\w+|[^\s<>]+@[^\s<>]+|(?<![\w.<])(?:~|/[^\s/\"',]+)/[^\s\"',]*(?:(?<=/Application) Support/[^\s\"',]*)?", re.IGNORECASE)
STOP_SECONDS = 15
#: The first line of a traceback, and the line of its error up to its class. In a group of errors a bar stands before each line.
TRACEBACK = re.compile(r"[ |+]*(Exception Group )?Traceback \(most recent call last\):$")
OWN_LINE = re.compile(r"((?: *\| )?[^\s:|][^\n:]*)")
#: An error's class where no traceback stands before it: a cause that was never raised, one in a group, and a task of asyncio.
ERROR = re.compile(r"([ |]*(?:[A-Za-z_]\w*\.)*\w*(?:Error|Exception|Group|Warning|Interrupt|Exit)(?=:)|.* exception=\w+(?=\())")


class OnlineStop(Exception):
    """A SIGTERM or SIGHUP to the supervisor: a normal end, not an error."""


def without_addresses(text):
    """`text` with no web address, tailnet name, login ID, mail address or path, so that a log line can stand in a chat."""
    return ADDRESS.sub("<not shown>", text)


class RunLog:
    """Adapter: a stream that writes to `shown` as before, and keeps the same words in the 0600 file `path`, new at each run: without addresses and paths, and of
    an error its class and its place, because its own words can quote the person and a chat reads this file (`online status`)."""

    def __init__(self, path, shown):
        write_private(path, "")
        self.file, self.shown, self.kept, self.lock = open(path, "a+", encoding="utf-8", buffering=1), shown, 0, threading.RLock()  # noqa: SIM115  `close` ends it
        self.now = threading.local()  # of this thread: the `part` of a line that has no end yet, and `traced`: a traceback began, and its error's own line comes

    def _with_no_message(self, text):
        """The whole lines of `text`, with the class of each error and none of its words. An error's words can go on for more lines, up to the end of `text` or the
        next traceback, so what prints an error gives it as one text, or as one line that holds all its words."""
        kept, said = [], False
        for line in text.splitlines(keepends=True):
            if TRACEBACK.match(line):
                self.now.traced, said = True, False
            elif cut := (getattr(self.now, "traced", False) and OWN_LINE or ERROR).match(line):
                self.now.traced, said, line = False, True, cut[1] + "\n"
            elif said:
                continue
            kept.append(line)
        return "".join(kept)

    def write(self, text):
        whole, end, self.now.part = (getattr(self.now, "part", "") + text).rpartition("\n")
        words = without_addresses(self._with_no_message(whole + end))
        with contextlib.suppress(OSError, ValueError, RuntimeError), self.lock:  # a full disk, a closed log or a line of asyncio's own inside this one never stops the server
            if self.kept + len(words) > LOG_MOST:
                self.file.seek(0)
                newest = self.file.read()[-(LOG_MOST // 2):].partition("\n")[2]
                self.file.truncate(0)
                self.kept = self.file.write(newest)
            self.kept += self.file.write(words)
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


def chosen_tunnel(given, environ, variable):
    """The tunnel's name: `--tunnel`, else the environment's `variable`, else the default. None for a name that is no tunnel."""
    name = given or environ.get(variable, "").strip() or DEFAULT
    return name if name in ports.members("tunnel") else None


def not_for_online(name, way):
    """Why `--online` can't use the tunnel `name` with the sign-in `way`, in one sentence, or None."""
    try:
        opens = ports.adapter_of("tunnel", ports.PortSettings(name))
    except ValueError as refused:  # another package's tunnel that does not load
        return str(refused)
    if not opens.starts:
        return PROXY_NOT_ONLINE
    if way.fixed_host and not opens.fixed_host:
        return "--auth %s needs --tunnel %s: a token names the server's host, so the host must not change" % (way.name, Funnel.name)
    return None


def tunnel_of(name, values, refuse, page=False):
    """The tunnel `name` for one start, made from the `values` of its settings. What it refuses in them goes to `refuse` and nothing starts.
    Nor does the `page` online on another port than 443."""
    tunnel = ports.pick("tunnel", ports.PortSettings(name))
    refused = tunnel.refusal(ports.PortSettings(name, values))
    if not refused:
        tunnel = tunnel.of(values)
        if page and tunnel.port != 443:
            # a browser's cookies ignore the port, so two apps' pages on one host would sign each other out
            refused = "--page is for the app on port 443: the pages of two apps on one host would sign each other out"
    return refuse(refused) if refused else tunnel


def without_foreign_port(tunnel):
    """The tunnel's settings; without `port` when the tunnel has no such setting: a start with another tunnel than Funnel, or with none
    (stdio), leaves a lower layer's port unused, as a typed `--auth` does with another way's settings."""
    if "port" in getattr(tunnel_class(tunnel.use), "settings", ()):
        return tunnel
    return ports.PortSettings(tunnel.use, {key: value for key, value in tunnel.values.items() if key != "port"})


class OnlineState:
    """The 0600 file `<store>/mcp-online.json`: what `--online-stop` and the next `--online` need. It only reads, writes and removes."""

    def __init__(self, path):
        self.path = path

    def funnel_port(self):
        """The Funnel port of the kept run, whatever the settings say now; None with no kept run, or one behind another tunnel."""
        held = self.read() or {}
        record = held.get("record")
        return None if held.get("tunnel") != Funnel.name else (record.get("port") if isinstance(record, dict) else None) or 443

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

    def called(self):
        """Note a call: the file's own time is the time of the last one, so nothing of the call is kept. A run whose server does this has `calls` in its state."""
        with contextlib.suppress(OSError):  # a run that is ending has no file any more
            os.utime(self.path)


class OnlineStopper:
    """Ends a run from another process: the tunnel first (the public way in closes in every case), then the supervisor, which is
    signalled only when its whole `ps` command is the one it wrote in the state. Never `pkill`. A tunnel that it could not close keeps the
    state, so that a later stop can try again."""
    used = staticmethod(port_used)

    def __init__(self, state, tunnels=TUNNELS, runner=run_command, kill=os.kill, sleep=time.sleep):
        self.state, self.tunnels, self.runner, self.kill, self.sleep = state, tunnels, runner, kill, sleep

    def alive(self, data):
        return data.get("command") is not None and command_of(data.get("pid"), self.runner) == data["command"]

    def _tunnel(self, data):
        """The tunnel of the kept run, made from its record, or None for a name that no tunnel has here, such as one whose package is gone."""
        made = self.tunnels.get(data.get("tunnel")) or tunnel_class(data.get("tunnel"))
        tunnel = made and made(data.get("record"))
        if tunnel and self.tunnels is TUNNELS:
            tunnel.runner = self.runner
        return tunnel

    def _close(self, tunnel, data):
        """True when `tunnel` is closed, False when that could not be checked, None when it leads to another program now."""
        if tunnel is None:
            return False
        at = LOCAL_PORT.search(str(data.get("record")))
        if tunnel.turn_off and at and not self.alive(data) and self.used(int(at.group(1))):
            return None
        return close(tunnel)

    def _still_open(self, tunnel, data, closed, out):
        """The exit code 1, for a tunnel that this stop did not close."""
        print("no tunnel %r is installed here, so it was not checked and can still be on. Install its package and stop again, or close it with its "
              "own program and delete %s in the app's store" % (data.get("tunnel"), self.state.path.name) if tunnel is None else
              "the run is gone, but another program uses port %s now, so its public address is left on and leads to that program. "
              "Stop that program, then stop this one again. Or close the address with %s"
              % (LOCAL_PORT.search(str(data.get("record"))).group(1), tunnel.turn_off) if closed is None else tunnel.left_on(), file=out)
        return 1

    def stop(self, out):
        data = self.state.read()
        if data is None:
            print("nothing online", file=out)
            return 0
        tunnel = self._tunnel(data)
        if tunnel is not None and tunnel.by_process and not ps_answers(self.runner):  # its program and its server are both known by `ps` only
            print("nothing is stopped: this computer gives no answer about its processes (ps), so the tunnel can still be open. Stop again in your own terminal", file=out)
            return 1
        with contextlib.suppress(OSError, ValueError):  # no mark, such as in a git work tree: the tunnel closes in every case
            self.state.write(dict(data, stopping=True))
        closed = self._close(tunnel, data)
        kept = not closed and bool(tunnel.known() if tunnel else data.get("tunnel"))  # one that a later stop can't find either is not kept
        if not self.alive(data):
            if kept:
                return self._still_open(tunnel, data, closed, out)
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
                if kept and (tunnel or self.state.read()):  # with no tunnel here, the run's own clean-up says if it closed: it takes the state away
                    return self._still_open(tunnel, data, closed, out)
                self.state.remove()
                print("stopped: the tunnel and the local server are closed", file=out)
                return 0
            self.sleep(1)
        if kept:
            self._still_open(tunnel, data, closed, out)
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
        try:
            ended = self.tunnel.wait(seconds)
        except Exception:  # noqa: BLE001  a tunnel of another package that can't wait: the run ends now, never past its limit
            ended = True
        if not self.done.is_set():
            held = self.state.read() or {}
            # `--online-stop` marks the state before it closes the tunnel, so that this end is a stop, not the tunnel's own end
            self.reason = self.reason or ("stopped" if held.get("stopping") else "the tunnel ended" if ended else "the time limit")
            if not ended:
                close(self.tunnel)  # the public way in closes first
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
        if code := self._held(out):
            return code
        self.opened = False  # is the way in open: then an end is the end of a run, and not of its start
        # SIGHUP is a closed terminal. Both are set before the start, so that a stop during its 30 seconds ends it cleanly.
        previous = {number: self.signals.signal(number, handler)
                    for number, handler in ((signal.SIGTERM, self._on_term), (signal.SIGHUP, self._on_hangup))}
        try:
            return self._open_and_serve(settings, minutes, out)
        except TunnelError as failed:
            print(failed, file=out)
            return 1
        except (OnlineStop, KeyboardInterrupt):  # Ctrl-C is the person's stop (the tunnel's own session never sees it)
            self.reason = self.reason or ("stopped" if self.opened else "stopped during the tunnel's start")
            return 0
        finally:
            # A second signal must not cut the clean-up halfway (ssh would stay on and the state would stay).
            for number in previous:
                self.signals.signal(number, signal.SIG_IGN)
            self._end(out)
            for number, handler in previous.items():
                self.signals.signal(number, handler if handler is not None else signal.SIG_DFL)

    def _held(self, out):
        """The exit code that ends this start because of the run before it, or 0: one that is on refuses it, and what a killed one left on is closed."""
        held = self.state.read()
        if held and self.stopper.alive(held):
            print("already online until %s. Stop it with --online-stop." % held["ends"] if held.get("ends") else
                  "already online with no time limit. Stop it with --online-stop." if held.get("started") else
                  "already online (starting). Stop it with --online-stop.", file=out)
            return 2
        return 1 if held and self.stopper.stop(out) else 0

    def _open_and_serve(self, settings, minutes, out):
        """Open the tunnel, keep what a stop in another process needs, and serve until the end. The exit code."""
        local = "http://" + netloc(settings.host, settings.port)
        me = {"command": command_of(os.getpid(), self.runner), "pid": os.getpid(), "tunnel": self.tunnel.name}
        try:
            self.state.write(dict(me, record=dict(self.tunnel.record or {}, local=local)))  # so that --online-stop finds a tunnel that a crash in the start left on
        except ValueError as refused:  # the store is inside a git work tree: nothing is opened yet
            print(refused, file=out)
            return 1
        public = self.tunnel.start(settings.host, settings.port)
        self.opened = True
        served, url = self._address(settings, public, out)
        now = self.clock()
        ends = None if minutes is None else zone_time.stamp(now + timedelta(minutes=minutes))
        copied = self.copier(["pbcopy"], url)[0] == 0
        self.state.write(dict(me, record=dict(self.tunnel.record or {}, local=local), url=url, started=zone_time.stamp(now), ends=ends, minutes=minutes, **self.kept))
        self._start_line(out, url, copied, ends, minutes)
        self.watcher = threading.Thread(target=self._watch, args=(None if minutes is None else minutes * 60,), daemon=True)
        self.watcher.start()
        self.serve(served, self.tokens.read)
        return 0

    def _end(self, out):
        """Close the tunnel, whatever ended the run, and say so. An unchecked stop keeps the state, so that --online-stop can try again."""
        self.done.set()
        closed = close(self.tunnel)
        if closed:
            self.state.remove()
        if self.watcher is not None:
            self.watcher.join(timeout=5)
        if self.opened or self.reason or not closed:  # a refused start prints only its sentence
            with contextlib.suppress(OSError):  # the terminal that hung up takes no line
                print("online ended: %s. %s" % (self.reason or ("the server ended" if self.opened else "it did not start"), "The tunnel is closed and the address is gone."
                      if closed else "The tunnel was not checked: look with %s." % self.tunnel.look), file=out)

    def _refusal(self):
        """The sentence that refuses the start, or None: a server over HTTP needs its bearer token."""
        return no_token(self.names) if start_refusal(self.tokens, self.names) else None

    def _address(self, settings, public, out):
        """(the settings served behind the tunnel's `public` host, the connector URL), with the kept secret path or a new one."""
        secret = kept_secret_path(self.path_keeper) if self.path_keeper else None
        if self.path_keeper and secret is None:
            print("this computer keeps no secret path, so this connector URL is new on each start", file=out)
        served = HttpTransportSettings(settings.host, settings.port, allowed_hosts=[public], secret=secret)
        return served, served.connector_url(public)

    def _on_hangup(self, signum, frame):
        """A closed terminal. The server takes no SIGHUP, so an exception here would land inside its event loop and could be
        lost: the public way in closes first, then the server stops as at the time limit."""
        self.reason = self.reason or "stopped"
        close(self.tunnel)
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
    from platform_base.server.phone import main
    main()
