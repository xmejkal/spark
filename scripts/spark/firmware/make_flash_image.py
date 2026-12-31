"""
flash-image as an Operation on the core (P1419, #2036): the flash image of MicroPython and the project's files, for a headless
simulation. `image_builder.make_image` builds it and `ImageFile` writes it; this answers with the image and what went into it.
It touches no board. `flash_image.py` is its CLI.
"""

from pathlib import Path

from platform_base.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, WRITES, Argument, Operation, resolves_inside
from platform_base.core.outcomes import COULD_NOT_RUN
from spark.bench.board_envelope import look_step
from spark.bench.image_evidence import evidence_for
from platform_base.core.result import Finding, NextStep, OperationResult
from spark.firmware import firmware_codes
from spark.firmware.image_builder import FILESYSTEM_OFFSET, ImageFile, make_image
from spark.firmware.scenario_run import image_in_sim
from spark.records import board_records
from spark.records import spark_store

# --- MVP ---
#: The fix of a refused image, the stderr line that a refusal keeps raw, a file's text line and the last line (the words of flash_image.py before it).
IMAGE_REFUSED_FIX = "fix what the sentence names, then make the image again"
REFUSED_LINE, FILE_LINE = "flash_image.py: %s", "  %-28s %6d bytes"
#: The page's words of a refusal, (sentence, fix) by code (P1854): no slash command, and no tool's name, because the sentence of the
#: chat says which tool is missing or turned off. A code with no row keeps the chat's words.
IMAGE_REFUSED_ON_PAGE = {
    firmware_codes.FILES_NOT_FOLDER: ("No firmware yet.", "In Claude Code, Claude writes the firmware for this board."),
    firmware_codes.TOOL_MISSING: ("A tool that makes the image is not ready on this computer.", "In Claude Code, Claude sets it up with you."),
}
#: Why the look follows an image made for a project (P1738): the free path's next step, since no simulation tested the image.
LOOK_AFTER_IMAGE_WHY = ("the image is made: plug the wired board into USB and look at it next. No simulation tested the image, so the look "
                        "checks firmware/ by compiling it, and the board restarts while it is read")
WROTE_LINE = "wrote %s: %d KB (MicroPython at %#x-%#x, filesystem at %#x, the \"vfs\" partition of its table)"

#: What --micropython says in --help.
MICROPYTHON_HELP = ("the interpreter .bin from micropython.org for the board's chip; omitted, the tools list's download for "
                    "the build the project's board names. It starts where that build's entry says (flash_offset, 0x1000 on "
                    "the original ESP32), else at 0x0. A board whose record names no build stops a given file too, since its "
                    "start is not known. look.py --no-simulation rebuilds the image with the build in the tools list, not "
                    "with this file, so to use your own build, name it there")
PROJECT_HELP = ("the project whose requirements.json names the board (default: the nearest folder up from here with "
                "boards/active.json or .spark/, else here); with no board, the tools list's firmware-image download")


def image_privacy_for(project):
    """The Privacy of a run on `project` (None: the project here): its paths masked, as the project's other Operations do."""
    return spark_store.privacy_for(board_records.project_here(project))


class MakeFlashImage(Operation):
    """
    Operation: the flash image of MicroPython and the files under `--files`, written to `--output`. Its data is `image` (the
    file written), `files` (each `path` and its `bytes`), `micropython_at` (where the interpreter starts and ends) and
    `filesystem_at`. A refusal is a could-not-run Finding with its code, and its sentence is on stderr, masked as the envelope is.
    """

    name = "flash-image"
    serves = ("story-flash-after-my-yes",)
    summary = "Make the flash image of MicroPython and the project's files. It touches no board."
    arguments = (Argument(("--micropython",), "micropython", Path, MICROPYTHON_HELP),
                 Argument(("--project",), "project", Path, PROJECT_HELP),
                 Argument(("--files",), "files", Path, "the directory whose files go into the image, as they are", required=True),
                 Argument(("--config",), "config", str, "JSON written as /config.json into the image"),
                 Argument(("-o", "--output"), "output", Path, "the image file to write. Its folder is made. It is written whole: a reader gets the old image or the new one.", required=True),
                 COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS, WRITES)
    data_keys = ("image", "files", "micropython_at", "filesystem_at")
    privacy_for = staticmethod(image_privacy_for)
    #: A frontend that serves one project writes the image only as a `sim/*.bin` of it, from files inside it (P1661): else an image
    #: could overwrite any file the server can write.
    inside_project = {"files": "**", "output": "sim/*.bin"}

    @classmethod
    def fills_in(cls, project):
        """The project, its `firmware/` folder as `files`, also when there is none (the run then says so in words a person can act on,
        P1854), and `output`: the image `scenario_run.image_in_sim` names (the one
        sim/wokwi.toml names, else the default name) when it is a `sim/*.bin` of the project. A firmware line that cannot be read gives no `output`: the call must say it, and the run refuses."""
        fills = super().fills_in(project)
        project = Path(project)
        fills["files"] = project / "firmware"
        try:
            output = image_in_sim(project / "sim")
        except (ValueError, OSError):  # FirmwareLineError is a ValueError
            return fills
        if resolves_inside(project, output, cls.inside_project["output"]):  # a line that names a place outside sim/*.bin is no fill: the call must say it
            fills["output"] = output
        return fills

    def run(self, *, outside, **given):
        root = board_records.project_here(given["project"])
        made, refusal = make_image(given["micropython"], root, given["files"], given["config"], outside.find_tool)
        if refusal:
            found = Finding.of(COULD_NOT_RUN, None, refusal.code, str(refusal), IMAGE_REFUSED_FIX)
            return OperationResult(None, [found._replace(on_page=IMAGE_REFUSED_ON_PAGE.get(refusal.code))], diagnostics=[REFUSED_LINE % refusal])
        interpreter, micropython, files, flash = made
        ImageFile.write(given["output"], flash)
        end = interpreter.offset + len(micropython)
        data = {"image": str(given["output"]), "files": [{"path": path, "bytes": len(content)} for path, content in files],
                "micropython_at": [interpreter.offset, end], "filesystem_at": FILESYSTEM_OFFSET}
        lines = [FILE_LINE % (path, len(content)) for path, content in files]
        lines.append(WROTE_LINE % (given["output"], len(flash) // 1024, interpreter.offset, end, FILESYSTEM_OFFSET))
        look = [NextStep(**look_step(root, None, evidence_for(root, True, False), LOOK_AFTER_IMAGE_WHY, needs_person=True))] if given["project"] else []
        return OperationResult(data, lines=lines, next=look)
# --- end MVP ---
