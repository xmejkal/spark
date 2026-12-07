"""P1752: `--online`, the tunnel and the server in one command and one stop path, with no network and no SDK, and never the real Keychain.
A real child process stands in for ssh; every other part is a fake."""

import contextlib
import io
import json
import os
import signal
import stat
import sys
import tempfile
import threading
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "servers" / "mcp"))

from spark_mcp.http_settings import LOOPBACK_PATTERNS, HttpTransportSettings  # noqa: E402
from spark_mcp.online import (LocalhostRun, OnlineService, OnlineState, OnlineStop, OnlineStopper, Tunnel, TunnelError,  # noqa: E402
                              command_of, host_in)

#: The host line of localhost.run's real output (a run of 2026-12-07, ssh -T, no tty), with the host replaced.
RECORDED = "abc123def.lhr.life tunneled with tls termination, https://abc123def.lhr.life\r"
OWN = "python -m spark_mcp --online"
TOKEN = "T" * 43


class Out(io.StringIO):
    def __init__(self, tty=False):
        super().__init__()
        self.tty = tty

    def isatty(self):
        return self.tty


def runner_of(commands):
    """A fake `ps`: `commands` maps a pid to the command that `ps -p PID -o command=` shows; any other pid is gone."""
    def run(arguments, text=None):
        shown = commands.get(int(arguments[2]))
        return (0, shown + "\n") if shown else (1, "")
    return run


class HostLineTest(unittest.TestCase):
    def test_the_recorded_line_gives_its_host(self):
        self.assertEqual(host_in(RECORDED), "abc123def.lhr.life")

    def test_the_banner_a_path_a_port_a_space_and_a_quote_give_none(self):
        for line in ("Welcome to localhost.run!", "** your connection id is 1.2.3.4:5, please mention it **",
                     "create an account and add your key for a longer lasting domain name. see https://localhost.run/docs/forever-free/",
                     "a.lhr.life tunneled with tls termination, https://a.lhr.life/path", "x tunneled with tls termination, https://a.lhr.life:8080",
                     "x tunneled with tls termination, https://a b.lhr.life", "x tunneled with tls termination, https://a'b.lhr.life",
                     "x tunneled with tls termination, https://"):
            self.assertIsNone(host_in(line), line)


class AChild(LocalhostRun):
    """ssh is a Python child that prints `script`'s output."""
    script = "import time; time.sleep(60)"

    def command(self, host, port):
        return [sys.executable, "-c", self.script]


class TunnelTest(unittest.TestCase):
    def test_a_child_that_prints_the_host_line_gives_the_host_and_a_record_and_stop_waits_on_it(self):
        class Prints(AChild):
            script = "import sys, time; print(%r); sys.stdout.flush(); time.sleep(60)" % RECORDED
        tunnel = Prints()
        self.assertEqual(tunnel.start("127.0.0.1", 3917), "abc123def.lhr.life")
        self.assertEqual(tunnel.record["pid"], tunnel.child.pid)
        self.assertIsNotNone(tunnel.record["command"])
        self.assertFalse(tunnel.wait(0.05))
        tunnel.stop()
        self.assertIsNotNone(tunnel.child.poll())
        self.assertTrue(tunnel.wait(1))
        tunnel.stop()  # idempotent

    def test_ssh_runs_in_its_own_session_so_ctrl_c_does_not_reach_it(self):
        class Prints(AChild):
            script = "import sys, time; print(%r); sys.stdout.flush(); time.sleep(60)" % RECORDED
        tunnel = Prints()
        tunnel.start("127.0.0.1", 3917)
        self.addCleanup(tunnel.stop)
        self.assertNotEqual(os.getpgid(tunnel.child.pid), os.getpgid(0))

    def test_a_child_that_exits_with_no_host_gives_an_error_that_shows_no_output_line(self):
        class Fails(AChild):
            script = "import sys; print('SECRET BANNER LINE'); sys.exit(1)"
        with self.assertRaises(TunnelError) as caught:
            Fails().start("127.0.0.1", 3917)
        self.assertNotIn("SECRET BANNER LINE", str(caught.exception))

    def test_a_silent_child_gives_an_error_at_the_deadline_and_is_stopped(self):
        silent = AChild(deadline=0.3)
        with self.assertRaises(TunnelError):
            silent.start("127.0.0.1", 3917)
        self.assertIsNotNone(silent.child.poll())

    def test_an_ipv6_host_goes_in_brackets_in_the_forward(self):
        self.assertIn("80:[::1]:3917", LocalhostRun().command("::1", 3917))

    def test_a_fresh_tunnel_from_a_record_signals_only_a_pid_whose_whole_command_matches(self):
        record = {"pid": 77, "command": "ssh -T -R 80:127.0.0.1:3917 nokey@localhost.run"}
        for shown, signalled in ((record["command"], True), (record["command"] + " extra", False), ("<defunct>", False), (None, False)):
            sent = []
            LocalhostRun(record, runner=runner_of({77: shown} if shown else {}), kill=lambda pid, number: sent.append((pid, number))).stop()
            self.assertEqual(sent, [(77, signal.SIGTERM)] if signalled else [], shown)

    def test_command_of_is_none_for_a_pid_that_is_gone(self):
        self.assertIsNone(command_of(1, runner_of({})))
        self.assertEqual(command_of(1, runner_of({1: "a b"})), "a b")


class StateTest(unittest.TestCase):
    def test_the_file_is_0600_and_read_gives_what_was_written_and_remove_removes_it(self):
        with tempfile.TemporaryDirectory() as folder:
            state = OnlineState(Path(folder) / "mcp-online.json")
            self.assertIsNone(state.read())
            state.write({"pid": 5})
            self.assertEqual(stat.S_IMODE(state.path.stat().st_mode), 0o600)
            self.assertEqual(state.read(), {"pid": 5})
            state.remove()
            state.remove()
            self.assertIsNone(state.read())

    def test_the_default_path_is_in_the_store(self):
        with tempfile.TemporaryDirectory() as folder, unittest.mock.patch.dict(os.environ, {"SPARK_HOME": folder}):
            self.assertEqual(OnlineState().path, Path(folder) / "mcp-online.json")


class FakeTunnel(Tunnel):
    """`ends`: True gives wait() True at once, False gives False at once, None blocks until stop() (the Event)."""
    name = "localhost.run"

    def __init__(self, record=None, ends=None, events=None, before=None):
        super().__init__(record)
        self.before = before
        self.ends, self.events, self.release, self.waited, self.stops = ends, [] if events is None else events, threading.Event(), None, 0

    def start(self, host, port):
        self.started_on = (host, port)
        self.record = {"pid": 4, "command": "ssh fake"}
        return "abc123def.lhr.life"

    def wait(self, seconds):
        self.waited = seconds
        if self.before:
            self.before()
        if self.ends is None:
            self.release.wait(10)
            return False
        return self.ends

    def stop(self):
        self.stops += 1
        self.events.append("tunnel.stop")
        self.release.set()


class StopperTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.state = OnlineState(Path(self.folder.name) / "mcp-online.json")
        self.stopped, self.sent, self.slept = [], [], []

    def stopper(self, commands):
        class Recorded(FakeTunnel):
            def stop(this):
                self.stopped.append(this.record)
                self.marked = self.state.read().get("stopping")
        return OnlineStopper(self.state, tunnels={"localhost.run": Recorded}, runner=runner_of(commands),
                             kill=lambda pid, number: self.sent.append((pid, number)), sleep=self.slept.append)

    def write(self, **more):
        self.state.write(dict({"command": OWN, "pid": 9, "tunnel": "localhost.run", "record": {"pid": 4}}, **more))

    def test_with_no_file_it_says_nothing_online_and_exits_0(self):
        out = io.StringIO()
        self.assertEqual(self.stopper({}).stop(out), 0)
        self.assertIn("nothing online", out.getvalue())

    def test_a_stale_state_closes_the_tunnel_signals_nobody_and_removes_the_file(self):
        self.write()
        self.assertEqual(self.stopper({}).stop(io.StringIO()), 0)
        self.assertEqual(self.stopped, [{"pid": 4}])
        self.assertEqual(self.sent, [])
        self.assertIsNone(self.state.read())

    def test_a_match_stops_the_tunnel_first_then_signals_once_and_waits_until_ps_no_longer_shows_it(self):
        self.write()
        commands = {9: OWN}
        stopper = self.stopper(commands)
        stopper.sleep = lambda seconds: commands.clear()  # the supervisor goes during the first wait
        out = io.StringIO()
        self.assertEqual(stopper.stop(out), 0)
        self.assertEqual(self.stopped, [{"pid": 4}])
        self.assertTrue(self.marked)  # the run reads the mark, so its end line says "stopped"
        self.assertEqual(self.sent, [(9, signal.SIGTERM)])
        self.assertIn("stopped", out.getvalue())
        self.assertIsNone(self.state.read())

    def test_a_command_that_is_online_stop_and_not_online_gets_no_signal(self):
        self.write()
        self.assertEqual(self.stopper({9: OWN + "-stop"}).stop(io.StringIO()), 0)
        self.assertEqual(self.sent, [])

    def test_a_pid_that_ps_still_shows_after_15_seconds_gives_the_still_stopping_line_and_no_second_signal(self):
        self.write()
        out = io.StringIO()
        self.assertEqual(self.stopper({9: OWN}).stop(out), 0)
        self.assertEqual(len(self.slept), 15)
        self.assertEqual(self.sent, [(9, signal.SIGTERM)])
        self.assertIn("still stopping", out.getvalue())
        self.assertIn("tunnel is closed", out.getvalue())


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.state = OnlineState(Path(self.folder.name) / "mcp-online.json")
        self.events, self.copied, self.served, self.seen = [], [], [], {}
        self.server_stopped = threading.Event()
        self.settings = HttpTransportSettings(port=4321)

    def service(self, tunnel, serve, token=TOKEN):
        class Tokens:
            def read(self_):
                return token
        stopper = OnlineStopper(self.state, tunnels={"localhost.run": FakeTunnel}, runner=runner_of({}))

        def copier(arguments, text=None):
            self.copied.append((arguments, text))
            return 0, ""

        def stop_server():
            self.events.append("stop_server")
            self.server_stopped.set()
        return OnlineService(tunnel, Tokens(), serve, self.state, stopper, copier=copier, stop_server=stop_server,
                             runner=runner_of({os.getpid(): OWN}))

    def serve_until_stopped(self, settings, read_token, announce, graceful_seconds):
        self.served.append((settings, announce, graceful_seconds))
        self.seen["mode"] = stat.S_IMODE(self.state.path.stat().st_mode)
        self.seen["state"] = self.state.read()
        self.server_stopped.wait(10)

    def run_it(self, service, minutes=2, tty=False):
        out = Out(tty)
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            code = service.run(self.settings, minutes, out)
        return code, out.getvalue(), stdout.getvalue()

    def test_with_no_token_it_exits_2_starts_no_tunnel_and_shows_the_make_token_line(self):
        tunnel = FakeTunnel()
        code, said, _ = self.run_it(self.service(tunnel, self.serve_until_stopped, token=None))
        self.assertEqual(code, 2)
        self.assertFalse(hasattr(tunnel, "started_on"))
        self.assertIn("-m spark_mcp --make-token", said)
        self.assertIn("no token", said)

    def test_a_run_that_is_online_already_is_refused_with_exit_2(self):
        self.state.write({"command": OWN, "pid": 9, "tunnel": "localhost.run", "record": {}, "ends": "2026-12-07T20:00:00+01:00"})
        service = self.service(FakeTunnel(), self.serve_until_stopped)
        service.stopper.runner = runner_of({9: OWN})
        tunnel = service.tunnel
        code, said, _ = self.run_it(service)
        self.assertEqual(code, 2)
        self.assertIn("already online until 2026-12-07T20:00:00+01:00", said)
        self.assertFalse(hasattr(tunnel, "started_on"))

    def test_a_stale_state_closes_the_old_tunnel_before_a_new_start(self):
        self.state.write({"command": OWN, "pid": 9, "tunnel": "localhost.run", "record": {"pid": 4}})
        closed = []
        service = self.service(FakeTunnel(ends=False), self.serve_until_stopped)
        service.stopper.tunnels = {"localhost.run": lambda record: type("Old", (), {"stop": lambda self_: closed.append(record)})()}
        self.assertEqual(self.run_it(service)[0], 0)
        self.assertEqual(closed, [{"pid": 4}])

    def test_a_tunnel_error_gives_its_sentence_and_exit_1(self):
        class Broken(FakeTunnel):
            def start(self, host, port):
                raise TunnelError("localhost.run gave no host")
        code, said, _ = self.run_it(self.service(Broken(), self.serve_until_stopped))
        self.assertEqual(code, 1)
        self.assertIn("localhost.run gave no host", said)
        self.assertIsNone(self.state.read())

    def test_the_time_limit_stops_the_tunnel_before_the_server_and_exits_0(self):
        tunnel = FakeTunnel(ends=False, events=self.events)
        code, said, _ = self.run_it(self.service(tunnel, self.serve_until_stopped), minutes=2)
        self.assertEqual(code, 0)
        self.assertEqual(tunnel.waited, 120)
        self.assertLess(self.events.index("tunnel.stop"), self.events.index("stop_server"))
        self.assertEqual(self.events.count("stop_server"), 1)
        self.assertIsNone(self.state.read())
        self.assertIn("the time limit", said)

    def test_a_tunnel_that_ended_early_ends_the_run_with_exit_0_and_says_so(self):
        code, said, _ = self.run_it(self.service(FakeTunnel(ends=True), self.serve_until_stopped))
        self.assertEqual(code, 0)
        self.assertIn("the tunnel ended", said)
        self.assertIsNone(self.state.read())

    def test_a_stop_from_online_stop_says_stopped_even_though_the_tunnel_ended_first(self):
        tunnel = FakeTunnel(ends=True, before=lambda: self.state.write(dict(self.state.read(), stopping=True)))
        code, said, _ = self.run_it(self.service(tunnel, self.serve_until_stopped))
        self.assertEqual(code, 0)
        self.assertIn("online ended: stopped.", said)

    def test_a_reason_that_is_set_is_kept_when_the_stop_signal_arrives_after_it(self):
        def terminated(*arguments, **keywords):
            self.server_stopped.wait(10)
            raise OnlineStop
        code, said, _ = self.run_it(self.service(FakeTunnel(ends=False), terminated))
        self.assertIn("online ended: the time limit.", said)

    def test_ctrl_c_stops_the_tunnel_removes_the_state_runs_no_stop_server_and_exits_0(self):
        def interrupted(*arguments, **keywords):
            raise KeyboardInterrupt
        tunnel = FakeTunnel(events=self.events)
        service = self.service(tunnel, interrupted)
        code, said, _ = self.run_it(service)
        service.watcher.join(5)  # the watcher saw the stop, and it must not call stop_server after `done`
        self.assertEqual(code, 0)
        self.assertGreaterEqual(tunnel.stops, 1)
        self.assertNotIn("stop_server", self.events)
        self.assertIsNone(self.state.read())
        self.assertIn("online ended: stopped.", said)

    def test_a_sigterm_that_reaches_the_server_is_a_normal_end_with_exit_0(self):
        def terminated(*arguments, **keywords):
            raise OnlineStop
        tunnel = FakeTunnel()
        code, _, _ = self.run_it(self.service(tunnel, terminated))
        self.assertEqual(code, 0)
        self.assertGreaterEqual(tunnel.stops, 1)

    def test_an_other_error_keeps_its_own_exit_and_the_tunnel_still_stops(self):
        def exits(*arguments, **keywords):
            raise SystemExit(1)
        tunnel = FakeTunnel()
        with self.assertRaises(SystemExit) as caught:
            self.run_it(self.service(tunnel, exits))
        self.assertEqual(caught.exception.code, 1)
        self.assertGreaterEqual(tunnel.stops, 1)
        self.assertIsNone(self.state.read())

    def test_after_run_the_sigterm_handler_is_the_one_from_before(self):
        before = signal.signal(signal.SIGTERM, signal.SIG_DFL)
        try:
            self.run_it(self.service(FakeTunnel(ends=False), self.serve_until_stopped))
            self.assertEqual(signal.getsignal(signal.SIGTERM), signal.SIG_DFL)
        finally:
            signal.signal(signal.SIGTERM, before)

    def test_the_url_is_shown_to_a_terminal_only_and_copied_in_both_cases(self):
        for tty in (True, False):
            self.copied.clear()
            _, said, _ = self.run_it(self.service(FakeTunnel(ends=False), self.serve_until_stopped), tty=tty)
            url = self.served[-1][0].connector_url("abc123def.lhr.life")
            self.assertEqual(url in said, tty)
            self.assertEqual(self.copied, [(["pbcopy"], url)])
            self.server_stopped.clear()

    def test_the_state_is_private_and_holds_the_url_and_the_tunnel_record_while_it_runs(self):
        self.run_it(self.service(FakeTunnel(ends=False), self.serve_until_stopped))
        self.assertEqual(self.seen["mode"], 0o600)
        held = self.seen["state"]
        self.assertEqual((held["command"], held["pid"], held["tunnel"], held["record"]), (OWN, os.getpid(), "localhost.run", {"pid": 4, "command": "ssh fake"}))
        self.assertTrue(held["url"].startswith("https://abc123def.lhr.life/"))
        self.assertTrue(held["ends"])

    def test_the_served_settings_allow_loopback_and_the_tunnel_host_on_the_settings_port(self):
        tunnel = FakeTunnel(ends=False)
        self.run_it(self.service(tunnel, self.serve_until_stopped))
        served, announce, graceful = self.served[0]
        self.assertEqual(served.allowed_hosts(), LOOPBACK_PATTERNS + ["abc123def.lhr.life"])
        self.assertEqual((served.port, tunnel.started_on, announce, graceful), (4321, ("127.0.0.1", 4321), False, 5))

    def test_the_token_is_in_no_output_no_state_and_no_stdout(self):
        service = self.service(FakeTunnel(ends=False), self.serve_until_stopped)
        _, said, printed = self.run_it(service, tty=True)
        self.assertNotIn(TOKEN, said + printed + json.dumps(self.seen["state"]))
        self.assertNotIn(TOKEN, json.dumps(self.copied))


class CommandPageTest(unittest.TestCase):
    """commands/online.md: the page of /spark:online lists only its two lines and says where the URL is."""

    def test_the_page_lists_only_serve_sh_online_and_online_stop_and_names_the_clipboard(self):
        text = (ROOT / "commands" / "online.md").read_text(encoding="utf-8")
        tools = [line for line in text.splitlines() if line.startswith("allowed-tools:")][0]
        self.assertEqual(tools.count("Bash("), 2)
        self.assertIn("servers/mcp/serve.sh --online*", tools)
        self.assertIn("servers/mcp/serve.sh --online-stop", tools)
        self.assertIn("on the person's clipboard", text)
        self.assertIn("Never read `mcp-online.json`", text)


if __name__ == "__main__":
    unittest.main()
