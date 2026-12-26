"""P31: a flash image with MicroPython and the project's files, for the headless simulator."""

import hashlib
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from suite_runs import needs_littlefs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import flash_image  # noqa: E402

from spark.firmware import image_builder  # noqa: E402
from spark.records import tool_finder  # noqa: E402
from spark.records import store  # noqa: E402
from flat_message import NASTY, assert_flat  # noqa: E402
from micropython_fakes import MICROPYTHON_TABLE, fake_interpreter, table_bytes  # noqa: E402
from fakes import FakeToolFinder  # noqa: E402

#: MicroPython v1.29.0's own numbers for ESP32_GENERIC_S3, which the image has to match. Literals
#: from its source, never read back from `flash_image`: the test used the module's constants to
#: find the filesystem, so a wrong offset moved the module and the test together and nothing
#: noticed (P54). Each was read at the tag on 2026-10-01.
MICROPYTHON_FLASH_SIZE = 4 * 1024 * 1024   # ports/esp32/boards/sdkconfig.base: CONFIG_ESPTOOLPY_FLASHSIZE_4MB=y
MICROPYTHON_VFS_OFFSET = 0x200000          # ports/esp32/partitions-4MiBplus.csv: factory ends at 0x10000 + 0x1F0000; "The remaining flash is for the user filesystem(s)"
MICROPYTHON_LITTLEFS = dict(               # how MicroPython itself mounts that partition:
    block_size=4096,                       # ports/esp32/esp32_partition.c: NATIVE_BLOCK_SIZE_BYTES (4096)
    read_size=32, prog_size=32, lookahead_size=32,   # extmod/vfs_lfs.c: readsize/progsize/lookahead default 32
    cache_size=128, block_cycles=100)      # extmod/vfs_lfsx.c: MIN(block, 4 * MAX(read, prog)); block_cycles = 100
#: Where the original ESP32's interpreter starts (P335): micropython.org/download/ESP32_GENERIC/ says
#: "Then deploy the firmware to the board, starting at address 0x1000", read on 2026-10-26.
ESP32_INTERPRETER_OFFSET = 0x1000
#: P461: the partition table MicroPython finds its file system by. The format is ESP-IDF's, read at tag v5.5.2 (the
#: version string in the four v1.29.0 interpreters in the store; ports/esp32/README.md:55 of MicroPython recommends it) on 2026-10-31.
BOOTLOADER_TABLE_OFFSET = 0x8000           # components/partition_table/Kconfig.projbuild:153-155 PARTITION_TABLE_OFFSET, default 0x8000
TABLE_SIZE = 0xC00                         # components/partition_table/gen_esp32part.py:22 MAX_PARTITION_LENGTH; esp_flash_partitions.h:63
ENTRY_SIZE = 32                            # gen_esp32part.py:607 STRUCT_FORMAT b'<2sBBLL16sL' (2+1+1+4+4+16+4)
ENTRY_MAGIC = b"\xaa\x50"                  # gen_esp32part.py:424 MAGIC_BYTES; esp_flash_partitions.h:16 ESP_PARTITION_MAGIC 0x50AA, little endian
MD5_MAGIC = b"\xeb\xeb"                    # gen_esp32part.py:23 MD5_PARTITION_BEGIN (then 14 x 0xff, then the digest); esp_flash_partitions.h:17
DATA_TYPE = 0x01                           # gen_esp32part.py:38 DATA_TYPE; esp_partition.h:52 ESP_PARTITION_TYPE_DATA
FAT_SUBTYPE = 0x81                         # gen_esp32part.py:87 'fat'; esp_partition.h:112 ESP_PARTITION_SUBTYPE_DATA_FAT
VFS_LABEL = b"vfs"                         # MicroPython ports/esp32/modules/flashbdev.py:4 Partition.find(TYPE_DATA, label="vfs")
#: The first 128 bytes of the table in ESP32_GENERIC_S3-20260824-v1.29.0.bin (sha256 1dd9dcd27ba2d6a1cb7f7b49a063f46d3d807d68b0151161233920228285e300),
#: read from flash offset 0x8000 on 2026-10-31: nvs, phy_init, factory, then the MD5 entry. The other three v1.29.0 builds in the store hold the same bytes.
S3_TABLE = bytes.fromhex("aa50010200900000006000006e76730000000000000000000000000000000000aa50010100f00000001000007068795f696e6974000000000000000000000000aa5000000000010000001f00666163746f727900000000000000000000000000ebebffffffffffffffffffffffffffff8405a9bb5ce0b84c4f2ca5de9a76b050")
VFS_SIZE = 0x200000                        # the 2 MB spark's littlefs fills: 512 blocks of 4096
WRONG_BLOCK_COUNT = 3584                   # what MicroPython registers itself on a 16 MB flash: 14 MB / 4096 (main.c:255-275)


def world_with(find_tool):
    """The builder of a world whose tool finder is `find_tool` (a name -> Tool), for flash_image.main's `outside_builder`."""
    from platform_base.core.outside import build_outside_world
    return lambda project, effects, reporter, values=None: build_outside_world(effects, reporter, find_tool=find_tool)


def table_of(flash, offset=0):
    """The image's partition table, read apart from the module: (label, type, subtype, offset, size) of each entry,
    and the MD5 entry's digest and the bytes it covers."""
    table = flash[BOOTLOADER_TABLE_OFFSET:BOOTLOADER_TABLE_OFFSET + TABLE_SIZE]
    entries, covered = [], 0
    while table[covered:covered + 2] == ENTRY_MAGIC:
        kind, subtype, start, size, label, _flags = struct.unpack("<BBLL16sL", table[covered + 2:covered + ENTRY_SIZE])
        entries.append((label.rstrip(b"\x00").decode(), kind, subtype, start, size))
        covered += ENTRY_SIZE
    digest = table[covered + 16:covered + 32] if table[covered:covered + 2] == MD5_MAGIC else None
    return entries, digest, table[:covered], table[covered:]


def mounted(flash, blocks=None):
    """The image's filesystem, mounted the way MicroPython mounts it, where MicroPython looks: `blocks` blocks
    (default, the image's own "vfs" partition)."""
    from littlefs import LittleFS
    if blocks is None:
        blocks = dict((label, size) for label, _, _, _, size in table_of(flash)[0])["vfs"] // 4096
    fs = LittleFS(block_count=blocks, mount=False, **MICROPYTHON_LITTLEFS)
    fs.context.buffer = bytearray(flash[MICROPYTHON_VFS_OFFSET:MICROPYTHON_VFS_OFFSET + blocks * 4096].ljust(blocks * 4096, b"\xff"))
    fs.mount()
    return fs


class TheImageTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "fw" / "lib").mkdir(parents=True)
        (self.root / "fw" / "main.py").write_text("print('hi')\n")
        (self.root / "fw" / "lib" / "rtc.py").write_text("x = 1\n")
        (self.root / "micropython.bin").write_bytes(fake_interpreter())

    @needs_littlefs
    def test_the_interpreter_sits_at_zero_and_the_files_at_the_filesystem_offset(self):
        from littlefs import LittleFS
        files = image_builder.files_under(self.root / "fw")
        self.assertEqual([name for name, _ in files], ["/lib/rtc.py", "/main.py"])
        flash = image_builder.image((self.root / "micropython.bin").read_bytes(), files, {"T": 40})
        self.assertEqual(len(flash), MICROPYTHON_FLASH_SIZE)
        self.assertEqual(flash[:1], b"\xe9")
        # Mounted the way MicroPython mounts it, where MicroPython looks — not where the module says.
        fs = LittleFS(block_count=(MICROPYTHON_FLASH_SIZE - MICROPYTHON_VFS_OFFSET) // 4096,
                      mount=False, **MICROPYTHON_LITTLEFS)
        fs.context.buffer = bytearray(flash[MICROPYTHON_VFS_OFFSET:])
        fs.mount()
        with fs.open("/main.py", "rb") as handle:
            self.assertEqual(handle.read(), b"print('hi')\n")
        with fs.open("/lib/rtc.py", "rb") as handle:
            self.assertEqual(handle.read(), b"x = 1\n")
        with fs.open("/config.json", "rb") as handle:
            self.assertEqual(json.loads(handle.read()), {"T": 40})

    @needs_littlefs
    def test_the_original_esp32_s_interpreter_sits_at_0x1000_with_0xff_before_it(self):
        interpreter = fake_interpreter(offset=ESP32_INTERPRETER_OFFSET)
        flash = image_builder.image(interpreter, image_builder.files_under(self.root / "fw"), offset=ESP32_INTERPRETER_OFFSET)
        self.assertEqual(len(flash), MICROPYTHON_FLASH_SIZE)
        self.assertEqual(flash[:ESP32_INTERPRETER_OFFSET], b"\xff" * ESP32_INTERPRETER_OFFSET)
        self.assertEqual(flash[ESP32_INTERPRETER_OFFSET:BOOTLOADER_TABLE_OFFSET], interpreter[:BOOTLOADER_TABLE_OFFSET - ESP32_INTERPRETER_OFFSET])
        with mounted(flash).open("/main.py", "rb") as handle:
            self.assertEqual(handle.read(), b"print('hi')\n")

    @needs_littlefs
    def test_an_interpreter_that_ends_where_the_filesystem_starts_fits_and_one_byte_more_is_refused(self):
        size = MICROPYTHON_VFS_OFFSET - ESP32_INTERPRETER_OFFSET
        fits = fake_interpreter(size=size, offset=ESP32_INTERPRETER_OFFSET)
        self.assertEqual(len(image_builder.image(fits, [], offset=ESP32_INTERPRETER_OFFSET)), MICROPYTHON_FLASH_SIZE)
        with self.assertRaises(ValueError) as refused:
            image_builder.image(fake_interpreter(size=size + 1, offset=ESP32_INTERPRETER_OFFSET), [], offset=ESP32_INTERPRETER_OFFSET)
        self.assertIn("MicroPython at 0x1000 is %d bytes and would pass 0x200000" % (size + 1), str(refused.exception))

    @needs_littlefs
    def test_the_chosen_interpreter_builds_its_image_at_its_offset(self):
        (self.root / "micropython.bin").write_bytes(fake_interpreter(offset=ESP32_INTERPRETER_OFFSET))
        chosen = image_builder.Interpreter(self.root / "micropython.bin", ESP32_INTERPRETER_OFFSET)
        flash = chosen.image(image_builder.files_under(self.root / "fw"), {"T": 40})
        self.assertEqual(flash[ESP32_INTERPRETER_OFFSET:ESP32_INTERPRETER_OFFSET + 1], b"\xe9")
        with mounted(flash).open("/config.json", "rb") as handle:
            self.assertEqual(json.loads(handle.read()), {"T": 40})

    def test_an_interpreter_too_large_for_its_slot_is_refused(self):
        with self.assertRaises(ValueError) as refused:
            image_builder.image(b"\x00" * (MICROPYTHON_VFS_OFFSET + 1), [])
        self.assertEqual(refused.exception.code, "interpreter_unusable")

    @needs_littlefs
    def test_the_command_writes_the_image_and_names_what_went_in(self):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = flash_image.main(["--micropython", str(self.root / "micropython.bin"), "--files", str(self.root / "fw"),
                                     "-o", str(self.root / "flash.bin")])
        self.assertEqual(code, 0, out.getvalue())
        self.assertEqual((self.root / "flash.bin").stat().st_size, MICROPYTHON_FLASH_SIZE)
        self.assertIn("/main.py", out.getvalue())

    @needs_littlefs
    def test_the_command_makes_the_output_s_folder(self):
        # P1001: a board with no Wokwi part gets no sim/ from the build, and the image goes to sim/flash-with-firmware.bin
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            code = flash_image.main(["--micropython", str(self.root / "micropython.bin"), "--files", str(self.root / "fw"),
                                     "-o", str(self.root / "sim" / "flash-with-firmware.bin")])
        self.assertEqual(code, 0)
        self.assertTrue((self.root / "sim" / "flash-with-firmware.bin").is_file())

    @needs_littlefs
    def test_a_missing_interpreter_is_could_not_run_with_where_to_get_one(self):
        import contextlib
        import io
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = flash_image.main(["--micropython", str(self.root / "nope.bin"), "--files", str(self.root / "fw"), "-o", str(self.root / "f.bin")])
        self.assertEqual(code, 2)
        self.assertIn("micropython.org", err.getvalue())


class TheBannerTest(unittest.TestCase):
    """P779: the banner is MicroPython's own words in the interpreter's part of the image, the part before the `;`."""

    BANNER = b"MicroPython v1.0.0-test on 2026-01-01"

    def test_the_banner_ends_at_the_nul_and_the_machine_string_after_it_is_not_taken(self):
        data = b"\xe9head\x00" + self.BANNER + b"\x00; a machine with a chip\x00tail"
        self.assertEqual(image_builder.banner_in(data), "MicroPython v1.0.0-test on 2026-01-01")

    def test_a_build_before_v1_19_that_prints_banner_and_board_in_one_string_gives_the_part_before_the_semicolon(self):
        # shared/runtime/pyexec.c before v1.19: the banner and "; " MICROPY_HW_BOARD_NAME are one C string
        data = b"\x00MicroPython v1.18 on 2022-01-17; ESP32 module with ESP32\x00"
        self.assertEqual(image_builder.banner_in(data), "MicroPython v1.18 on 2022-01-17")

    def test_a_banner_of_more_than_80_characters_after_the_v_is_cut_there(self):
        self.assertEqual(image_builder.banner_in(b"MicroPython v" + b"1" * 100 + b"\x00"), "MicroPython v" + "1" * 80)

    def test_bytes_with_no_banner_give_none(self):
        self.assertIsNone(image_builder.banner_in(fake_interpreter()))
        self.assertIsNone(image_builder.banner_in(b"MicroPythonv1.0.0 MicroPython 1.0.0\x00"))

    def test_of_two_banners_in_the_interpreter_the_first_wins(self):
        data = b"\x00" + self.BANNER + b"\x00" * 64 + b"MicroPython v9.9.9 on 2030-01-01\x00"
        self.assertEqual(image_builder.banner_in(data), "MicroPython v1.0.0-test on 2026-01-01")

    def test_a_banner_only_in_the_files_is_none(self):
        data = bytearray(b"\xff" * (MICROPYTHON_VFS_OFFSET + 0x1000))
        data[MICROPYTHON_VFS_OFFSET + 0x10:MICROPYTHON_VFS_OFFSET + 0x10 + len(self.BANNER)] = self.BANNER
        self.assertIsNone(image_builder.banner_in(bytes(data)))

    def test_a_banner_in_the_interpreter_and_another_in_the_files_is_the_interpreter_s(self):
        data = bytearray(b"\xff" * (MICROPYTHON_VFS_OFFSET + 0x1000))
        data[0x100:0x100 + len(self.BANNER)] = self.BANNER
        files = b"MicroPython v1.18 (string constants)."  # the t-display walk's image held such a user string in its littlefs
        data[MICROPYTHON_VFS_OFFSET + 0x10:MICROPYTHON_VFS_OFFSET + 0x10 + len(files)] = files
        self.assertEqual(image_builder.banner_in(bytes(data)), "MicroPython v1.0.0-test on 2026-01-01")


class TheImageHoldsAVfsPartitionTest(unittest.TestCase):
    """P461: the table in the image names the 2 MB file system spark wrote, so MicroPython does not register its own."""

    def setUp(self):
        self.files = [("/main.py", b"print('hi')\n")]

    def image_of(self, interpreter=None, offset=0):
        return image_builder.image(interpreter or fake_interpreter(offset=offset), self.files, offset=offset)

    def test_the_table_holds_the_vfs_the_littlefs_fills_and_the_entries_it_had(self):
        entries, _, _, _ = table_of(self.image_of())
        self.assertEqual(entries, [("nvs", 1, 2, 0x9000, 0x6000), ("phy_init", 1, 1, 0xf000, 0x1000),
                                   ("factory", 0, 0, 0x10000, 0x1f0000), ("vfs", DATA_TYPE, FAT_SUBTYPE, MICROPYTHON_VFS_OFFSET, VFS_SIZE)])

    def test_an_md5_entry_covers_every_entry_before_it_and_0xff_fills_the_rest(self):
        entries, digest, covered, rest = table_of(self.image_of())
        self.assertEqual(len(covered), len(entries) * ENTRY_SIZE)
        self.assertEqual(digest, hashlib.md5(covered).digest())
        self.assertEqual(rest[:16], MD5_MAGIC + b"\xff" * 14)
        self.assertEqual(rest[32:], b"\xff" * (TABLE_SIZE - len(covered) - 32))

    def test_the_table_is_found_at_0x8000_of_the_flash_and_every_byte_around_it_stays(self):
        for offset in (0, ESP32_INTERPRETER_OFFSET):
            with self.subTest(offset=offset):
                interpreter = fake_interpreter(head=b"\xe9ESP", offset=offset)
                flash = self.image_of(interpreter, offset=offset)
                self.assertEqual(table_of(flash)[0][-1], ("vfs", DATA_TYPE, FAT_SUBTYPE, MICROPYTHON_VFS_OFFSET, VFS_SIZE))
                start = BOOTLOADER_TABLE_OFFSET - offset
                self.assertEqual(flash[offset:BOOTLOADER_TABLE_OFFSET], interpreter[:start])
                self.assertEqual(flash[BOOTLOADER_TABLE_OFFSET + TABLE_SIZE:offset + len(interpreter)], interpreter[start + TABLE_SIZE:])

    def test_the_real_table_of_the_s3_interpreter_is_parsed_and_its_entries_stay_byte_for_byte(self):
        interpreter = fake_interpreter(table=S3_TABLE)
        self.assertEqual(image_builder.PartitionTable.read(interpreter, 0).entries,
                         (("nvs", 1, 2, 0x9000, 0x6000, 0), ("phy_init", 1, 1, 0xf000, 0x1000, 0), ("factory", 0, 0, 0x10000, 0x1f0000, 0)))
        flash = self.image_of(interpreter)
        self.assertEqual(flash[BOOTLOADER_TABLE_OFFSET:BOOTLOADER_TABLE_OFFSET + 3 * ENTRY_SIZE], S3_TABLE[:3 * ENTRY_SIZE])

    @needs_littlefs
    def test_the_littlefs_mounts_with_the_block_count_the_vfs_partition_gives(self):
        flash = self.image_of()
        self.assertEqual(VFS_SIZE // 4096, 512)
        with mounted(flash).open("/main.py", "rb") as handle:  # 512 blocks, read from the image's own table
            self.assertEqual(handle.read(), b"print('hi')\n")

    @needs_littlefs
    def test_the_same_bytes_refuse_to_mount_with_the_blocks_of_a_16_mb_flash(self):
        from littlefs.errors import LittleFSError
        with self.assertRaises(LittleFSError):
            mounted(self.image_of(), blocks=WRONG_BLOCK_COUNT)

    def test_a_table_with_no_md5_entry_is_read_and_gets_one(self):
        bare = fake_interpreter(table=table_bytes(md5=False))
        entries, digest, covered, _ = table_of(self.image_of(bare))
        self.assertEqual((len(entries), digest), (4, hashlib.md5(covered).digest()))

    def test_the_vfs_already_in_the_table_is_kept_once(self):
        vfs = ("vfs", DATA_TYPE, FAT_SUBTYPE, MICROPYTHON_VFS_OFFSET, VFS_SIZE)
        kept = fake_interpreter(table=table_bytes(MICROPYTHON_TABLE + (vfs,)))
        self.assertEqual(table_of(self.image_of(kept))[0], table_of(self.image_of())[0])

    def refused(self, interpreter, offset=0):
        with self.assertRaises(ValueError) as said:
            image_builder.image(interpreter, self.files, offset=offset)
        self.assertEqual(said.exception.code, "interpreter_unusable")  # P684: each of the table's refusals
        return str(said.exception)

    def test_an_offset_past_the_table_is_refused_where_a_negative_slice_would_give_wrong_bytes(self):
        for offset in (BOOTLOADER_TABLE_OFFSET + 1, 0x10000):  # a build of 0x20000 bytes: its last 0xC00 are a full, wrong table
            with self.subTest(offset=offset):
                self.assertIn("starts past the partition table", self.refused(fake_interpreter(size=0x20000), offset=offset))

    def test_an_interpreter_too_short_to_hold_the_table_is_refused_with_the_boundary_exact(self):
        size = BOOTLOADER_TABLE_OFFSET + TABLE_SIZE
        self.assertIn("partition table", self.refused(fake_interpreter(size=size - 1)))
        self.assertEqual(table_of(self.image_of(fake_interpreter(size=size)))[0][-1][0], "vfs")

    def test_no_table_magic_is_refused(self):
        self.assertIn("no partition table", self.refused(fake_interpreter(table=b"\xff" * TABLE_SIZE)))

    def test_a_broken_md5_is_refused(self):
        table = bytearray(table_bytes())
        table[3 * ENTRY_SIZE + 16] ^= 0x01
        self.assertIn("MD5", self.refused(fake_interpreter(table=bytes(table))))

    def test_a_partition_that_ends_past_where_the_filesystem_starts_is_refused_and_one_that_ends_there_is_not(self):
        past = MICROPYTHON_TABLE[:2] + (("factory", 0, 0, 0x10000, 0x1f0001),)
        self.assertIn("0x200000", self.refused(fake_interpreter(table=table_bytes(past))))
        self.assertEqual(table_of(self.image_of())[0][2], ("factory", 0, 0, 0x10000, 0x1f0000))  # ends at exactly 0x200000

    def test_an_ffat_inside_the_old_area_is_refused_for_being_an_ffat(self):
        ffat = ("ffat", DATA_TYPE, FAT_SUBTYPE, 0x1f0000, 0x1000)  # ends before 0x200000, so only its label is wrong
        self.assertIn('"ffat" entry', self.refused(fake_interpreter(table=table_bytes(MICROPYTHON_TABLE + (ffat,)))))

    def test_a_label_that_is_not_text_is_refused_with_what_to_do(self):
        table = bytearray(table_bytes(md5=False))  # no MD5 entry, so only the label can refuse it
        table[2 * ENTRY_SIZE + 12] = 0xff  # the first byte of the factory's label (entry offset 12)
        self.assertIn("is not text", self.refused(fake_interpreter(table=bytes(table))))

    def test_a_table_with_no_room_for_the_end_slot_is_refused_and_one_with_room_is_not(self):
        def table_of_(count):  # the table holds `count` entries before the vfs, all data partitions below 0x200000
            return table_bytes(tuple(("p%d" % index, DATA_TYPE, 2, 0x10000 + index * 0x1000, 0x1000) for index in range(count)))
        # 0xC00 / 32 = 96 slots: n entries and the MD5 entry fill n + 1, and ESP-IDF refuses 96 (gen_esp32part.py:412)
        self.assertEqual(len(table_of(self.image_of(fake_interpreter(table=table_of_(93))))[0]), 94)
        self.assertIn("room", self.refused(fake_interpreter(table=table_of_(94))))

    def test_a_different_vfs_is_refused(self):
        for other in (("vfs", DATA_TYPE, FAT_SUBTYPE, 0x300000, 0x100000), ("vfs", DATA_TYPE, FAT_SUBTYPE, MICROPYTHON_VFS_OFFSET, 0x100000),
                      ("vfs", DATA_TYPE, 0x82, MICROPYTHON_VFS_OFFSET, VFS_SIZE)):
            with self.subTest(other=other):
                self.assertIn(other[0], self.refused(fake_interpreter(table=table_bytes(MICROPYTHON_TABLE + (other,)))))

    def test_an_interpreter_too_large_is_refused_by_the_size_check_before_its_table_is_read(self):
        self.assertIn("would pass 0x200000", self.refused(b"\x00" * (MICROPYTHON_VFS_OFFSET + 1)))


class ANewlineInAValueGivesOneLineTest(unittest.TestCase):
    def test_a_newline_in_the_project_path_gives_one_line_in_a_requirements_file_that_cannot_be_read(self):
        project = Path(tempfile.mkdtemp()) / NASTY
        project.mkdir()
        (project / "requirements.json").write_text("{not json")
        with self.assertRaises(image_builder.tool_finder.ToolError) as caught:
            tool_finder.board_build(project)
        assert_flat(self, caught.exception)


class TheImageSentencesOnOneLineTest(unittest.TestCase):
    """P1320: a partition label reaches the look through `cannot_check`, which keeps line breaks, so it is flat at its source."""

    def test_a_partition_label_with_a_line_break_is_one_line_through_cannot_check(self):
        from spark.bench import image_evidence
        past = MICROPYTHON_TABLE[:2] + (("x\nfix: rm", 0, 0, 0x10000, 0x1f0001),)
        with self.assertRaises(image_builder.InterpreterError) as caught:
            image_builder.PartitionTable.read(fake_interpreter(table=table_bytes(past)), 0).with_filesystem()
        self.assertIsInstance(caught.exception, ValueError)
        self.assertIn('the partition "x?fix: rm" ends at 0x200001, past 0x200000', str(caught.exception))
        said = str(image_evidence.cannot_check("flash.bin", caught.exception))
        self.assertNotIn("\nfix:", said)
        self.assertIn("x?fix: rm", said)

    def test_an_interpreter_path_and_a_folder_with_a_line_break_are_one_line(self):
        folder = Path(tempfile.mkdtemp())
        finder = FakeToolFinder({"littlefs": image_builder.tool_finder.Tool("littlefs", "littlefs", {}, [])})
        _, refused = image_builder.make_image(folder / "x\nfix: rm -rf ~.bin", folder, folder, find_tool=finder.find)
        self.assertEqual((refused.code, "\nfix:" in refused), ("no_interpreter", False), refused)
        self.assertIn("x?fix: rm -rf ~.bin", refused)
        (folder / "mp.bin").write_bytes(b"\x00")
        _, refused = image_builder.make_image(folder / "mp.bin", folder, folder / "x\nfix: rm -rf ~", find_tool=finder.find)
        self.assertEqual((refused.code, "\nfix:" in refused), ("files_not_folder", False), refused)


class TheInterpreterComesFromTheToolsListTest(unittest.TestCase):
    """P82: littlefs and the MicroPython build are tools on the list, not a traceback and a path to type."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "fw").mkdir()
        (self.root / "fw" / "main.py").write_text("print('hi')\n")
        (self.root / "micropython.bin").write_bytes(fake_interpreter())

    def run_main(self, argv, failing, answers=None):
        """(exit code, stderr) of flash_image.main over the files, with the tool `failing` not installed and `answers` (a
        name -> Tool) found; every other tool is the real finder's."""
        import contextlib
        import io
        from spark.records import tool_finder
        sentences = {"littlefs": "littlefs (littlefs-python) is not installed — install: python3 -m pip install --user littlefs-python",
                     "firmware-image": "firmware-image (micropython-esp32s3) is not installed — install: /spark:setup add micropython-esp32s3"}
        missing = {failing: tool_finder.ToolError(sentences[failing], code="tool_missing")} if failing else {}
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = flash_image.main(argv + ["--files", str(self.root / "fw"), "-o", str(self.root / "out.bin")],
                                    world_with(FakeToolFinder({**(answers or {}), **missing}, fall_back=tool_finder.find).find))
        return code, err.getvalue()

    def test_without_micropython_the_list_s_download_is_used(self):
        from spark.records import tool_finder
        finder = FakeToolFinder({"firmware-image": tool_finder.Tool("micropython-esp32s3", "firmware-image", {}, ["/downloads/mp.bin"])})
        self.assertEqual(image_builder.interpreter_for(None, find_tool=finder.find), (Path("/downloads/mp.bin"), 0))
        self.assertEqual(finder.asked[0][0], "firmware-image")

    def project_on(self, board):
        project = Path(tempfile.mkdtemp())
        (project / "requirements.json").write_text(json.dumps({"board": board}))
        return project

    def two_builds(self):
        """A tools list with the S3 and the XIAO C6 builds, each naming the build it holds (P229, D41)."""
        return {"tools": {"micropython-esp32s3": {"micropython_port": "ESP32_GENERIC_S3", "meets": ["micropython-esp32-bin"]},
                          "micropython-xiao-esp32c6": {"micropython_port": "SEEED_XIAO_ESP32C6", "meets": ["micropython-esp32-bin"]}},
                "roles": {"firmware-image": "micropython-esp32s3"}, "contracts": {}}

    def test_the_build_comes_from_the_project_s_board(self):
        from spark.records import tool_finder
        finder = FakeToolFinder({"micropython-xiao-esp32c6": tool_finder.Tool("micropython-xiao-esp32c6", None, {}, ["/downloads/c6.bin"])})
        with mock.patch.object(tool_finder, "merged", return_value=self.two_builds()):
            self.assertEqual(image_builder.interpreter_for(None, self.project_on("xiao-esp32-c6"), finder.find), (Path("/downloads/c6.bin"), 0))
        self.assertEqual(finder.asked[0][0], "micropython-xiao-esp32c6")

    def test_a_board_whose_build_no_tool_holds_is_refused_by_name(self):
        from spark.records import tool_finder
        lists = self.two_builds()
        del lists["tools"]["micropython-xiao-esp32c6"]
        with mock.patch.object(tool_finder, "merged",
                               return_value=lists), self.assertRaises(tool_finder.ToolError) as said:
            image_builder.interpreter_for(None, self.project_on("xiao-esp32-c6"))
        self.assertIn("SEEED_XIAO_ESP32C6", str(said.exception))

    def test_that_refusal_names_the_tools_entry_to_write_with_the_two_fields_that_tie_it_to_the_build(self):
        # P463: the person can name their own build; no entry holds this one yet, so the entry needs the build and the contract
        from spark.records import tool_finder
        project = self.project_on("firebeetle2-esp32s3")
        (project / ".spark").mkdir()
        (project / ".spark" / "tools.json").write_text(json.dumps({"micropython-esp32s3": {"micropython_port": "ELSEWHERE"}}))
        with self.assertRaises(tool_finder.ToolError) as said:
            image_builder.interpreter_for(None, project)
        entry = {"kind": "download", "file": "<file>", "url": "<url>", "sha256": "<sha256>",
                 "micropython_port": "ESP32_GENERIC_S3", "meets": ["micropython-esp32-bin"]}
        tools_py = ROOT / "scripts" / "tools.py"
        self.assertIn("name it in this project's tools list: %s, then %s, then build the image again" % (
            store.format_rerun_line(tools_py, ["--project", project.resolve(), "--new", "<name>=" + json.dumps(entry)]),
            store.format_rerun_line(tools_py, ["--project", project.resolve(), "--install", "<name>"])), str(said.exception))

    def test_the_hint_names_the_entry_that_holds_the_build_and_leaves_its_fields_to_the_merge(self):
        hint = image_builder.own_build_hint_for("/my project", "SEEED_XIAO_ESP32C6", "micropython-xiao-esp32c6")
        entry = {"kind": "download", "file": "<file>", "url": "<url>", "sha256": "<sha256>"}
        self.assertIn(store.format_rerun_line(ROOT / "scripts" / "tools.py", ["--project", "/my project", "--new",
                                              "micropython-xiao-esp32c6=" + json.dumps(entry)]), hint)
        self.assertNotIn("micropython_port", hint)
        self.assertTrue(hint.endswith(", then build the image again"), hint)  # P1293: the build line stands once, in the sentence's own line
        self.assertNotIn("flash_image.py", hint)

    def test_a_project_with_no_build_gets_no_hint(self):
        self.assertEqual(image_builder.own_build_hint_for("/p", None, None), "")

    def test_a_named_board_with_no_build_in_its_record_is_refused_not_given_the_default(self):
        from spark.records import tool_finder
        with mock.patch.object(tool_finder, "merged",
                               return_value=self.two_builds()), self.assertRaises(tool_finder.ToolError) as said:
            image_builder.interpreter_for(None, self.project_on("no-such-board"))
        self.assertIn("no-such-board", str(said.exception))

    def test_the_build_is_chosen_from_the_project_s_lists_and_asked_of_the_finder_given(self):
        from spark.records import tool_finder
        project = self.project_on("xiao-esp32-c6")
        finder = FakeToolFinder({"micropython-xiao-esp32c6": tool_finder.Tool("micropython-xiao-esp32c6", None, {}, ["/downloads/c6.bin"])})
        with mock.patch.object(tool_finder, "merged", return_value=self.two_builds()) as lists:
            image_builder.interpreter_for(None, project, finder.find)
        self.assertEqual(finder.asked, [("micropython-xiao-esp32c6", None)])  # the finder given is the project's own
        self.assertEqual(lists.call_args, mock.call(project))

    def test_an_entry_that_does_not_meet_the_contract_is_not_the_build(self):
        from spark.records import tool_finder
        lists = self.two_builds()
        lists["tools"] = {"a-stray": {"micropython_port": "SEEED_XIAO_ESP32C6"}, **lists["tools"]}
        finder = FakeToolFinder({"micropython-xiao-esp32c6": tool_finder.Tool("micropython-xiao-esp32c6", None, {}, ["/downloads/c6.bin"])})
        with mock.patch.object(tool_finder, "merged", return_value=lists):
            image_builder.interpreter_for(None, self.project_on("xiao-esp32-c6"), finder.find)
        self.assertEqual(finder.asked[0][0], "micropython-xiao-esp32c6")

    def test_a_broken_requirements_file_is_refused_not_given_the_default(self):
        from spark.records import tool_finder
        project = Path(tempfile.mkdtemp())
        (project / "requirements.json").write_text("{not json")
        with self.assertRaises(tool_finder.ToolError) as said:
            image_builder.interpreter_for(None, project)
        self.assertIn("requirements.json", str(said.exception))

    def image_from_main(self, project, argv, cwd=None):
        import contextlib
        import io
        import os
        from spark.records import tool_finder
        c6, s3 = self.root / "c6.bin", self.root / "s3.bin"
        c6.write_bytes(fake_interpreter(head=b"\xe9C6"))
        s3.write_bytes(fake_interpreter(head=b"\xe9S3"))
        builds = {"micropython-xiao-esp32c6": c6, "firmware-image": s3, "micropython-esp32s3": s3}
        find_tool = FakeToolFinder({name: tool_finder.Tool(name, None, {}, [str(build)]) for name, build in builds.items()},
                                   fall_back=tool_finder.find).find
        here = os.getcwd()
        try:
            os.chdir(cwd or here)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = flash_image.main(argv + ["--files", str(self.root / "fw"), "-o", str(self.root / "out.bin")], world_with(find_tool))
        finally:
            os.chdir(here)
        return code, (self.root / "out.bin").read_bytes()[:3]

    @needs_littlefs
    def test_the_command_takes_the_build_of_the_project_it_is_given(self):
        project = self.project_on("xiao-esp32-c6")
        self.assertEqual(self.image_from_main(project, ["--project", str(project)]), (0, b"\xe9C6"))

    @needs_littlefs
    def test_the_command_finds_its_project_from_a_folder_inside_it(self):
        project = self.project_on("xiao-esp32-c6")
        (project / "boards").mkdir()
        (project / "boards" / "active.json").write_text(json.dumps({"board": "xiao-esp32-c6"}))
        (project / "firmware").mkdir()
        self.assertEqual(self.image_from_main(project, [], cwd=project / "firmware"), (0, b"\xe9C6"))

    def test_a_project_with_no_board_uses_the_firmware_image_role(self):
        from spark.records import tool_finder
        finder = FakeToolFinder({"firmware-image": tool_finder.Tool("micropython-esp32s3", "firmware-image", {}, ["/downloads/mp.bin"])})
        self.assertEqual(image_builder.interpreter_for(None, Path(tempfile.mkdtemp()), finder.find), (Path("/downloads/mp.bin"), 0))
        self.assertEqual(finder.asked[0][0], "firmware-image")

    def with_the_esp32(self):
        """The two builds and the original ESP32's, whose entry says where its interpreter starts (P335)."""
        lists = self.two_builds()
        lists["tools"]["micropython-esp32"] = {"micropython_port": "ESP32_GENERIC", "meets": ["micropython-esp32-bin"],
                                               "kind": "download", "flash_offset": "0x1000"}
        return lists

    def chosen_for(self, build, given=None, find=None):
        from spark.records import tool_finder
        found = tool_finder.Tool("micropython-esp32", None, {}, ["/downloads/esp32.bin"])
        with mock.patch.object(tool_finder, "board_build", return_value=build), \
                mock.patch.object(tool_finder, "merged", return_value=self.with_the_esp32()):
            return image_builder.interpreter_for(given, Path(tempfile.mkdtemp()), find or (lambda name: found))

    def test_an_esp32_board_s_build_starts_at_its_entry_s_offset(self):
        self.assertEqual(self.chosen_for("ESP32_GENERIC"), (Path("/downloads/esp32.bin"), ESP32_INTERPRETER_OFFSET))

    def test_an_s3_board_s_build_starts_at_0(self):
        self.assertEqual(self.chosen_for("ESP32_GENERIC_S3").offset, 0)

    def test_a_given_file_keeps_the_board_s_offset_while_its_download_is_not_in_the_store(self):
        from spark.records import tool_finder

        def not_installed(name, *rest):
            raise tool_finder.ToolError("%s is not installed" % name, code="tool_missing")
        given = self.root / "micropython.bin"
        self.assertEqual(self.chosen_for("ESP32_GENERIC", given, not_installed), (given, ESP32_INTERPRETER_OFFSET))

    def test_a_given_file_for_a_board_whose_build_no_entry_holds_starts_at_0(self):
        given = self.root / "micropython.bin"
        self.assertEqual(self.chosen_for("ESP32_GENERIC_C3", given), (given, 0))

    def test_a_given_file_for_a_board_whose_record_names_no_build_is_refused(self):
        from spark.records import tool_finder
        with self.assertRaises(tool_finder.ToolError) as said:
            image_builder.interpreter_for(self.root / "micropython.bin", self.project_on("no-such-board"))
        self.assertIn("no-such-board", str(said.exception))

    def test_a_given_file_with_a_broken_requirements_file_is_refused(self):
        from spark.records import tool_finder
        project = Path(tempfile.mkdtemp())
        (project / "requirements.json").write_text("{not json")
        with self.assertRaises(tool_finder.ToolError) as said:
            image_builder.interpreter_for(self.root / "micropython.bin", project)
        self.assertIn("requirements.json", str(said.exception))

    def test_a_project_with_no_board_takes_the_role_entry_s_offset(self):
        from spark.records import tool_finder
        found = tool_finder.Tool("micropython-esp32", "firmware-image", {"kind": "download", "flash_offset": "0x1000"},
                                 ["/downloads/esp32.bin"])
        self.assertEqual(image_builder.interpreter_for(None, Path(tempfile.mkdtemp()), FakeToolFinder({"firmware-image": found}).find).offset,
                         ESP32_INTERPRETER_OFFSET)

    def test_a_broken_flash_offset_is_a_tool_problem_on_every_path(self):
        from spark.records import tool_finder
        for broken in (4096, "-0x10", "zero"):
            with self.subTest(broken=broken):
                with self.assertRaises(tool_finder.ToolError) as said:
                    image_builder.offset_of({"kind": "download", "flash_offset": broken})
                self.assertIn("flash_offset", str(said.exception))

    @needs_littlefs
    def test_the_command_says_could_not_run_for_a_broken_flash_offset(self):
        import contextlib
        import io
        from spark.records import tool_finder
        found = tool_finder.Tool("micropython-esp32", "firmware-image", {"kind": "download", "flash_offset": "zero"},
                                 [str(self.root / "micropython.bin")])
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = flash_image.main(["--project", str(Path(tempfile.mkdtemp())), "--files", str(self.root / "fw"),
                                     "-o", str(self.root / "out.bin")], world_with(FakeToolFinder({"firmware-image": found}, fall_back=tool_finder.find).find))
        self.assertEqual(code, flash_image.EXIT_COULD_NOT_RUN)
        self.assertIn("flash_offset", err.getvalue())

    def test_the_command_names_a_tools_file_of_the_project_that_turns_littlefs_off(self):
        import contextlib
        import io
        project = Path(tempfile.mkdtemp())
        (project / ".spark").mkdir()
        (project / ".spark" / "tools.json").write_text(json.dumps({"littlefs-python": {"on": False}}))
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = flash_image.main(["--micropython", str(self.root / "micropython.bin"), "--project", str(project),
                                     "--files", str(self.root / "fw"), "-o", str(self.root / "out.bin")])
        self.assertEqual(code, flash_image.EXIT_COULD_NOT_RUN)
        self.assertIn("littlefs-python is turned off in this project's .spark/tools.json", err.getvalue())

    @needs_littlefs
    def test_the_command_says_where_the_interpreter_starts_and_ends(self):
        import contextlib
        import io
        esp32 = ("ESP32_GENERIC", ("micropython-esp32", self.with_the_esp32()["tools"]["micropython-esp32"]))
        for held, span in ((esp32, "MicroPython at 0x1000-0xa000"), (("ESP32_GENERIC_C3", None), "MicroPython at 0x0-0x9000")):
            out = io.StringIO()
            (self.root / "micropython.bin").write_bytes(fake_interpreter(offset=0x1000 if held[1] else 0))
            with self.subTest(build=held[0]), mock.patch.object(tool_finder, "build_entry", return_value=held), \
                    contextlib.redirect_stdout(out):
                code = flash_image.main(["--micropython", str(self.root / "micropython.bin"), "--project", str(self.root),
                                         "--files", str(self.root / "fw"), "-o", str(self.root / "out.bin")])
                self.assertEqual(code, flash_image.EXIT_OK)
                self.assertIn(span + ', filesystem at 0x200000, the "vfs" partition of its table)', out.getvalue())

    @needs_littlefs
    def test_the_command_writes_the_original_esp32_s_interpreter_at_0x1000(self):
        import contextlib
        import io
        esp32 = ("ESP32_GENERIC", ("micropython-esp32", self.with_the_esp32()["tools"]["micropython-esp32"]))
        (self.root / "micropython.bin").write_bytes(fake_interpreter(offset=ESP32_INTERPRETER_OFFSET))
        with mock.patch.object(tool_finder, "build_entry", return_value=esp32), contextlib.redirect_stdout(io.StringIO()):
            code = flash_image.main(["--micropython", str(self.root / "micropython.bin"), "--project", str(self.root),
                                     "--files", str(self.root / "fw"), "-o", str(self.root / "out.bin")])
        self.assertEqual(code, flash_image.EXIT_OK)
        written, interpreter = (self.root / "out.bin").read_bytes(), (self.root / "micropython.bin").read_bytes()
        self.assertEqual(written[:ESP32_INTERPRETER_OFFSET], b"\xff" * ESP32_INTERPRETER_OFFSET)
        self.assertEqual(written[ESP32_INTERPRETER_OFFSET:BOOTLOADER_TABLE_OFFSET], interpreter[:BOOTLOADER_TABLE_OFFSET - ESP32_INTERPRETER_OFFSET])

    def test_the_shipped_list_holds_the_original_esp32_s_build_at_0x1000(self):
        import re
        from spark.records import tool_finder
        entry = tool_finder.merged()["tools"]["micropython-esp32"]
        self.assertEqual((entry["micropython_port"], int(entry["flash_offset"], 0)), ("ESP32_GENERIC", ESP32_INTERPRETER_OFFSET))
        self.assertIsNone(tool_finder.entry_problem(entry))
        self.assertRegex(entry["sha256"], re.compile(r"^[0-9a-f]{64}$"))

    def test_the_shipped_list_holds_a_build_for_each_shipped_board(self):
        from spark.records import tool_finder
        held = {entry.get("micropython_port") for entry in tool_finder.merged()["tools"].values()}
        for record in sorted((ROOT / "boards").glob("*.json")):
            port = json.loads(record.read_text()).get("micropython_port")
            if port:
                self.assertIn(port, held, record.name)

    def test_a_given_build_is_used_as_given(self):
        self.assertEqual(image_builder.interpreter_for(self.root / "micropython.bin"), (self.root / "micropython.bin", 0))

    def test_no_littlefs_is_could_not_run_with_its_install(self):
        code, said = self.run_main(["--micropython", str(self.root / "micropython.bin")], failing="littlefs")
        self.assertEqual(code, flash_image.EXIT_COULD_NOT_RUN)
        self.assertIn("pip install --user littlefs-python", said)

    @needs_littlefs
    def test_no_build_given_and_none_downloaded_says_how_to_get_it(self):
        code, said = self.run_main([], failing="firmware-image")
        self.assertEqual(code, flash_image.EXIT_COULD_NOT_RUN)
        self.assertIn("/spark:setup add micropython-esp32s3", said)

    @needs_littlefs
    def test_with_no_build_given_the_download_goes_into_the_image(self):
        from spark.records import tool_finder
        found = tool_finder.Tool("micropython-esp32s3", "firmware-image", {}, [str(self.root / "micropython.bin")])
        code, said = self.run_main([], failing=None, answers={"firmware-image": found})
        self.assertEqual(code, flash_image.EXIT_OK, said)
        self.assertEqual((self.root / "out.bin").read_bytes()[:BOOTLOADER_TABLE_OFFSET], (self.root / "micropython.bin").read_bytes()[:BOOTLOADER_TABLE_OFFSET])

@needs_littlefs
class EachRefusalHasItsCodeTest(unittest.TestCase):
    """P684 (W6-F2): each refusal has its code, beside the sentence the command prints."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "fw").mkdir()
        (self.root / "fw" / "main.py").write_text("print('hi')\n")
        (self.root / "micropython.bin").write_bytes(fake_interpreter())

    def refusal_of(self, micropython="micropython.bin", files="fw", config=None, project=None):
        given = self.root / micropython if micropython else None
        made, refusal = image_builder.make_image(given, project or self.root, self.root / files, config)
        self.assertIsNone(made)
        return refusal

    def test_a_missing_interpreter_is_its_code(self):
        refusal = self.refusal_of(micropython="nope.bin")
        self.assertEqual(refusal.code, "no_interpreter")
        self.assertIn("micropython.org/download", refusal)

    def test_files_that_are_no_folder_are_its_code(self):
        self.assertEqual(self.refusal_of(files="fw/main.py").code, "files_not_folder")

    def test_files_the_file_system_does_not_take_are_its_code_not_a_traceback(self):
        # P689: a LittleFSError (no space, a name too long) escaped make_image as a traceback with exit 1
        (self.root / "fw" / "big.bin").write_bytes(bytes(3 << 20))
        refusal = self.refusal_of()
        self.assertEqual(refusal.code, "files_not_written")
        self.assertEqual(refusal, "the files were not written into the image's 2 MB file system: LittleFSError -28: LFS_ERR_NOSPC")

    def test_the_file_system_step_raises_the_value_error_that_carries_the_code(self):
        with self.assertRaises(image_builder.FilesystemError) as said:
            image_builder.filesystem([("/" + "n" * 300, b"x")])
        self.assertEqual(said.exception.code, "files_not_written")
        self.assertIn("LFS_ERR_NAMETOOLONG", str(said.exception))

    def test_an_interpreter_spark_cannot_use_is_its_code(self):
        (self.root / "micropython.bin").write_bytes(fake_interpreter(table=b"\xff" * TABLE_SIZE))
        self.assertEqual(self.refusal_of().code, "interpreter_unusable")

    def test_a_config_that_is_no_json_is_its_code_and_said_before_a_bad_build(self):
        (self.root / "micropython.bin").write_bytes(fake_interpreter(table=b"\xff" * TABLE_SIZE))
        refusal = self.refusal_of(config="{")
        self.assertEqual(refusal.code, "config_not_json")
        self.assertTrue(refusal.startswith("Expecting property name"), refusal)

    def test_a_build_spark_cannot_find_is_a_missing_tool(self):
        project = self.root / "project"
        project.mkdir()
        (project / "requirements.json").write_text("{")
        self.assertEqual(self.refusal_of(micropython=None, project=project).code, "tool_missing")

    def test_an_image_is_made_with_no_refusal(self):
        (interpreter, _, files, flash), refusal = image_builder.make_image(self.root / "micropython.bin", self.root,
                                                                         self.root / "fw")
        self.assertEqual((refusal, interpreter.offset, [name for name, _ in files], len(flash)),
                         (None, 0, ["/main.py"], MICROPYTHON_FLASH_SIZE))


class TheFlashImageOperationTest(unittest.TestCase):
    """P1419 #2036: flash-image is the Operation `flash-image` in the firmware's table. flash_image.py is one run_cli call whose
    builder hands the run's tool finder, and the image is written by `ImageFile`, the one Adapter that writes it."""

    def setUp(self):
        import shutil
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)  # each image the tests make is 4 MB
        (self.root / "fw").mkdir()
        (self.root / "fw" / "main.py").write_text("print('hi')\n")
        (self.root / "micropython.bin").write_bytes(fake_interpreter())

    def cli(self, argv, builder=None, cwd=None):
        """(exit code, stdout, stderr) of flash_image.main with `argv`, run in `cwd` when given."""
        import contextlib
        import io
        import os
        out, err, here = io.StringIO(), io.StringIO(), os.getcwd()
        try:
            os.chdir(cwd or here)
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = flash_image.main(argv, builder) if builder else flash_image.main(argv)
        finally:
            os.chdir(here)
        return code, out.getvalue(), err.getvalue()

    def test_the_catalogue_holds_it_with_its_effects_and_its_data(self):
        from spark import operation_catalogue
        from spark.firmware.make_flash_image import MakeFlashImage
        self.assertIs(operation_catalogue.CATALOGUE["flash-image"], MakeFlashImage)
        self.assertEqual((MakeFlashImage.effects, MakeFlashImage.data_keys),
                         (("reads", "writes"), ("image", "files", "micropython_at", "filesystem_at")))

    def refusal_of(self, **given):
        """The one item of a run that is refused, as the envelope holds it (`given` over an otherwise good run)."""
        from fakes import FakeOutsideWorld
        from platform_base.core.result import envelope_item
        from spark.firmware.make_flash_image import MakeFlashImage
        outside = FakeOutsideWorld(find_tool=given.pop("find_tool"))
        values = dict({"micropython": self.root / "micropython.bin", "project": self.root, "files": self.root / "fw",
                       "config": None, "output": self.root / "o.bin"}, **given)
        return envelope_item(MakeFlashImage().run(outside=outside, **values).findings[0])

    def test_no_firmware_folder_has_the_page_s_words_beside_the_chat_s(self):
        from spark.records import tool_finder
        finder = FakeToolFinder({}, fall_back=lambda name, project: tool_finder.Tool(name, None, {}, ["x"]))
        item = self.refusal_of(find_tool=finder.find, files=self.root / "firmware")
        self.assertEqual((item["code"], item["sentence_on_page"], item["fix_on_page"]),
                         ("files_not_folder", "No firmware yet.", "In Claude Code, Claude writes the firmware for this board."))
        self.assertIn("is not a directory", item["sentence"])

    def test_a_tool_that_is_missing_or_off_has_page_words_that_name_no_tool_and_no_command(self):
        def off(name):
            from spark.records import tool_finder
            raise tool_finder.ToolError("%s is turned off: /spark:setup add it", name, code="tool_missing")
        item = self.refusal_of(find_tool=off)
        self.assertEqual((item["code"], item["sentence_on_page"], item["fix_on_page"]),
                         ("tool_missing", "A tool that makes the image is not ready on this computer.", "In Claude Code, Claude sets it up with you."))

    def test_a_missing_build_is_could_not_run_with_its_fix_and_the_raw_line_on_stderr(self):
        import json as jsonlib
        from spark.firmware.make_flash_image import IMAGE_REFUSED_FIX
        gone = self.root / "nope.bin"
        code, out, err = self.cli(["--micropython", str(gone), "--files", str(self.root / "fw"), "-o", str(self.root / "f.bin"), "--json"])
        envelope = jsonlib.loads(out)
        self.assertEqual((code, envelope["op"], [(item["code"], item["fix"]) for item in envelope["unchecked"]]),
                         (2, "flash-image", [("no_interpreter", IMAGE_REFUSED_FIX)]))
        self.assertEqual(err, "flash_image.py: no interpreter at %s \u2014 download a build from micropython.org/download for the board's chip\n" % gone)

    def test_a_refusal_s_stderr_line_masks_the_home_folder_as_the_envelope_does(self):
        code, out, err = self.cli(["--micropython", str(Path.home() / "no-such-spark-test.bin"), "--files", str(self.root / "fw"),
                                   "-o", str(self.root / "f.bin"), "--json"])
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("flash_image.py: no interpreter at "), err)
        self.assertNotIn(str(Path.home()), err + out)

    @needs_littlefs
    def test_the_json_envelope_names_the_image_and_what_went_in(self):
        import json as jsonlib
        code, out, _ = self.cli(["--micropython", str(self.root / "micropython.bin"), "--project", str(self.root),
                                 "--files", str(self.root / "fw"), "-o", str(self.root / "sim" / "f.bin"), "--json"])
        envelope = jsonlib.loads(out)
        self.assertEqual((code, envelope["status"], sorted(envelope["data"])),
                         (0, "ok", sorted(["image", "files", "micropython_at", "filesystem_at"])))
        self.assertEqual(envelope["data"]["image"], "sim/f.bin")
        self.assertEqual(envelope["data"]["files"], [{"path": "/main.py", "bytes": 12}])
        self.assertEqual(envelope["data"]["filesystem_at"], 0x200000)
        self.assertEqual([step["op"] for step in envelope["next"]], ["look"])  # P1738: the free path's next step, with the whole path a person pastes (as every next step keeps it)
        self.assertNotIn(str(self.root), jsonlib.dumps({key: value for key, value in envelope.items() if key != "next"}))

    @needs_littlefs
    def test_a_run_from_firmware_with_no_project_masks_the_project_and_reads_its_tools_list(self):
        project = self.root.resolve() / "project"  # resolved: the project here is found from the real path of the folder
        (project / ".spark").mkdir(parents=True)
        (project / "firmware").mkdir()
        code, out, _ = self.cli(["--micropython", str(self.root / "micropython.bin"), "--files", str(self.root / "fw"),
                                 "-o", str(project / "out.bin")], cwd=project / "firmware")
        self.assertEqual(code, 0)
        self.assertIn("wrote out.bin: ", out)
        (project / ".spark" / "tools.json").write_text(json.dumps({"littlefs-python": {"on": False}}))
        code, _, err = self.cli(["--micropython", str(self.root / "micropython.bin"), "--files", str(self.root / "fw"),
                                 "-o", str(project / "out.bin")], cwd=project / "firmware")
        self.assertEqual(code, 2)
        self.assertIn("littlefs-python is turned off in this project's .spark/tools.json", err)

    @needs_littlefs
    def test_the_run_uses_the_finder_of_its_world(self):
        from fakes import FakeOutsideWorld
        from spark.records import tool_finder
        from spark.firmware.make_flash_image import MakeFlashImage
        finder = FakeToolFinder({}, fall_back=lambda name, project: tool_finder.Tool(name, None, {}, ["x"]))
        result = MakeFlashImage().run(outside=FakeOutsideWorld(find_tool=finder.find), micropython=self.root / "micropython.bin",
                                      project=self.root, files=self.root / "fw", config=None, output=self.root / "o.bin")
        self.assertEqual(([name for name, _ in finder.asked][:1], result.data["image"]), (["littlefs"], str(self.root / "o.bin")))

    def test_the_image_file_makes_the_folder_and_writes_the_bytes(self):
        from spark.firmware.image_builder import ImageFile
        ImageFile.write(self.root / "a" / "b" / "f.bin", b"\xe9")
        self.assertEqual((self.root / "a" / "b" / "f.bin").read_bytes(), b"\xe9")

    def test_the_private_copy_holds_the_bytes_at_0600_and_is_gone_after_the_block(self):
        """P1723: the copy esptool reads holds the bytes while the block runs, and is removed after it, also after an error."""
        import os
        import stat
        from spark.firmware.image_builder import ImageFile
        with ImageFile.private_copy(b"image bytes") as copy:
            self.assertEqual((copy.read_bytes(), stat.S_IMODE(os.stat(copy).st_mode)), (b"image bytes", 0o600))
        self.assertFalse(copy.exists())
        with self.assertRaises(KeyError):
            with ImageFile.private_copy(b"image bytes") as copy:
                raise KeyError("a fault in the block")
        self.assertFalse(copy.exists())

    def test_the_image_file_replaces_the_file_whole(self):
        """P1723: a reader that opened the old image reads the old bytes whole; the path gives the new ones, 0600."""
        import os
        import stat
        from spark.firmware.image_builder import ImageFile
        image = self.root / "image.bin"
        image.write_bytes(b"old image")
        with open(image, "rb") as reader:
            ImageFile.write(image, b"new")
            self.assertEqual((reader.read(), image.read_bytes(), stat.S_IMODE(os.stat(image).st_mode)),
                             (b"old image", b"new", 0o600))


if __name__ == "__main__":
    unittest.main()
