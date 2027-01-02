"""Where a key lies on this computer: the safe place of its system (`key_place`). That is the macOS Keychain, the Windows Credential Manager, or a
file that the person alone can read, such as on a Raspberry Pi. No port: nobody picks it, the system does. Stdlib only, and it loads no server.
The Keychain part takes a runner, so that a test never touches the real Keychain. A token goes to `security` through the stdin of
`security -i`, never through argv, which `ps` shows.

    python3 -m platform_base.keys ITEM [--account NAME]     ask the person for a key and keep it (not on a Mac: there `security` asks)
"""

import argparse
import contextlib
import getpass
import os
import re
import signal
import subprocess
import sys
from ctypes import POINTER, Structure, byref, c_ubyte, c_uint32, c_void_p, c_wchar_p, cast, create_string_buffer, string_at
from pathlib import Path

from platform_base.core.app_home import data_home_of
from platform_base.core.part_name import write_file

#: The account of the item that holds a server's token, and the one that a key of the person has when nothing names another.
ACCOUNT, KEY_ACCOUNT = "bearer", "key"
#: The shortest token that counts: `secrets.token_urlsafe(32)` makes 43 characters, and nothing shorter is a token.
MIN_TOKEN_LENGTH = 32
TOKEN_SHAPE = re.compile(r"[A-Za-z0-9_-]+")
#: A name goes into a command line of `security -i`, so it holds no space, quote or newline.
NAME_SHAPE = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")


def is_token(text):
    """True for what `secrets.token_urlsafe` makes and is long enough to count; anything else is no token."""
    return bool(text) and len(text) >= MIN_TOKEN_LENGTH and TOKEN_SHAPE.fullmatch(text) is not None


def signal_group(pid, number):
    """Send `number` to the process group that `pid` leads. Windows has no such groups: there its own command ends the program and all that hangs on it, but not what a program started that has ended before."""
    if hasattr(os, "killpg"):
        os.killpg(pid, number)
    else:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], stdin=subprocess.DEVNULL, capture_output=True, check=False)


def end_group(child, seconds=5):
    """End `child`, which leads its own process group (`start_new_session`), and all that it started. A shell script that runs a program
    without `exec` (Homebrew's and Tailscale's own wrappers) leaves the program on when only the script is ended."""
    for number in (signal.SIGTERM, getattr(signal, "SIGKILL", signal.SIGTERM)):
        with contextlib.suppress(OSError):  # the group is empty already
            signal_group(child.pid, number)
        with contextlib.suppress(subprocess.TimeoutExpired):
            child.wait(seconds)


def run_command(arguments, text=None, timeout=30):
    """The default runner: (exit code, stdout) of one command, with `text` on its stdin. A missing program, or one that is not done in
    `timeout` seconds, is exit code 127; its whole process group is ended then, and on a stop of this process too."""
    try:
        child = subprocess.Popen(arguments, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                 start_new_session=True)
    except OSError:
        return 127, ""
    try:
        said = child.communicate(text, timeout=timeout)[0]
    except BaseException as cut:  # Ctrl-C or a stop does not reach the other group by itself
        end_group(child)
        for pipe in (child.stdin, child.stdout, child.stderr):
            pipe.close()
        if isinstance(cut, (OSError, subprocess.SubprocessError)):
            return 127, ""
        raise
    return child.returncode, said


def write_private(path, text):
    """`text` as the whole file `path`, readable by the person alone, and never inside a git work tree, where it could be committed.
    A write that fails halfway leaves the old file. A link at `path` is replaced, never written through."""
    path = Path(path).parent.resolve() / Path(path).name
    if any((parent / ".git").exists() for parent in path.parents):
        raise ValueError("%s is inside a git work tree: name a path outside it" % path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    write_file(path, text, private=True)


class KeychainToken:
    """Strategy: the token in the macOS Keychain, under the name `service`."""

    kind = "the macOS Keychain"

    def __init__(self, service, runner=run_command, account=ACCOUNT):
        self.service, self.runner, self.account = service, runner, account
        self.place = "%s (item %s, account %s)" % (self.kind, service, account)

    def _run(self, command):
        return self.runner(["security", "-i"], command + "\n")

    def read(self):
        code, said = self._run("find-generic-password -s %s -a %s -w" % (self.service, self.account))
        lines = [line.replace("security> ", "").strip() for line in said.splitlines()]
        found = next((line for line in reversed(lines) if line), "")
        return found if code == 0 and is_token(found) else None

    def write(self, token):
        self._run("add-generic-password -s %s -a %s -w %s -U" % (self.service, self.account, token))

    def delete(self):
        self._run("delete-generic-password -s %s -a %s" % (self.service, self.account))


class _Credential(Structure):
    """Value: Windows' own CREDENTIALW (wincred.h)."""

    _fields_ = [("Flags", c_uint32), ("Type", c_uint32), ("TargetName", c_wchar_p), ("Comment", c_wchar_p), ("LastWritten", c_uint32 * 2),
                ("CredentialBlobSize", c_uint32), ("CredentialBlob", POINTER(c_ubyte)), ("Persist", c_uint32), ("AttributeCount", c_uint32),
                ("Attributes", c_void_p), ("TargetAlias", c_wchar_p), ("UserName", c_wchar_p)]


class WindowsToken:
    """Strategy: the token in the Windows Credential Manager, where the person sees it under "Windows Credentials", generic. Windows encrypts it for
    this user. It is written as UTF-16, as `cmdkey` and the library `keyring` do."""

    kind = "the Windows Credential Manager"
    GENERIC, THIS_COMPUTER = 1, 2  # CRED_TYPE_GENERIC; CRED_PERSIST_LOCAL_MACHINE: it never goes to another computer of the person's work

    def __init__(self, service, account=ACCOUNT, fits=is_token):
        self.target, self.account, self.fits = "%s/%s" % (service, account), account, fits
        self.place = "%s (%s)" % (self.kind, self.target)

    @staticmethod
    def _windows(name, *kinds):
        """One function of Windows' library for this, with the types of its arguments."""
        from ctypes import WinDLL  # only Windows has it

        called = getattr(WinDLL("advapi32"), name)
        called.argtypes = kinds
        return called

    def read(self):
        held = POINTER(_Credential)()
        if not self._windows("CredReadW", c_wchar_p, c_uint32, c_uint32, c_void_p)(self.target, self.GENERIC, 0, byref(held)):
            return None
        try:
            found = string_at(held.contents.CredentialBlob, held.contents.CredentialBlobSize).decode("utf-16-le", "replace").strip()
        finally:
            self._windows("CredFree", c_void_p)(held)
        return found if self.fits(found) else None

    def write(self, token):
        held = token.encode("utf-16-le")
        blob = create_string_buffer(held, len(held))
        one = _Credential(Type=self.GENERIC, TargetName=self.target, UserName=self.account, Persist=self.THIS_COMPUTER,
                          CredentialBlobSize=len(held), CredentialBlob=cast(blob, POINTER(c_ubyte)))
        self._windows("CredWriteW", c_void_p, c_uint32)(byref(one), 0)  # as the Keychain: who reads it after this sees if nothing was kept

    def delete(self):
        self._windows("CredDeleteW", c_wchar_p, c_uint32, c_uint32)(self.target, self.GENERIC, 0)


class FileToken:
    """Strategy: the token in a file that the person alone can read, on a computer with no Keychain, such as a Raspberry Pi."""

    kind = "a private file"

    def __init__(self, path, fits=is_token):
        self.path, self.fits = Path(path), fits
        self.place = "the private file %s" % self.path

    def read(self):
        try:
            found = self.path.read_text(encoding="utf-8").strip()
        except (OSError, ValueError):
            return None
        return found if self.fits(found) else None

    def write(self, token):
        with contextlib.suppress(OSError, ValueError):  # as the Keychain: who reads it after this sees that nothing was kept
            write_private(self.path, token + "\n")

    def delete(self):
        with contextlib.suppress(FileNotFoundError):  # any other fault is said: a token that stays still opens the page
            self.path.unlink()


def this_system(system=None):
    """`system`, else the name of the one that runs this: `darwin`, `win32` or `linux`."""
    return system or sys.platform


def key_place(service, account=ACCOUNT, system=None, fits=is_token):
    """The safe place of this system for the secret `account` of the item `service`. The file is `<service>/<account>-token` in the data folder.
    `fits` says what counts as a secret: `bool` for one that another program made, such as a password; the Keychain here takes tokens only."""
    system = this_system(system)
    if system == "darwin":
        return KeychainToken(service, account=account)
    if system == "win32":
        return WindowsToken(service, account, fits)
    try:
        folder = data_home_of(service)
    except RuntimeError:  # a container whose user has no home: nothing can be kept, and the variable still serves
        folder = Path(os.devnull) / service
    return FileToken(folder / (account + "-token"), fits)


def kept_key(item, seconds=None):
    """The key that the person kept on this computer as `item`, whatever its letters and, on a Mac, whatever its account; or None.
    A Mac can ask the person first. `seconds` is how long this waits for them: name it where nobody may sit at the computer."""
    if this_system() == "darwin":
        return run_command(["security", "find-generic-password", "-s", item, "-w"], timeout=seconds)[1].strip() or None
    return key_place(item, KEY_ACCOUNT, fits=bool).read()


def how_to_keep(service, account, system=None):
    """The command with which the person keeps a key of their own there. It asks for the key, so no command line and no history holds it."""
    if this_system(system) == "darwin":
        return "security add-generic-password -s %s -a %s -w" % (service, account)
    python = '"%s"' % sys.executable if " " in sys.executable else sys.executable
    return "%s -m platform_base.keys %s --account %s" % (python, service, account)


def ask_and_keep(place, ask):
    """Ask the person for the key and keep it in `place`. Returns the exit code."""
    key = ask("The key (it stays hidden): ").strip()
    if not key or not place.fits(key):  # the last key stays: the app could not read this one
        print("nothing was kept: a key here is 32 or more characters of A-Z a-z 0-9 - _" if key else "nothing was kept", file=sys.stderr)
        return 1
    place.write(key)
    if place.read() != key:
        print("%s did not take the key" % place.place, file=sys.stderr)
        return 1
    print("It is kept in %s." % place.place)
    return 0


def main(argv=None, ask=getpass.getpass):
    """Ask the person, in their own terminal, for the key of one item. Returns the exit code."""
    wants = argparse.ArgumentParser(prog="python3 -m platform_base.keys", description="Ask you for a key and keep it in the safe place of this computer.")
    wants.add_argument("item", help="the item that the app names, such as my-app-anthropic")
    wants.add_argument("--account", default=KEY_ACCOUNT, help="the account that the app names (default: %(default)s)")
    wanted = wants.parse_args(argv)
    if not (NAME_SHAPE.fullmatch(wanted.item) and NAME_SHAPE.fullmatch(wanted.account)):
        wants.error("an item and an account are letters, digits, '-' and '_', and start with a letter")
    if this_system() == "darwin":
        wants.error("on a Mac its own program asks: %s" % how_to_keep(wanted.item, wanted.account))
    if not sys.stdin.isatty():
        wants.error("run it in your own terminal, not through an agent or a pipe, so that no transcript holds the key")
    return ask_and_keep(key_place(wanted.item, wanted.account, fits=bool if wanted.account == KEY_ACCOUNT else is_token), ask)


if __name__ == "__main__":
    sys.exit(main())
