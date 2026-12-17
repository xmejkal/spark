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
from spark_mcp.online import (TUNNELS, Funnel, LocalhostRun, OnlineService, OnlineState, OnlineStop, OnlineStopper, Tunnel,  # noqa: E402
                              TunnelError, chosen_tunnel, command_of, host_in)
from spark_mcp.token_commands import make_path  # noqa: E402
from spark_mcp.token_store import KeychainToken  # noqa: E402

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


LOCAL = "http://127.0.0.1:3917"
#: `tailscale status --json` (the keys that spark reads, from a read of 2026-12-07 with the host replaced) and the ServeConfig of `funnel status --json`.
STATUS = '{"BackendState":"Running","Self":{"DNSName":"mac.tail1234.ts.net.","CapMap":{"funnel":null,"https":null}}}'
EMPTY = "{}"
OURS = '{"TCP":{"443":{"HTTPS":true}},"Web":{"mac.tail1234.ts.net:443":{"Handlers":{"/":{"Proxy":"%s"}}}},"AllowFunnel":{"mac.tail1234.ts.net:443":true}}'
BESIDE = ('{"TCP":{"443":{"HTTPS":true}},"Web":{"mac.tail1234.ts.net:443":{"Handlers":{"/":{"Proxy":"%s"},"/docs":{"Proxy":"http://127.0.0.1:1"}}}}}'
          % LOCAL)
FOREGROUND = '{"Foreground":{"s1":{"TCP":{"443":{"HTTPS":true}}}}}'


class FunnelRunner:
    """A fake `tailscale`, keyed by argv. `off` empties the ServeConfig. Every call is in `calls`."""

    def __init__(self, config=EMPTY, calls=None, status=(0, STATUS), start_code=0):
        self.config, self.calls, self.status, self.start_code = config, [] if calls is None else calls, status, start_code

    def __call__(self, arguments, text=None):
        self.calls.append(arguments)
        if arguments[:3] == ["tailscale", "status", "--json"]:
            return self.status
        if arguments[:4] == ["tailscale", "funnel", "status", "--json"]:
            return (0, self.config) if self.config is not None else (1, "")
        if "off" in arguments:
            self.config = EMPTY
        return self.start_code, ""

    def changed(self):
        return [call for call in self.calls if "--bg" in call or "off" in call]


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

    def test_a_record_with_no_command_is_not_checked_and_sends_no_signal(self):
        sent = []
        tunnel = LocalhostRun({"pid": 4, "command": None}, runner=runner_of({4: "x"}), kill=lambda pid, number: sent.append(pid))
        self.assertIs(tunnel.stop(), False)
        self.assertEqual(sent, [])
        self.assertIs(LocalhostRun(None).stop(), True)

    def test_command_of_is_none_for_a_pid_that_is_gone(self):
        self.assertIsNone(command_of(1, runner_of({})))
        self.assertEqual(command_of(1, runner_of({1: "a b"})), "a b")


class FunnelTest(unittest.TestCase):
    def refused(self, runner, host="127.0.0.1"):
        with self.assertRaises(TunnelError) as caught:
            Funnel(runner=runner).start(host, 3917)
        self.assertEqual(runner.changed(), [])
        return str(caught.exception)

    def test_each_refusal_says_its_next_step_and_changes_nothing(self):
        cases = [
            ("serves 127.0.0.1 or localhost only", FunnelRunner(), "::1"),
            ("did not answer", FunnelRunner(status=(127, "")), "127.0.0.1"),
            ("not connected", FunnelRunner(status=(1, "")), "127.0.0.1"),
            ("not connected", FunnelRunner(status=(0, "not json")), "127.0.0.1"),
            ("not connected", FunnelRunner(status=(0, STATUS.replace("Running", "Stopped"))), "127.0.0.1"),
            ("not signed in", FunnelRunner(status=(0, STATUS.replace("Running", "NeedsLogin"))), "127.0.0.1"),
            ("Funnel is not on", FunnelRunner(status=(0, STATUS.replace('"funnel":null,', ""))), "127.0.0.1"),
            ("Funnel is not on", FunnelRunner(status=(0, STATUS.replace(',"https":null', ""))), "127.0.0.1"),
            ("no host name", FunnelRunner(status=(0, STATUS.replace("mac.tail1234.ts.net.", "no space"))), "127.0.0.1"),
            ("no answer that spark can read", FunnelRunner(config=None), "127.0.0.1"),
            ("serves something that spark did not start", FunnelRunner(config=OURS % "http://127.0.0.1:9"), "127.0.0.1"),
            ("serves something that spark did not start", FunnelRunner(config=BESIDE), "127.0.0.1"),
            ("serves something that spark did not start", FunnelRunner(config=FOREGROUND), "127.0.0.1"),
            ("probably a leftover of a spark run", FunnelRunner(config=OURS % LOCAL), "127.0.0.1"),
        ]
        for word, runner, host in cases:
            self.assertIn(word, self.refused(runner, host), (word, runner.config, runner.status))

    def test_a_busy_443_beside_a_leftover_is_not_a_leftover(self):
        self.assertNotIn("leftover", self.refused(FunnelRunner(config=BESIDE)))

    def test_the_happy_path_gives_the_host_with_no_dot_the_exact_bg_command_and_the_record(self):
        runner = FunnelRunner()
        funnel = Funnel(runner=runner)
        self.assertEqual(funnel.start("localhost", 3917), "mac.tail1234.ts.net")
        self.assertEqual(runner.changed(), [["tailscale", "funnel", "--bg", "--https=443", "http://localhost:3917"]])
        self.assertEqual(funnel.record, {"local": "http://localhost:3917"})

    def test_a_bg_that_fails_is_an_error_and_turns_off_only_exactly_our_handler(self):
        class Half(FunnelRunner):
            def __call__(self_, arguments, text=None):
                if "--bg" in arguments:
                    self_.calls.append(arguments)
                    self_.config = self_.after
                    return 1, ""
                return super().__call__(arguments, text)
        for after, offs in ((OURS % LOCAL, 1), (BESIDE, 0), (EMPTY, 0)):
            runner = Half()
            runner.after = after
            with self.assertRaises(TunnelError) as caught:
                Funnel(runner=runner).start("127.0.0.1", 3917)
            self.assertIn("did not start (exit 1)", str(caught.exception))
            self.assertEqual(sum("off" in call for call in runner.calls), offs, after)

    def test_a_stop_from_a_record_turns_off_exactly_our_handler_once(self):
        runner = FunnelRunner(config=OURS % LOCAL)
        funnel = Funnel({"local": LOCAL}, runner=runner)
        self.assertTrue(funnel.stop())
        self.assertTrue(funnel.stop())  # the second finds 443 free and runs no second off
        self.assertEqual(runner.changed(), [["tailscale", "funnel", "--https=443", "off"]])

    def test_a_stop_leaves_what_is_not_exactly_ours_and_says_it_did_not_check(self):
        for config in (OURS % "http://127.0.0.1:9", BESIDE, FOREGROUND, None):
            runner = FunnelRunner(config=config)
            self.assertIs(Funnel({"local": LOCAL}, runner=runner).stop(), False, config)
            self.assertEqual(runner.changed(), [], config)

    def test_a_stop_with_nothing_on_443_or_no_record_is_true_and_changes_nothing(self):
        for record in ({"local": LOCAL}, None, {}):
            runner = FunnelRunner()
            self.assertIs(Funnel(record, runner=runner).stop(), True)
            self.assertEqual(runner.changed(), [])

    def test_wait_is_true_once_stop_ran_and_false_at_a_short_limit(self):
        funnel = Funnel(runner=FunnelRunner())
        self.assertFalse(funnel.wait(0.05))
        funnel.stop()
        self.assertTrue(funnel.wait(0.05))

    def test_the_registry_has_both_and_the_setting_chooses(self):
        self.assertEqual(sorted(TUNNELS), ["funnel", "localhost.run"])


class OnlineSettingTest(unittest.TestCase):
    def test_given_wins_then_the_setting_then_the_default_and_a_bad_name_gives_none(self):
        self.assertEqual(chosen_tunnel("localhost.run", {"SPARK_MCP_TUNNEL": "funnel"}), "localhost.run")
        self.assertEqual(chosen_tunnel(None, {"SPARK_MCP_TUNNEL": " funnel "}), "funnel")
        self.assertEqual(chosen_tunnel(None, {}), "localhost.run")
        self.assertIsNone(chosen_tunnel(None, {"SPARK_MCP_TUNNEL": "nope"}))


class FakeKeychain:
    """A keychain in memory: `keeps=False` keeps nothing, like a Keychain that a sandbox blocks."""

    def __init__(self, keeps=True, held=None):
        self.keeps, self.held, self.writes = keeps, held, 0

    def read(self):
        return self.held

    def write(self, value):
        self.writes += 1
        if self.keeps:
            self.held = value


class MakePathTest(unittest.TestCase):
    def test_a_new_path_is_kept_differs_from_the_old_and_is_not_in_the_output(self):
        keychain, out = FakeKeychain(held="o" * 32), io.StringIO()
        self.assertEqual(make_path(keychain, out), 0)
        self.assertNotEqual(keychain.held, "o" * 32)
        self.assertNotIn(keychain.held, out.getvalue())
        self.assertIn("remove the spark connector and add it again", out.getvalue())

    def test_a_path_that_is_not_kept_gives_exit_1(self):
        for keychain in (FakeKeychain(keeps=False), FakeKeychain(keeps=False, held="o" * 32)):
            out = io.StringIO()
            self.assertEqual(make_path(keychain, out), 1)
            self.assertIn("Nothing was changed", out.getvalue())

    def test_the_keychain_of_the_path_sends_its_account_on_stdin_and_never_in_argv(self):
        calls = []
        KeychainToken("spark-mcp", runner=lambda arguments, text=None: calls.append((arguments, text)) or (0, ""), account="path").write("x" * 32)
        self.assertEqual(calls[0][0], ["security", "-i"])
        self.assertIn("-a path ", calls[0][1])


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
        return True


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
                return True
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


    def test_a_stale_record_with_no_command_says_that_the_tunnel_was_not_checked(self):
        self.write(record={"local": "http://127.0.0.1:1"})
        out = io.StringIO()
        stopper = self.stopper({})
        stopper.tunnels = {"localhost.run": lambda record: LocalhostRun(record)}
        self.assertEqual(stopper.stop(out), 0)
        self.assertIn("not checked", out.getvalue())
        self.assertNotIn("tunnel is closed", out.getvalue())
        self.assertIsNone(self.state.read())

    def test_a_stale_record_of_an_unknown_tunnel_says_the_same(self):
        self.write(tunnel="nope")
        out = io.StringIO()
        self.assertEqual(self.stopper({}).stop(out), 0)
        self.assertIn("(nope) was not checked", out.getvalue())

    def test_a_stale_funnel_state_from_the_crash_window_turns_443_off_through_the_runner(self):
        local = "http://127.0.0.1:3917"
        calls = []
        self.write(tunnel="funnel", record={"local": local})
        stopper = OnlineStopper(self.state, tunnels={"funnel": lambda record: Funnel(record, runner=FunnelRunner(OURS % local, calls))},
                                runner=runner_of({}))
        out = io.StringIO()
        self.assertEqual(stopper.stop(out), 0)
        self.assertIn(["tailscale", "funnel", "--https=443", "off"], calls)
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
        self.assertEqual((held["command"], held["pid"], held["tunnel"], held["record"]), (OWN, os.getpid(), "localhost.run", {"pid": 4, "command": "ssh fake", "local": "http://127.0.0.1:4321"}))
        self.assertTrue(held["url"].startswith("https://abc123def.lhr.life/"))
        self.assertTrue(held["ends"])

    def test_the_served_settings_allow_loopback_and_the_tunnel_host_on_the_settings_port(self):
        tunnel = FakeTunnel(ends=False)
        self.run_it(self.service(tunnel, self.serve_until_stopped))
        served, announce, graceful = self.served[0]
        self.assertEqual(served.allowed_hosts(), LOOPBACK_PATTERNS + ["abc123def.lhr.life"])
        self.assertEqual((served.port, tunnel.started_on, announce, graceful), (4321, ("127.0.0.1", 4321), False, 5))

    def test_a_kept_path_gives_the_same_connector_url_on_two_runs_and_an_empty_keychain_gets_one_write(self):
        keychain, urls = FakeKeychain(), []
        for _ in range(2):
            service = self.service(FakeTunnel(ends=False), self.serve_until_stopped)
            service.path_keeper = keychain
            self.run_it(service)
            urls.append(self.served[-1][0].connector_url("h"))
            self.server_stopped.clear()
        self.assertEqual(urls[0], urls[1])
        self.assertEqual(keychain.writes, 1)

    def test_a_keychain_that_keeps_nothing_warns_and_serves_a_url_that_works(self):
        service = self.service(FakeTunnel(ends=False), self.serve_until_stopped)
        service.path_keeper = FakeKeychain(keeps=False)
        code, said, _ = self.run_it(service)
        self.assertEqual(code, 0)
        self.assertIn("keeps no secret path", said)
        self.assertTrue(self.served[0][0].path.endswith("/mcp"))

    def test_a_refused_start_makes_no_keychain_call_prints_no_end_line_and_leaves_no_state(self):
        class Broken(FakeTunnel):
            def start(self, host, port):
                raise TunnelError("refused")
        service = self.service(Broken(), self.serve_until_stopped)
        service.path_keeper = keychain = FakeKeychain()
        code, said, _ = self.run_it(service)
        self.assertEqual((code, keychain.writes), (1, 0))
        self.assertIn("refused", said)
        self.assertNotIn("online ended", said)
        self.assertIsNone(self.state.read())

    def test_a_stop_during_the_start_cleans_up_through_the_handler_and_the_state_is_there_during_it(self):
        handlers, seen = {}, {}

        class Signals:
            def signal(self_, number, handler):
                handlers[number] = handler
                return signal.SIG_DFL

        class Slow(FakeTunnel):
            def start(this, host, port):
                seen["state"] = self.state.read()
                handlers[signal.SIGTERM](signal.SIGTERM, None)  # a SIGTERM arrives while the tunnel starts

        service = self.service(Slow(), self.serve_until_stopped)
        service.signals = Signals()
        code, said, _ = self.run_it(service)
        self.assertEqual(code, 0)
        self.assertEqual(service.tunnel.stops, 1)
        self.assertIsNone(self.state.read())
        self.assertIn("stopped during the tunnel's start", said)
        self.assertEqual((seen["state"]["pid"], seen["state"]["tunnel"], seen["state"]["record"]), (os.getpid(), "localhost.run", {"local": "http://127.0.0.1:4321"}))
        self.assertNotIn("ends", seen["state"])

    def test_a_closed_terminal_stops_the_tunnel_removes_the_state_and_exits_0_though_the_end_line_cannot_be_written(self):
        class HungUp(Out):
            gone = False

            def write(self_, text):
                if self_.gone:
                    raise OSError(5, "Input/output error")
                return super().write(text)

        out, tunnel = HungUp(), FakeTunnel(events=self.events)
        before = signal.getsignal(signal.SIGHUP)

        def hang_up(*arguments, **keywords):
            out.gone = True
            self.assertNotIn(signal.getsignal(signal.SIGHUP), (signal.SIG_DFL, before))  # else the raise below would end the test run
            signal.raise_signal(signal.SIGHUP)  # the handler returns: an exception would be lost in the server's event loop
            self.assertEqual(self.events[:2], ["tunnel.stop", "stop_server"])

        self.assertEqual(self.service(tunnel, hang_up).run(self.settings, 2, out), 0)
        self.assertGreaterEqual(tunnel.stops, 1)
        self.assertIsNone(self.state.read())
        self.assertEqual(signal.getsignal(signal.SIGHUP), before)

    def test_a_stop_that_was_not_checked_keeps_the_state_and_names_the_command_of_its_tunnel(self):
        for tunnel, command in ((FakeTunnel(ends=False), "ps -p"), (Funnel(runner=FunnelRunner(config=None)), "tailscale funnel status")):
            tunnel.look = tunnel.look or LocalhostRun.look  # the fake stands in for localhost.run
            tunnel.record = {"local": LOCAL}
            tunnel.stop = lambda: False
            service = self.service(tunnel, self.serve_until_stopped)
            if isinstance(tunnel, Funnel):
                tunnel.start = lambda host, port: "mac.tail1234.ts.net"
            else:
                tunnel.start = lambda host, port: "abc123def.lhr.life"
            code, said, _ = self.run_it(service)
            self.assertEqual(code, 0)
            self.assertIsNotNone(self.state.read())  # --online-stop can try again
            self.assertIn("was not checked: look with " + command, said)
            self.assertNotIn("tunnel is closed", said)
            self.state.remove()
            self.server_stopped.clear()
        self.run_it(self.service(FakeTunnel(ends=False), self.serve_until_stopped))
        self.assertIsNone(self.state.read())  # a checked stop removes it

    def test_a_held_state_with_no_ends_and_a_live_pid_is_refused_as_starting(self):
        self.state.write({"command": OWN, "pid": 9, "tunnel": "localhost.run", "record": {}})
        service = self.service(FakeTunnel(), self.serve_until_stopped)
        service.stopper.runner = runner_of({9: OWN})
        code, said, _ = self.run_it(service)
        self.assertEqual(code, 2)
        self.assertIn("already online (starting)", said)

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
