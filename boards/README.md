# Board definitions

> The schema and the contract are spark's. The steps are the smart bin's: they name a Makefile, `make check` and `config.py`,
> which a spark project does not have. With spark's own scripts, see [Your own dev board](../docs/guide/how-it-works.md#your-own-dev-board).

One file per board, holding everything the rest of the project needs to know about which
microcontroller this is: the silkscreen-to-GPIO map, which pins can wake it, which can read a voltage
(and which of those stop while the radio is on), which have a second job, which MicroPython build it runs, and what it is physically — its
footprint in the PCB design and its size on screen.

It exists because that knowledge was in six places — the firmware, the PCB design, the
simulator's part type, the pin-map checker, the placement code and a pile of comments — and six
copies of a fact are five chances to be wrong.

```text
spark/boards/                  the shipped LIBRARY — verified definitions, adopt without copying
  firebeetle2-esp32s3.json
  xiao-esp32-c6.json

your-project/
  requirements.json            <- its "board" names the project's board (D35).
  boards/active.json           the selection. Read only when the requirements name no board.
  boards/<id>.json             optional: your own definition. Yours always wins.
  .spark/board.json            GENERATED. The resolved, validated board every consumer reads.
```

The project's board is the board that `requirements.json` names. `parts.py --requirements` writes that file from the
parts you picked. The selection in `boards/active.json` names the board only when the requirements name none, or when
the project has no requirements yet ([P988](https://github.com/xmejkal/spark/issues/1441)). `/spark:init` writes the
selection:

```json
{ "schema": 1, "board": "firebeetle2-esp32s3" }
```

`init_project.py --board` says so when `requirements.json` names another board
([P1024](https://github.com/xmejkal/spark/issues/1498)).

A folder with only `requirements.json` is not found as a project without `--project`: the scripts find a project by
its `boards/active.json` or its `.spark/` folder.

A definition you verified yourself always beats a shared one, so a project's own `boards/<id>.json`
overrides the library. Nothing you have checked can be replaced by a plugin update.

## Switching board

```sh
boards.py --list          # what is available, and whether it is yours or the library's
parts.py --pick . board=<id> # pick the other board for the project's needs
parts.py --requirements . # requirements.json now names it
boards.py --resolve       # -> .spark/board.json, validated
make check                # what still disagrees
```

Nothing else names a board. The resolver validates the project's board and writes it to
`.spark/board.json`; Make, the firmware's spec generator and the simulator's diagram generator
all read that single file.

That indirection earns its place: the search and the schema check used to exist twice, once in
Python and once partially in TypeScript, and the shared library would have forced the second copy
to learn about a second directory. Resolving once means a consumer reads a file instead of
re-implementing a lookup.

## Adding a board

1. **Write `boards/<id>.json`.** Copy the closest existing one. `id` must match the filename and be a plain key:
   lower-case letters, digits and `-`. The `pins` keys, the `power_pads` keys and their rails, and
   `physical.footprint_export` are names — letters, digits and `_` — because the board is written with them as code;
   `physical.header.drill_mm` is a number. `boards.py --validate` refuses anything else.
   `physical.header.doubtful_pads` lists the pads whose net is in doubt, such as a ground pad silkscreened NC. The
   drawn breadboard needs it: write `[]` when none is doubtful, after checking. With several ground pads, the drawing
   wires `GND` to the first one in `power_pads` that is not doubtful (P955).
   The first header row of `header_order` is spark's left row, seen parts up with USB-C near (`footprint_emitter.pads`
   puts it at -x). Before reading a maker's picture with USB-C far, turn it around. `physical.header.row_side` states the
   side, with its source (P1334). A board that Wokwi's measured drawing places states `frame_turn` on its
   `data/wokwi-geometry.json` entry (Wokwi draws the USB-C at the top, the frame at the bottom): a picture in the frame is
   turned by it onto Wokwi's holes, and a test holds the two frames to each other (P1719).
   `physical.header.joined_pads` (optional, P962) is a fact `{value, verified, source, why_it_matters, cites}` whose value
   lists every group of pads that the maker's schematic joins inside the board, such as `[["3V3", "3V3_2"], ["GND1", "GND2"]]`.
   A group holds two pads or more of `header_order`, a pad is in one group only and in no `doubtful_pads`, and the pads of
   a group share one `power_pads` rail: every pad of a power group needs its own `power_pads` entry with that rail, and a group that mixes such a pad with one that has no entry is refused (`--fact-set` cannot write `power_pads`: add the entry to the record by hand first). `parts.py --fact-set` writes it, with a dry run first.
2. **Get the pin map from the vendor's Arduino variant header**, not from a pinout picture:
   `espressif/arduino-esp32` → `variants/<board>/pins_arduino.h`. Pinout diagrams are drawn by
   marketing; the header is what the toolchain compiles against. Cross-check it against the
   vendor wiki and record both under `sources`. A variant's A0-A19 list names no ADC unit: take the units from the
   chip's datasheet or technical reference manual ([ADC pins](#adc-pins)).
3. **Get the chip's capabilities from `soc_caps.h`** in `espressif/esp-idf`:
   `SOC_RTCIO_PIN_COUNT` gives the wake-capable range, `SOC_PM_SUPPORT_EXT0_WAKEUP` says whether
   `esp32.wake_on_ext0` exists, `SOC_PM_SUPPORT_EXT1_WAKEUP_MODE_PER_PIN` whether wake pins may
   have different polarities. Guessing any of these costs a bench session. Type stubs are no source for them. Seen in
   the stub wheels of `micropython-esp32-*-stubs` for 1.29.0 on 2026-10-01 (P60), not rechecked: they declare
   `Pin.IRQ_LOW_LEVEL`, and `wake_on_ext0` on the C6. In the runtime at v1.29.0 the only `IRQ_` names of `Pin` are
   `IRQ_RISING` and `IRQ_FALLING` (`ports/esp32/machine_pin.c`, read on 2026-11-19).
4. **Check it**: `boards.py --validate`. The contract is enforced, not documented.
5. **Rework `config.py`'s pin assignments.** Which function sits on which pin is a design
   decision, not a board fact — see below.
6. **Swap the footprint in `board.tsx`** to the one named in `physical.footprint_export`.
   Until `footprint_module` and `footprint_export` are filled in, `--validate --for-fab` fails
   and `make` refuses to export gerbers, which is deliberate: an unverified footprint is the one
   mistake here that costs money.

## What is a board fact, and what is not

The line that keeps this file honest:

- **A board fact** is true of the hardware whatever you build with it — D9 is GPIO0, GPIO11 is
  on ADC2, GPIO38 cannot wake the chip. These go in `boards/<id>.json`.
- **A design decision** is a choice you made — which pin the OPEN button is on, whether buttons
  are wired to GND or 3V3 (and therefore `config.WAKE_ON_HIGH`). These go in `config.py`.

`wake_on_high` was briefly in a board file during the S3 switch and had to come out: it follows
from how the buttons are wired, not from the board. A board file that accumulates decisions
stops being swappable, which is the whole point of the directory.

Steps 1–4 are mechanical. Step 5 is real work, and no amount of structure avoids it: moving to a
board with more wake-capable pins is precisely the kind of change that should make you revisit
the pin map rather than transplant it. Going from the XIAO ESP32-C6 to the FireBeetle 2 ESP32-S3
took the wake-capable pin count from 3 usable to 22, which changed every assignment.

## Serial without wires

`serial_without_wires: true` says a scenario hears the board's serial with no `$serialMonitor` wires in the diagram.
It is an observation or a definition fact, never behaviour: write its `//serial_without_wires` origin beside it (the
XIAO's: the kept Wokwi definition sets `mcuAttrs.serialInterface` to `USB_SERIAL_JTAG`, and walk 2 heard the board
with no wires; the FireBeetle 2's: walk 3's scenario heard it with no wires on wokwi-cli 0.27.1 and 0.28.0). `check_spine.py` reads it only as the value `true`, to leave out its "no serial monitor" warning. A
board without it keeps the warning.

## Flash size

`flash_mb` is the flash in MB: one number, or a list when one record covers SKUs with different flash (the FireBeetle
2: `[16, 4]`). Write its `//flash_mb` source beside it. `board_look.py` compares what esptool reads from a board with it. A record without `flash_mb` makes the flash field
unknown, and that is a warning.

## ADC pins

`adc_gpio` lists the pins with an ADC. On a chip with two ADCs (the ESP32, the ESP32-S3), the
`adc2_unusable_with_wifi` role in `pin_roles` names the pins on ADC2, which cannot be read while the radio is on. The pin
assigner reads both: a pin in the role offers no ADC, so a signal that needs `adc` never lands on it, a plain signal
spends it before an ADC1 pin, and a signal that names one and needs `adc` is refused with the reason
([P798](https://github.com/xmejkal/spark/issues/1120)). So an ADC2 pin may stay in `adc_gpio` (the T-Display test
fixture keeps both lists) or live in the role alone (the FireBeetle 2 lists ADC1 only). Cite each list's source beside
it, by its `documents` key, table and page: the ESP32's units are in its Technical Reference Manual (Table 6.11-1), the
S3's in its datasheet (Table 2-8).

Whether a chip needs the role is a fact in `data/chips.json`, cited to ESP-IDF v5.5.1
([P809](https://github.com/xmejkal/spark/issues/1145)). Its `adc2_used_by_wifi` is true for the ESP32, the ESP32-S2
and the ESP32-S3 ("ADC2 is also used by Wi-Fi"). A record of one of these chips without the role breaks the contract,
so `--validate` names it and the build stops at loading it. If the board breaks out no ADC2 pin, write the role with
`"gpio": []` and a note. The fact is false for the chips with one ADC and for the ESP32-P4, which has no Wi-Fi. It is
null for the ESP32-C3, whose ADC2 ESP-IDF does not support by default ("ADC2 oneshot mode is no longer supported";
a build can force it with `CONFIG_ADC_ONESHOT_FORCE_USE_ADC2_ON_C3`). For the C3 the table holds that as `adc2_oneshot_supported: false` and names its ADC2 pin in `adc2_gpio` (GPIO5), so a C3
board's GPIO5 offers no ADC, with or without the role, and `--validate` says nothing about the role
([P813](https://github.com/xmejkal/spark/issues/1164)). For a board without the role whose chip is null (and not the
C3) or not in the table, `--validate` prints "ADC2 role not checked" under the board and passes it. The check does not
read which pins the role lists.

## Button places

`physical.buttons` says where the BOOT and RESET buttons are. Each hint that tells a person to press one reads it
from the record of the project's board (D35): the board `requirements.json` names, or the selection's, when
`requirements.json` names none.
Write `seen_from` (how to hold the board), then `boot` and `reset`, each with its `silkscreen` letter and its `place`.
Write its `//buttons` source beside it. Write it only from a photo of a board you hold or from the maker's page. A
record without it, or with a part missing, gives the plain hint: "the BOOT button" and "RESET", with no place.

```json
"buttons": {
  "seen_from": "the metal shield facing you, USB-C at the top",
  "boot":  {"silkscreen": "B", "place": "top right, beside the USB-C"},
  "reset": {"silkscreen": "R", "place": "top left, beside the USB-C"}
}
```

## The board's own parts

A board that carries its own LED, buttons, display or battery-level pin names them in `pin_roles`, under `onboard_led`,
`onboard_button`, `onboard_display` or `onboard_battery_sense`. Each entry holds a `gpio` list and a `note` that says where the facts come from.
Three things follow from such an entry:

- `firmware/pins.py` names the part when the entry has exactly one GPIO (`ONBOARD_LED = 15`) or has `labels` (one line per
  label). An entry with an empty `gpio` list, or with several GPIOs and no `labels`, is legal, but `pins.py` names no pin of it.
- `/spark:idea` offers the board for a need that the part serves, such as "indicate light" for the LED. It offers the
  part only when `pins.py` names its pins, so an entry with no name for its pins is not offered.
- The build says that a passed run does not test the part.

An entry may also hold these keys:

- `active_level`: 0 or 1, the level that lights the LED or that a pressed button reads.
- `labels`: `{"S1": 0, "S2": 35}`. A label is capital letters and digits, and not `ON`. Each value is one of the entry's
  `gpio`. `pins.py` gets a line `ONBOARD_BUTTON_S1 = 0` per label. The note and the record's `documents` cite the labels.
- `facts`: `{"width": {"value": 135, "verified": false, "source": "…", "why_it_matters": "…"}}`. A name is lower-case
  letters and underscores, and not `on`. Each fact follows the part records' rule: a value, `verified` and a `source`,
  and a `why_it_matters` when the value is not verified. `pins.py` gets `ONBOARD_DISPLAY_WIDTH = 135`, with the source
  and "not verified" in the comment. Only a finite number or a word becomes a line, and `--validate` refuses a value that
  is a list, an object, or not finite.

```json
"onboard_display": {
  "gpio": [19, 18, 5, 16, 23, 4],
  "labels": {"MOSI": 19, "SCLK": 18, "CS": 5, "DC": 16, "RST": 23, "BL": 4},
  "facts": {"driver": {"value": "ST7789", "verified": true, "source": "documents.lilygo-t-display-readme, Pinout table"}},
  "note": "The TFT on SPI, from the pinout table of documents.lilygo-t-display-readme."
}
```

A battery-level pin is one GPIO that a divider from the battery is wired to, with the divider as a fact:
`"onboard_battery_sense": {"gpio": [34], "facts": {"divider": {"value": 2, "verified": true, "source": "…"}}, "note": "…"}`.
`pins.py` gets `ONBOARD_BATTERY_SENSE = 34` and `ONBOARD_BATTERY_SENSE_DIVIDER = 2`. The `divider` is the ratio: the battery
voltage divided by the pin voltage. The assigner keeps the pin free for
longer than a plain one, and says so when it must use it. `/spark:idea` offers the board for a `sense` need of `battery level`.
The build says that a passed run does not test the battery reading, because spark adds no battery to the diagram.

`--validate` refuses a `gpio` that is not a list of GPIO numbers, a label or a fact name that breaks these rules, and a
fact without its source. The T-Display record in `tests/data/boards/` is the one example today.

### The charger, the regulator and the battery input

These parts have no pin, so they are facts in the board's `power` block, not entries of `pin_roles`. Each fact holds a
`value`, `verified` and a `source`, as every fact does, and a `why_it_matters` when the value is not verified:

- `charger`: the chip that charges the battery, such as `TP4054`.
- `regulator`: the chip that makes the 3.3 V rail.
- `battery_input`: where the battery plugs in, in words. Say "pads" when the board has pads and no connector.

`/spark:idea` offers the board for a need of `power` / `charger`, `power` / `voltage regulator` or `connect` / `battery
input`. The offer reads the value only, so it does not say whether the fact is verified. `pins.py` names nothing for
these facts. `--validate` refuses a power fact with no source, a value that is a list, an object or a blank word, and a
`power` block that is not an object. The offer words are `onboard charger`, `onboard voltage regulator` and `onboard
battery input`. A need of `power` / `battery` means the cell, and no board part matches it.

### The radios

A board's radios are its chip's, so the board record does not name them. They are facts of the chip's row in
`data/chips.json`, each `true` and cited to the `SOC_*_SUPPORTED` line of the chip's ESP-IDF v5.5.1 `soc_caps.h`
([P990](https://github.com/xmejkal/spark/issues/1443)). The names are `wifi`, `bluetooth_le` and `ieee802154`. The
ESP32 and the ESP32-S3 hold `wifi` and `bluetooth_le`. The ESP32-C6 holds all three. Every other chip holds no radio
yet, and that does not mean it has none.

`/spark:idea` offers every board of the chip for a need of `communicate` / `wifi`, `ble`, `bluetooth`, `thread` or
`zigbee`. The offer words are `onboard Wi-Fi radio (WiFi)`, `onboard Bluetooth LE radio (BLE)` and `onboard 802.15.4
radio (Thread, Zigbee)`. The words in brackets are the words a need uses: spark splits "Wi-Fi" into "wi" and "fi", so
the need `wifi` meets only "(WiFi)". The ESP32's Bluetooth Classic has no name yet. A board that leaves out one of its
chip's radios gets a board key when a real board needs one.

Each of these three chips also holds `wifi_band`, `2.4 GHz`, cited to the printed pages of its Espressif datasheet that
state it ([P1013](https://github.com/xmejkal/spark/issues/1472)): the ESP32 v5.3 (pages 2 and 53), the ESP32-S3 v2.2
and the ESP32-C6 v1.5 (pages 3 and 70). Each datasheet gives the whole range of operating channels as 2412 to 2484 MHz,
so `--match` shows the Wi-Fi words as `onboard Wi-Fi radio (WiFi; 2.4 GHz only)`. No matcher reads the band: a need's
"2.4 GHz" or "only" scores as it did before, and `--offer` shows the words without it. A chip with no `wifi_band` shows
no band, and that does not mean it has none.

## Simulation

`wokwi_part_type` names the part the generated Wokwi diagram uses. If Wokwi has no model of the
exact board, a same-silicon devkit stands in and `wokwi_is_stand_in` says so — the diagram
addresses pins by GPIO number, so a stand-in costs the silkscreen labels in the picture, and the board's own LED and button
where the devkit has only bare header pins (P483).
A stand-in's `documents["wokwi-board"]` entry cites the stand-in's own file, so a GPIO it reaches is a header pin and the limits say so. `boards.py --validate` refuses a stand-in whose record cites no kept `wokwi-board`, and its build ends the simulation stage `skipped` with the code `stand_in_definition_missing` (P744). `load` still takes it, and the build, the look and the deploy go on.

A board whose `wokwi_part_type` is `null` still builds (P955). The full build and the board-only build end its
simulation stage `skipped` with the code `board_not_in_wokwi` (P977, P1207), before the converter runs. The sheet, the
picture and `pins.py` are still written, and the run exits 0. A skipped stage is no pass: nothing was simulated, so you
test the firmware on the board itself. To simulate it, name Wokwi's part for the board, or a devkit with the same chip
and `wokwi_is_stand_in: true`.

### Making a stand-in board

The FireBeetle 2 ESP32-C6 was the first board made this way ([P999](https://github.com/xmejkal/spark/issues/1455)).

1. Find a devkit with the same chip in Wokwi's registry, [wokwi/wokwi-boards](https://github.com/wokwi/wokwi-boards).
2. Keep its `board.json` in your store with `parts.py --keep <file> --url <its URL at a commit>`, and cite the entry that
   `--keep` gives back as `documents["wokwi-board"]`, with a title and the commit as the version. Wokwi's file is a vendor
   file: it stays in the store and is never committed.
3. Set the five keys: `wokwi_part_type` (the devkit's type), `wokwi_pin_naming: "gpio"`, `wokwi_power_pins` (each power
   pad by the devkit's name for it, such as `"GND1": "GND.1"`), `wokwi_is_stand_in: true`, and `physical.wokwi_size_px`,
   the file's millimetres at 96 dpi. Say in the `//wokwi_part_type` note what the devkit lacks and what it adds.
4. Run `boards.py --validate`. It refuses a stand-in that cites no kept `wokwi-board` entry (a `kept: false` entry too).
5. Build. A design that wires a pad whose GPIO the kept definition lacks ends its simulation stage `skipped` with the code
   `pin_not_in_wokwi_part`, before the converter runs, and the detail names the signal, the pad, the GPIO and the part:
   `LED_STATUS_LED on D3 (GPIO14): Wokwi has no DFRobot FireBeetle 2 ESP32-C6, so it simulates a stand-in,
   board-esp32-c6-devkitc-1, which has no pin on GPIO14`. Move that signal to a free pad with a `"signals"` entry,
   `{"name": <the signal>, "pin": <the pad>}`, and build again. A bus line cannot be pinned that way. The assigner may
   then put the next signal on the same pad: in the C6 clock, EPD_CS moved to D6 put EPD_DC on D3. Pin each signal that
   the build names until none is named ([P1310](https://github.com/xmejkal/spark/issues/1885) makes the assigner take such
   a pin last).
   A stand-in that names no kept definition (none, one with `kept` false, or one with no sha256 and file) ends the stage `skipped` with `stand_in_definition_missing`. A definition that is named but missing from the store still says nothing here, and the converter refuses the pin with its own words.
6. A known gap: a devkit that names a pin by a word, as the C6 devkit names GPIO16 and GPIO17 `TX` and `RX`, passes the
   guard, and the converter still refuses `"16"`. The assigner takes those pins last (a cost of 40), and a signal
   pinned there by name passes the guard too ([P1312](https://github.com/xmejkal/spark/issues/1888)).

Wokwi custom boards exist but are a browser-only feature (F1 → "Load custom board file"):
`wokwi.toml` has no board key, and the simulator loads boards from a bundle Wokwi hosts. Getting
a board supported headlessly means a PR to `wokwi/wokwi-boards`.
