# P1873: maker files for a 3D shape of each board and module

Read on 2026-12-11, 03:03 to 03:08 CET. **E** means read (pointer given). **H** means belief.
"HTTP date" is the server's Last-Modified header (GMT). "None stated" means no licence on the pages or files read.

## Short answer

- **XIAO ESP32-C6:** Seeed's wiki links a 3D model, but on GrabCAD, which refused our request (403). Seeed also publishes the whole KiCad project of the board. No STEP of the C6 is in what we downloaded from Seeed. (E)
- **FireBeetle 2 S3:** DFRobot publishes STEP and a dimension drawing. Licence: none stated; pages say "All rights reserved". (E)
- **Modules:** DFR0954 has STEP and drawing. Pololu VL6180X has STEP and drawing. DFR0534 has a drawing only. L9110S has neither. (E)
- **Libraries:** KiCad 10.0.6 and Espressif hold no model of either dev board. They hold the radio module, LED, button and JST header. (E)
- So spark can draw its own simple body from record sizes. The sizes missing are mostly heights and USB position. Maker STEP files without a licence can only be fetched by the person, never committed. (H)

## Seeed XIAO ESP32-C6

Source page: https://wiki.seeedstudio.com/xiao_esp32c6_getting_started/ , "Last updated on Aug 5, 2024". (E)

| Item | Finding |
| --- | --- |
| STEP | Link "XIAO ESP32-C6 3D Model": https://grabcad.com/library/seeed-studio-xiao-esp32-c6-1 (E). Not downloaded: 403. Author, date and licence not seen. GrabCAD downloads normally need an account (H). |
| KiCad project | https://files.seeedstudio.com/wiki/SeeedStudio-XIAO-ESP32C6/XIAO_ESP32_C6_v1.0_SCH&PCB_260114.zip , HTTP date 2026-01-26, sha256 `cea2ed66da575e4a1dd6c7a9acd60583ed4a9adbf6b1d2952851c1e4199c05fc`. Licence: none in the zip. (E) |
| What the PCB file holds | Board thickness 1.6; positions of the USB-C, U.FL and both buttons. Models are referenced for passives and the USB-C (`USB_C_Receptacle_GCT_USB4105...`, KiCad library). None for the chip, crystal or antenna. (E) |
| Footprints | https://files.seeedstudio.com/wiki/XIAO-KiCad-Library/New_XIAO_Series_Footprints.zip , HTTP date 2026-09-30, sha256 `671cb119639e489091b87a64e070d4aba1f22860ddfdbecc85ff143c0c295e28`. The C6 footprints point to models of other XIAO boards under `${AMZPATH}`; no model file is in the zip. (E) |
| Drawing | No dimension drawing linked on the wiki. Size "21 x 17.8mm" in its table. (E) |
| Seeed KiCad library | https://github.com/Seeed-Studio/OPL_Kicad_Library , CC-BY-SA-4.0, commit `b0035c51` (2026-06-23): C6 footprints, no C6 STEP. (E) |
| Third party | A web search names flux.ai, SnapEDA and Printables entries. Not opened, not maker files. (E for the search only) |
| Record has | outline 17.8 x 21; header 2 x 7, pitch 2.54, rows 15.24, first pad 2.88, drill, pad; buttons in words. (E, `boards/xiao-esp32-c6.json`) |
| Record lacks | thickness, height above and below, header height, USB-C position and overhang, button and antenna connector positions. (E) |
| KiCad / Espressif libraries | No XIAO model. (E) |

The 1.6 mm in the PCB file may be an editor default. Measure the board. (H)

## DFRobot FireBeetle 2 ESP32-S3 (DFR0975)

Source page: https://wiki.dfrobot.com/dfr0975 . Files are under `https://dfimg.dfrobot.com/wiki/20529/DFR0975_firebeetle-esp32-s3-ai-acceleration-board_<name>`. Licence: none stated. (E) See also `docs/discovery/2026-11-26-p1197-3d/spikes/s2-vendor-models.md`.

| `<name>` | HTTP date | sha256 | Holds (E) |
| --- | --- | --- | --- |
| `stpfile_1.zip` | 2026-06-17 | `0e7feac458213620edf605c85120bf314f17df51fc79858c8800450c019b6d4e` | RAR with `DFR0975.stp` (24.9 MB, header date 2023-10-20, sha256 `6c2fa63dd92cb8555d65828c2c9446dc758f0537b32f36a6e4fcfdf2bef0a3c9`), a Rhino file; a case STL zip |
| `dimension_V1.3.zip` | 2026-09-04 | `ef52dbaa4d7a64ba96108e46e27e16f11cff0e5f73e19cffa0dadf4189a012c2` | drawings V1.0 and V1.3; the V1.3 PDF (`be9992fc...`) is the one spark already keeps |
| `cad_1.zip` | 2026-06-12 | `a8d42a35c131a20a2520d228b5dd1888eb294292e3b243b363bf8fed4d1514e8` | 2D DXF, PDF, PNG dated 2023-10-20 |

- New since S2: the zip dates, and a 2D CAD zip. The STEP inside is still from 2023, so it predates drawing V1.3 (title block date 2026-06-17). The S2 faults (pitch 2.5635, wrong radio label) are not re-measured. (E for dates; H that the model is unchanged since S2)
- Drawing V1.3 gives 25.4 x 60.0, holes 22.0 x 56.6, thickness 1.6. It dimensions no height and no connector. (E, page 1)
- Record has: outline, thickness 1.6, corner radius, header (14 and 18, pitch, row spacing, first pad), four holes. (E)
- Record lacks: height above and below, header height, positions of USB-C, battery socket, side connectors, camera and display sockets. The record says why height is absent (`//max_component_height`). (E)
- KiCad / Espressif libraries: no FireBeetle model. Both hold `ESP32-S3-WROOM-1`. (E)

## Modules (`parts/`)

| Record | Maker STEP | Drawing | Record has / lacks | Library model |
| --- | --- | --- | --- | --- |
| `max98357a-dfr0954` | https://dfimg.dfrobot.com/wiki/20560/DFR0954_max98357a-i2s_stpfile_1.0.zip , HTTP 2025-12-31, sha256 `02a5a417c64e4bdb47e779cee7863ecd0aa24aaa62874ae450d8a8b54bcef6fb`; STEP header 2022-04-18, `0dc9932b50dbf9d9b5c49dbc29e0c3a7cf4de9cb41f68d80ca1f5fb080c1419c`. Licence none stated. (E) | `..._dimension_1.0.pdf` , HTTP 2025-12-31, `61639cfc4682bf4289400d61e04c570f26d324f7c73c37ecd07971a27a4ce7ff` (same as kept). DXF in `..._cad_1.0.zip`, `bec492380b3140059c43d3af3a9ef5b7e77bb23d2b2109cfef82e6a5145e0ab0`. (E) | Has 18 x 18; note gives PCB 1.6, total 7.1. Lacks these as fields, below-board height, socket position. (E) | none found |
| `vl6180x-breakout` (Pololu 2489) | https://www.pololu.com/file/0J1192/vl6180x-carrier-model.step , HTTP 2016-08-12, sha256 `2130b3a7f6f0104d63ffdcb8d142bffd30141c04a27793e1edc0459d550d7b5d`. Licence none stated on the resources page. (E) | https://www.pololu.com/file/0J1191/vl6180x-carrier-dimension-diagram.pdf , dated 2016-08-09, `c1c6c56d020d4e7e3cc175d96bbb91c1322027622a31953b9199f277d7de3ad1`. (E) | Has 12.7 x 17.8; note gives 1.02 thick, 1.2 above, two 2.2 holes. Lacks them as fields; header height. (E) | KiCad has only the chip family (`ST_VL53L1x`), not this board. (E) |
| `dfr0534-module` | none linked on https://wiki.dfrobot.com/dfr0534 (E) | https://dfimg.dfrobot.com/wiki/19342/DFR0534_mp3-player-module_dimension_V1.0.pdf , V1.0, kept `a1b7d6d666eb989e4249e59db014be02d7661038a41b2efd06b3c3f3e5fe8c81` (E) | Has 30 x 22. Lacks thickness, all heights, socket and USB positions. (E) | none |
| `l9110s-module` | no single maker (H) | none; record is the PO's calipers (E) | Has 29 x 23. Lacks thickness, heights, terminal positions. (E) | none |
| `dfrobot-fit0193` (protoboard) | not looked for | layout PNG, product page (E, record) | Has 100 x 75. Lacks thickness. (E) | not needed: a flat plate (H) |
| `led-red-5mm` | Kingbright: not looked for | datasheet kept (E) | Has 5.9 x 5.9; note gives 8.6 high. | KiCad `LED_THT.3dshapes/LED_D5.0mm.step` (E) |
| `tactile-button` | no maker named (E) | none | Has 6 x 6; cap height 4.3 to 12 by variant. | KiCad `Button_Switch_THT.3dshapes/SW_PUSH_6mm*.step`, several heights (E) |
| `jst-ph-2-power-inlet`, `speaker-terminal` | JST: not looked for | JST ePH.pdf (E, record) | Has 5.9 x 4.5. Lacks height. | KiCad `Connector_JST.3dshapes/JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical.step` (E) |

Libraries: KiCad's models and Espressif's (https://github.com/espressif/kicad-libraries , commit `d5b68fd9`, 2026-11-16) are CC-BY-SA 4.0 with an exception for designs that use them (E for Espressif's `LICENSE.md`; H for KiCad's, which that file calls the same). Espressif has radio modules and DevKit footprints, including C6-WROOM-1 and C6-MINI-1. The XIAO C6 uses the bare chip, so neither fits it (E, the PCB file's QFN32 footprint).

## Missing sizes

1. Height above and below: both boards, every module as a field.
2. Thickness: XIAO, DFR0534, L9110S, FIT0193.
3. Header height (plastic and pin, as soldered): everything. It depends on the person's header, not the maker. (H)
4. USB-C position and overhang: both boards (XIAO's is in the KiCad PCB). DFR0534 micro-USB.
5. Other connectors: FireBeetle battery and side sockets; DFR0954 and DFR0534 JST; L9110S terminals.
6. Button height: depends on the bought variant.

## Not checked

- The GrabCAD model itself.
- Pin pitch, sizes or heights inside any STEP. No file was opened in CAD.
- Whether `kicad-cli` can make a usable STEP from Seeed's PCB file. It looks worth one try. (H)
- Seeed's product page and datasheet for a drawing; the licence of Seeed's wiki repository.
- DFRobot's site-wide terms.
- Pololu's site-wide terms.
- Records outside `boards/` and `parts/`: the store's `catalog/` and `drawer/` (for example the Beetle ESP32-C6, DC jacks, RTCs). The store's `boards/` holds deploy logs and two XIAO photos, no new board record. (E)
