"""What the Funnel tunnel (`online.Funnel`) asks of Tailscale and says to the person: its sentences, its ports and the
reads of `tailscale funnel status`. It runs nothing itself: the caller hands in its runner."""
import json

FUNNEL_LOOPBACK = ("--tunnel funnel serves 127.0.0.1 or localhost only: Tailscale loses the brackets of an IPv6 address. "
                   "Start without --host ::1")
NO_TAILSCALE = ("the tailscale command did not answer: install Tailscale (tailscale.com/download) with its command line and sign in, "
                "or use --tunnel localhost.run")
TAILSCALE_STOPPED = ("Tailscale is not connected: open the Tailscale app and connect, then start again "
                     "(from an agent's sandbox, run it in your own terminal)")
TAILSCALE_SIGNED_OUT = "Tailscale is not signed in: sign in in the Tailscale app, then start again"
FUNNEL_OFF = ("Funnel is not on for your tailnet: in Tailscale's admin console turn on HTTPS certificates (DNS) and the funnel attribute "
              "(Access controls), then start again")
PORT_LEFTOVER = ("port %d already proxies to this server's port: probably a leftover of a run that ended hard. "
                 "Turn it off with tailscale funnel --https=%d off, then start again")
PORT_BUSY = ("port %d of this Mac's Tailscale already serves something that this server did not start, so it is left on. "
             "Look with tailscale funnel status. If you no longer need it, turn it off yourself (tailscale funnel --https=%d off), "
             "then start again. A second app gets its own port with the tunnel's setting `port` (<APP>_TUNNEL_PORT)")
NO_FUNNEL_STATUS = "tailscale funnel status gave no answer that can be read, so nothing is started on its port"
#: The ports that Tailscale Funnel serves (tailscale.com/kb/1223/funnel); 443 is the one with no port in the address.
FUNNEL_PORTS = (443, 8443, 10000)
SIGNED_OUT_STATES = ("NeedsLogin", "NeedsMachineAuth", "NoState")


def tailscale_json(runner, *arguments):
    """(exit code, the parsed JSON object or None) of one `tailscale` command."""
    code, said = runner(["tailscale", *arguments])
    try:
        found = json.loads(said)
    except ValueError:
        return code, None
    return code, found if isinstance(found, dict) else None


def funnel_port(value):
    """(the Funnel port that the setting `value` names, None) or (None, the sentence that refuses it). Nothing given is 443."""
    if value in (None, ""):
        return 443, None
    try:
        port = int(value) if isinstance(value, str) else value
    except ValueError:
        port = None
    if isinstance(port, bool) or port not in FUNNEL_PORTS:
        return None, "the funnel tunnel's port (<APP>_TUNNEL_PORT) is 443, 8443 or 10000, the ports that Tailscale Funnel serves; not %r" % (value,)
    return int(port), None


def port_busy(config, port=443):
    """True when `port` is served, in the background (`TCP`) or by a foreground session (`Foreground[*].TCP`)."""
    return any(str(port) in (c.get("TCP") or {}) for c in [config, *(config.get("Foreground") or {}).values()])


def machine(runner):
    """(what Tailscale says of this computer, None), or (None, the sentence why no Funnel can open from it)."""
    code, status = tailscale_json(runner, "status", "--json")
    if code == 127:
        return None, NO_TAILSCALE
    if code != 0 or status is None:
        return None, TAILSCALE_STOPPED
    if status.get("BackendState") in SIGNED_OUT_STATES:
        return None, TAILSCALE_SIGNED_OUT
    if status.get("BackendState") != "Running":
        return None, TAILSCALE_STOPPED
    me = status.get("Self") or {}
    return (me, None) if {"funnel", "https"} <= set(me.get("CapMap") or {}) else (None, FUNNEL_OFF)


def start_refusal(runner, port, held):
    """The sentence that refuses a Funnel start on `port`, or None. The port that the app's kept run `held` serves is free: a start ends that run first."""
    refused = machine(runner)[1]
    if refused:
        return refused
    code, config = tailscale_json(runner, "funnel", "status", "--json")
    if code != 0 or config is None:
        return NO_FUNNEL_STATUS
    record = (held or {}).get("record")
    its = isinstance(record, dict) and held.get("tunnel") == "funnel" and (record.get("port") or 443) == port
    local = record.get("local") if its else None
    return PORT_BUSY % (port, port) if port_busy(config, port) and not (local and ours(config, local, port)) else None


def ours(config, local, port=443):
    """The `Web` key of `port` whose handlers are exactly one proxy to `local`, else None: only that one is ours to turn off."""
    return next((key for key, web in (config.get("Web") or {}).items() if key.endswith(":%d" % port) and
                 (web or {}).get("Handlers") == {"/": {"Proxy": local}}), None)
