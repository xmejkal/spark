"""
The reasons a look or a deploy stops, or cannot check something, each a code with one sentence (P433, S2).

A leaf: it imports only `Code` from `platform_base.core.codes`, a leaf of the core (U1). `look.py --json` and `deploy.py --json` write a code in every `problems` and
`unchecked` item, so an agent decides on the code and never on the English sentence (no magic strings, P260). A raise
site names its code in `reason`, and `CODES` says in one sentence what each code means.

    the look's stops       a LookStopError's `reason`: the look could not go on
    the look's findings    a Stop's code, and the code of a warning or an unchecked item of a LookReport
    the gate's refusals    a GateClosedError's `reason`: the deploy gate stays shut
    the grant's refusals   a GrantRefusedError's `reason`, from its WHY_ word (board_grant.CODE_FOR_WHY)
    deploy's own           a DeployError's `reason`, and what deploy.py reports when the flash or the board's start fails;
                           INTERRUPTED is only a board log's reason (P1096)

The codes every Operation can write (`bad_argument`, `crash`) are the core's, in `platform_base.core.codes` (P442).
NO_SIM_TOML, FIRMWARE_LINE_BAD, NO_IMAGE, LOG_UNREADABLE and TOOL_MISSING are also firmware_codes', as equal literals in two
leaves (P684). Deploy reports a DeployError's reason with these words, and the bench raises TOOL_MISSING itself (P685).
READY_UNKNOWN is a Code with its fix (P1022), as the core's are (P853, P935). The other codes are plain words.
"""

from platform_base.core.codes import Code

# --- MVP ---
#: A LookStopError's reason: the look could not go on.
LIST_FAILED, LIST_TIMEOUT = "list_failed", "list_timeout"
NO_PORT, PORT_NOT_LISTED, TWO_BOARDS = "no_port", "port_not_listed", "two_boards"
#: Not a finding's code: the look's check record adds it beside `no_port` when the stop's fix says the board may be asleep (P1758).
ASLEEP = "asleep"
FLASHER_NOT_ESPTOOL, BOARD_NOT_READ, READ_TIMEOUT = "flasher_not_esptool", "board_not_read", "read_timeout"
NO_BOARD_NAMED, NO_BOARD_RECORD, TOOL_MISSING = "no_board_named", "no_board_record", "tool_missing"
#: A Stop's code: the look found something deploy.py will refuse.
CHIP_DIFFERS, FLASH_TOO_SMALL = "chip_differs", "flash_too_small"
#: The code of a warning, and of the unchecked items of a look.
FLASH_DIFFERS, FIELD_UNKNOWN = "flash_differs", "field_unknown"
LAST_DEPLOY_NOT_CHECKED = "last_deploy_not_checked"
#: Why a look gave no token (the `no_token_reason`), when the stop is already a problem of its own, the MAC was not read,
#: the evidence refuses the image (TOOL_MISSING when a tool its check needs is missing, P436), or the image file is gone
#: since the look (NO_IMAGE, P1111). The same codes are a gate's reason (EVIDENCE_REFUSES is also a DeployError's).
STOP_FOUND, NO_MAC = "stop_found", "no_mac"
#: A GateClosedError's reason: the deploy gate stays shut.
NO_TERMINAL, TOKEN_MISSING, TOKEN_STALE = "no_terminal", "token_missing", "token_stale"
ANSWERED_NO, GRANT_ENDED = "answered_no", "grant_ended"
#: The gate's and the grant's refusal of a relayed yes (P675): one rule, one code.
RELAYED_YES_REFUSED = "relayed_yes_refused"
#: A DeployError's reason: the image cannot go on the board, and what the agent does about it.
NO_SIM_TOML, FIRMWARE_LINE_BAD, NO_IMAGE = "no_sim_toml", "firmware_line_bad", "no_image"
LOG_UNREADABLE, CHIP_UNKNOWN = "log_unreadable", "chip_unknown"
EVIDENCE_REFUSES, IMAGE_CHANGED = "evidence_refuses", "image_changed"
#: P1638: the board on the port after the yes has another MAC than the look read.
BOARD_SWAPPED = "board_swapped"
#: P1723: the private copy of the image that esptool flashes cannot be made or given to the flasher.
IMAGE_COPY_FAILED = "image_copy_failed"
#: What deploy.py reports on its own: the flash and the board's start.
FLASH_FAILED = "flash_failed"
#: The board log's reason of a flash that a Ctrl-C ended (P1096). It reaches no envelope: the Ctrl-C goes on.
INTERRUPTED = "interrupted"
READY_NOT_SEEN = "ready_not_seen"
#: P1022: after a write that passed esptool's hash check, ready was not confirmed. Its fix is a template that only
#: board_envelope.ready_unknown_fix fills (never codes.fix_of): what spark knows, what it did not do and what to try, in
#: order. The hash claim holds because only flasher.EsptoolFlasher writes, and esptool compares the flash's MD5 after it.
#: `sleep` and `keeps_boot_entry` are each a whole sentence that ends with ". ", or "" (P1022 slice 3). `first_step` is step 1 (P1076).
READY_UNKNOWN = Code("ready_unknown", "the board could not be read after the flash, or the passed run's log names no files",
                     "What spark knows: the write passed esptool's hash check, so the image is on the flash. %(files)s. "
                     "%(console)s. %(facts)s. The firmware can be running or silent, and not answering. %(sleep)s"
                     "%(keeps_boot_entry)sWhat spark did not do: it did not flash again and did not erase again. What to try, "
                     "in order: 1. %(first_step)s 2. Press the board's %(reset)s once%(orientation)s. Then run live.py: it says whether the board "
                     "answers, and it needs a live grant. If it refuses, it prints the grant line to run in your own terminal. "
                     "3. Open the REPL line. If live.py and the REPL also do not reach the board, the firmware does not read its "
                     "console, for example because it sleeps for a long time at start. Then change the firmware: sleep in short "
                     "slices, and read the console. Do not deploy again to fix this.")
#: A variant of READY_UNKNOWN: the passed run's log names no files, so nothing on the board was read.
READY_UNKNOWN_NO_FILES = Code(READY_UNKNOWN, READY_UNKNOWN.meaning,
                              "The image is on the flash: spark did not flash again and did not erase again. Run the scenario "
                              "again, so that its log names the files. Only a deploy after that checks ready.")
#: A variant of READY_UNKNOWN (P1022 slice 3, the review of #1531): the firmware printed `ready`, then mpremote lost the
#: board, and no deepsleep call was found in firmware/ (D1). The firmware ran, so nothing here says it did not start, and
#: no BOOT entry is named. `sleep` is board_envelope.sleep_words' text, or "".
READY_UNKNOWN_LOST = Code(READY_UNKNOWN, READY_UNKNOWN.meaning,
                          "What spark knows: the write passed esptool's hash check, so the image is on the flash. The board's "
                          "files were read, and the firmware printed `ready`, then mpremote lost the board. %(facts)s. No "
                          "deepsleep call was found in firmware/, so it counts as unknown. %(sleep)sWhat spark did not do: it "
                          "did not flash again and did not erase again. What to try, in order: 1. Run look.py: it shows "
                          "whether the board is on USB again. 2. Run live.py: it says whether the board answers, and it needs "
                          "a live grant. If it refuses, it prints the grant line to run in your own terminal. 3. Open the "
                          "REPL line, and read what the firmware prints after `ready`: an error there means that it crashed. "
                          "If the firmware leaves USB on purpose in a way that spark does not read, this result is expected. "
                          "Do not deploy again for this.")
#: Why the board did not start after the write (P462): it still waits in download mode, or its port is gone.
DOWNLOAD_MODE_STAYED, PORT_GONE = "download_mode_stayed", "port_gone"
#: P1043: the cause of a deploy's verdict, which the board log's reason line holds (a ReadyResult's `code`) beside
#: DOWNLOAD_MODE_STAYED and PORT_GONE. None is a Finding of a deploy: the flow's deploy reader says them in its own words.
FILES_UNREAD, FIRMWARE_NOT_STARTED, NO_FILES_NAMED = "files_unread", "firmware_not_started", "no_files_named"
BOARD_LOST, FILES_DIFFER, FIRMWARE_ERROR, NO_READY_LINE = "board_lost", "files_differ", "firmware_error", "no_ready_line"
#: P1043: a board log in sim/runs/board/ misses its moment, image or verdict line, or cannot be decoded.
BOARD_LOG_UNREADABLE = "board_log_unreadable"
#: A stage needs a fact the record lacks (P464): the item of `missing_facts`, in the build's `kept` pin-map entry.
MISSING_FACT = "missing_fact"
#: Not in the look or deploy envelope: the reasons of grant.py's refusals (board_grant.CODE_FOR_WHY).
NOT_A_GRANT, BAD_MINUTES, BAD_SCOPE, SERIAL_NOT_MAC = "not_a_grant", "bad_minutes", "bad_scope", "serial_not_mac"
#: grant.py --check's refusals (P657), one code for each WHY_ word that had none.
NO_GRANT, GRANT_EXPIRED, GRANT_NO_ZONE = "no_grant", "grant_expired", "grant_no_zone"
#: grant.py --no-simulation's refusal while the store disallows direct flashing (P1029).
DIRECT_FLASHING_DISALLOWED = "direct_flashing_disallowed"
#: What reach.py and live.py answer (P657). The answer codes of live.py (board_live.RAN is no finding) are the codes of its findings.
NOT_REACHED, RESET_FAILED, NO_PROBE = "not_reached", "reset_failed", "no_probe"
RAISED, REFUSED_NO_GRANT, REFUSED_PIN, REFUSED_NO_PARSE = "raised", "refused_no_grant", "refused_pin", "refused_no_parse"
#: The board question (P865, P892): the board on USB is not the board kept for the project, spark's record of that board
#: cannot be read, or the deploy found no board kept for the project.
OTHER_BOARD, KNOWN_BOARD_UNREADABLE, NO_KNOWN_BOARD = "other_board", "known_board_unreadable", "no_known_board"
#: bench.py show (P919): spark cannot tell the board on USB by its USB serial, so its store records were not read.
CANNOT_TELL_BOARD = "cannot_tell_board"
#: A stop that is no look's: the store cannot be used, or the board record or its pin roles cannot.
STORE_PROBLEM, BOARD_RECORD_UNUSABLE = "store_problem", "board_record_unusable"

#: Each code and the one sentence that says what it means.
CODES = {
    LIST_FAILED: "mpremote could not list the boards on USB",
    LIST_TIMEOUT: "mpremote took too long to list the boards on USB",
    NO_PORT: "no board is on USB",
    ASLEEP: "the project's firmware calls deepsleep, so the board may be asleep",
    PORT_NOT_LISTED: "the port that --port names, or that spark found, is not in the list of boards on USB",
    TWO_BOARDS: "two or more boards are on USB and no --port says which",
    FLASHER_NOT_ESPTOOL: "the look reads a board with esptool only, and the project's flasher is another tool",
    BOARD_NOT_READ: "esptool could not read the board",
    READ_TIMEOUT: "esptool took too long to read the board",
    NO_BOARD_NAMED: "requirements.json names no board",
    NO_BOARD_RECORD: "the project has no board record for the board that requirements.json names",
    TOOL_MISSING: "a tool the step needs is missing or cannot be used",
    CHIP_DIFFERS: "the board's chip is not the chip of the project's board record",
    FLASH_TOO_SMALL: "the board's flash is smaller than the image",
    FLASH_DIFFERS: "the board's flash size is not the size the board record lists",
    FIELD_UNKNOWN: "the board or the record did not say a field, so the look could not compare it",
    LAST_DEPLOY_NOT_CHECKED: "spark's record of the board's last deploy could not be read",
    STOP_FOUND: "the look found a stop, so it gave no token",
    NO_MAC: "the board's MAC could not be read, so the look gave no token",
    NO_TERMINAL: "there is no terminal to ask the person's yes in",
    TOKEN_MISSING: "deploy.py got no token, so no look came before it",
    TOKEN_STALE: "the board or the image is not the one the token names",
    ANSWERED_NO: "the person answered no",
    GRANT_ENDED: "the deploy grant ended before the erase",
    RELAYED_YES_REFUSED: "a yes relayed by another program cannot open an erase or make a deploy grant",
    NO_SIM_TOML: "the project has no sim/wokwi.toml",
    FIRMWARE_LINE_BAD: "the firmware line of sim/wokwi.toml cannot be read, or names an image outside sim/",
    NO_IMAGE: "the image that sim/wokwi.toml names is not there yet",
    LOG_UNREADABLE: "a run log in sim/runs/ cannot be read",
    CHIP_UNKNOWN: "the chip of the project's board record cannot be read",
    EVIDENCE_REFUSES: "the evidence refuses the image: no passed run names it, or another check failed",
    IMAGE_CHANGED: "the image changed after the person's yes",
    BOARD_SWAPPED: "the board on the port after the person's yes has another MAC than the look read",
    IMAGE_COPY_FAILED: "spark could not write the private copy of the image that the flash takes, or give it to the flasher, so nothing was erased",
    FLASH_FAILED: "a flash command failed, so the board may be erased and not written",
    # the flash log's own sentence names the flash on purpose; flow_codes.CAUSE_WORDS say "during the deploy" (P1110)
    INTERRUPTED: "a Ctrl-C interrupted the flash, so the board may be erased and not written",
    READY_NOT_SEEN: "the board's files differ from the image, the firmware stopped with an error, or it printed no ready",
    READY_UNKNOWN: READY_UNKNOWN.meaning,
    DOWNLOAD_MODE_STAYED: "the board still waits in download mode after the flash, and the person's RESET press did not start it",
    PORT_GONE: "the board's port was not listed after the flash, or went and did not come back",
    FILES_UNREAD: "after the flash, mpremote could not read the board's files",
    FIRMWARE_NOT_STARTED: "after the flash, the board's files were read and mpremote could not start the firmware",
    NO_FILES_NAMED: "the passed run's log names no files, so spark had none to read back after the flash",
    BOARD_LOST: "the firmware printed ready, then mpremote lost the board, and firmware/ calls no deepsleep",
    FILES_DIFFER: "after the flash, the board's files are not the files of the image",
    FIRMWARE_ERROR: "after the flash, the firmware stopped with an error",
    NO_READY_LINE: "after the flash, the firmware printed no ready line in the wait",
    BOARD_LOG_UNREADABLE: "a board log in sim/runs/board/ misses its moment, image or verdict line, or cannot be decoded",
    MISSING_FACT: "a stage needs a fact the record lacks, so it stopped short of guessing it",
    NOT_A_GRANT: "the store's grant file for the board is not a grant for it",
    BAD_MINUTES: "--minutes is not a whole number from 1 to 1440",
    BAD_SCOPE: "--scope is not a scope a grant has, or --no-simulation came without --scope deploy",
    DIRECT_FLASHING_DISALLOWED: "the store disallows direct flashing, so no deploy grant answers a deploy with no simulation",
    SERIAL_NOT_MAC: "the board's USB serial is not its MAC",
    NO_GRANT: "the board has no live grant",
    GRANT_EXPIRED: "the board's live grant ended",
    GRANT_NO_ZONE: "the board's live grant holds a time with no zone, so it was not trusted",
    NOT_REACHED: "the board did not answer reach.py or live.py, after the cure when one ran",
    NO_PROBE: "reach.py --cure-first needs mpremote as a Python package, and it is not one here",
    RESET_FAILED: "live.py's code got into the board, but the reset after it failed, so the firmware may be stopped",
    RAISED: "the board ran live.py's code and the code raised",
    REFUSED_NO_GRANT: "live.py sent nothing to the board: there is no live grant for it now",
    REFUSED_PIN: "live.py sent nothing to the board: the code writes a number the board record names as a usb or flash pin",
    REFUSED_NO_PARSE: "live.py sent nothing to the board: Python cannot read the code",
    OTHER_BOARD: "the board on USB is not the board spark keeps for this project",
    KNOWN_BOARD_UNREADABLE: "spark's record of the board it keeps for this project cannot be read",
    NO_KNOWN_BOARD: "spark keeps no board for this project yet, so the script did not touch the board on USB",
    CANNOT_TELL_BOARD: "spark cannot tell the board on USB by its USB serial",
    STORE_PROBLEM: "spark's store cannot be read or written",
    BOARD_RECORD_UNUSABLE: "the project's board record, or its pin roles, cannot be used",
}
#: The codes whose sentence or fix holds a line a person pastes or a file they open, so Privacy leaves it, and each line
#: that holds it, as it is (P677): the line to run with no terminal, the grant line, the line that builds the image, and
#: the store record to repair (the last deploy's, and the kept board's, also the one another board replaces), and the rm
#: line that allows direct flashing again (P1029).
PASTED_CODES = frozenset((NO_TERMINAL, NO_GRANT, GRANT_EXPIRED, GRANT_NO_ZONE, REFUSED_NO_GRANT, NO_IMAGE, EVIDENCE_REFUSES,
                          LAST_DEPLOY_NOT_CHECKED, KNOWN_BOARD_UNREADABLE, OTHER_BOARD, DIRECT_FLASHING_DISALLOWED))
# --- end MVP ---
