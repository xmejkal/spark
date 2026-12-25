"""Where this process runs: on the owner's own machine (`mac`: the Mac, a Pi at home) or on any other host (`cloud`), in
the words of `ports.PLACES`. The machine says it in `PLATFORM_PLACE`; no file of a repository and no flag does. A Mac that
says nothing is the owner's, as before; any other system must say, because a Linux box may be a Pi or a rented server.
In doubt the place is not known, and what needs the owner's machine is refused (specs/hosting/away.md). Stdlib only.

The variable is the machine's claim, not a proof: a rented host that sets `mac` passes, so only the owner sets it, and
never to get past a refusal. A cloud session is `cloud`. A test with made-up data sets `mac` in its own setup, and a
demo with made-up data for its one command; a container on the owner's Mac gets it in its compose file, never in an image.
"""
import os
import sys

#: The variable of the machine that names its place: `mac` or `cloud`.
PLACE = "PLATFORM_PLACE"
OWN, AWAY = "mac", "cloud"
#: Variables that a rented platform sets itself (Fly.io, Render, Railway, Heroku, Cloud Run): with one of them the place
#: is never the owner's machine. shortcut: a short list of known hosts, add a name when an app goes to a new one
HOST_MARKERS = ("FLY_APP_NAME", "FLY_MACHINE_ID", "RENDER", "RAILWAY_ENVIRONMENT", "DYNO", "K_SERVICE")


def _marker(environ):
    return next((name for name in HOST_MARKERS if environ.get(name, "").strip()), None)


def here(environ=None, system=None):
    """`mac` or `cloud`, or a ValueError of one sentence when the machine does not say, or says two things. `system` is
    `sys.platform`."""
    environ = os.environ if environ is None else environ
    said, marker = environ.get(PLACE, "").strip().lower(), _marker(environ)
    if said not in ("", OWN, AWAY):
        raise ValueError("%s is %s (a computer you own) or %s (any other host), and it holds another word" % (PLACE, OWN, AWAY))
    if marker and said == OWN:
        raise ValueError("%s says %s, and %s says a rented host: a rented host is %s" % (PLACE, OWN, marker, AWAY))
    if said == AWAY or marker:
        return AWAY
    if said == OWN or (sys.platform if system is None else system) == "darwin":
        return OWN
    raise ValueError("this machine does not say where it is: %s is %s only on a computer that the app's owner owns, and %s "
                     "on any other, a cloud session and a rented server too; a test with made-up data sets %s in its own "
                     "setup, never for the whole machine" % (PLACE, OWN, AWAY, OWN))


def not_own(environ=None, system=None):
    """None on the owner's own machine; else the sentence that says why this is not one, or not known to be one."""
    environ = os.environ if environ is None else environ
    try:
        if here(environ, system) == OWN:
            return None
    except ValueError as unknown:
        return str(unknown)
    return "this is not a computer you own (%s)" % ("%s is set, as on a rented host" % _marker(environ) if _marker(environ)
                                                     else "%s says %s" % (PLACE, AWAY))
