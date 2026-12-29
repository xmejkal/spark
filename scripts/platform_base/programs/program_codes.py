"""The codes of a `ProgramList`, one field for each way it can refuse. An app that has its codes already hands its own, as a `ProgramCodes` of them, so its
words and fixes stay as they are; `CODES` is what the platform raises with when the app gives none."""
from collections import namedtuple

from platform_base.core.codes import Code

ProgramCodes = namedtuple("ProgramCodes", "file_refused list_broken entry_broken unknown contract_not_met off needs_loop missing too_old no_build "
                                          "install_failed pin_refused")

CODES = ProgramCodes(
    file_refused=Code("file_refused", "a file of the programs lists, or a download, cannot be read: the sentence names it",
                      "fix the file the sentence names, or its permissions, then run again"),
    list_broken=Code("program_list_broken", "a programs file is not JSON, or not in the shape of a programs list: fix it or delete it",
                     "fix the programs file the sentence names, or delete it"),
    entry_broken=Code("program_entry_broken", "a program's entry, in a programs file or given to be added, is not JSON or lacks what its kind needs",
                      "fix the entry as the sentence says, then run again"),
    unknown=Code("unknown_program", "no programs file names a program or a role of this name", "ask the list for the programs and roles by name"),
    contract_not_met=Code("contract_not_met", "the program does not say it meets the contract its role asks, so the step will not use it",
                          "pick a program for the role that meets its contract"),
    off=Code("program_off", "the program is turned off in a programs file", "turn the program on, or pick another for its role"),
    needs_loop=Code("needs_loop", "a program's needs go round in a loop", "remove one of the needs the sentence names from its entry"),
    missing=Code("program_missing", "a program the step needs is missing or cannot be used", "install the program as the sentence says, then run again"),
    too_old=Code("program_too_old", "the program is older than the oldest version the app runs",
                 "install a newer version as the sentence says, then run again"),
    no_build=Code("no_build_for_platform", "the program has no build for this machine", "install the program another way, or pick another for its role"),
    install_failed=Code("install_failed", "a program was not installed: no way here, a sudo line, a command that failed or a wrong checksum",
                        "install it by hand as the sentence says, then run again"),
    pin_refused=Code("pin_refused", "a pin names a version with no digits, or one older than the oldest the app runs, so nothing was written",
                     "pin a version with digits, no older than the one the sentence names"))
