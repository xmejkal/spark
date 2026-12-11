# P1873 research D: where 3D models of boards, modules and parts are

Read 2026-12-11. E is a page or file that was read, with its URL. H is a belief. The licence points are our reading,
not legal advice. It adds to [P1197 research section 1](../../2026-11-26-p1197-3d/research.md) and does not repeat it.

## Short answer

- Do not draw the main boards again. DFRobot publishes STEP for the FireBeetle 2 ESP32-S3, the FireBeetle 2 ESP32-E
  and the MAX98357A module. Seeed's wiki sends you to GrabCAD for the XIAO ESP32-C6.
- None of these three vendor places gives a licence for the files that we found. spark can fetch them, not share them.
- Small parts (LED, button, JST, pin header, barrel jack, ESP32 module can) are in KiCad's library. It may be shared
  under CC-BY-SA 4.0 with attribution.
- Open sets we may copy: FreeCAD parts library (CC-BY 3.0), Adafruit (MIT), jscad-electronics (MIT), SparkFun
  (CC-BY-SA 4.0). They hold few of our exact modules.
- We found no open set that covers our modules. For those, spark's own shape from the record's numbers is the clean way.

## What exists for our boards and modules

| Ours | What exists | Licence | spark may |
|---|---|---|---|
| FireBeetle 2 ESP32-S3 (DFR0975, `boards/`) | Zip, 13 MB, with a `.rar` that holds `DFR0975.stp` (25 MB) and `.3dm`. E https://dfimg.dfrobot.com/wiki/20529/DFR0975_firebeetle-esp32-s3-ai-acceleration-board_stpfile_1.zip (linked from https://wiki.dfrobot.com/dfr0975/) | none found; the page says "All rights reserved" | fetch |
| FireBeetle 2 ESP32-E (DFR0654) | STEP, 27 MB. E https://dfimg.dfrobot.com/wiki/23249/DFR0654_firebeetle-2-esp32-e_stpfile_v1.0.zip | same | fetch |
| XIAO ESP32-C6 (`boards/`, drawer) | The wiki's "3D Model" link goes to https://grabcad.com/library/seeed-studio-xiao-esp32-c6-1 (E, the wiki page; GrabCAD answered 403, so the model and its uploader were not seen). Seeed's footprint zip has C6 footprints and no STEP (E https://files.seeedstudio.com/wiki/XIAO-KiCad-Library/New_XIAO_Series_Footprints.zip). | GrabCAD: "generally for private use" (E https://help.grabcad.com/article/246) | fetch by hand (a login is needed, H) |
| MAX98357A (DFR0954) | STEP, 5 MB. E https://dfimg.dfrobot.com/wiki/20560/DFR0954_max98357a-i2s_stpfile_1.0.zip | none found | fetch |
| L9110S module | No STEP found. NopSCADlib has an OpenSCAD `L9110S` (E `vitamins/pcbs.scad`) | GPL-3.0 | no copy into spark; own shape |
| DFR0534 voice module | The wiki page has no STEP link (E https://wiki.dfrobot.com/dfr0534/) | - | own shape |
| Other DFRobot modules (DFR0756, 0819, 0469, 0205, 1025, SEN0193, FIT0193) | No STEP link matched on their wiki pages (E, a pattern search, so one may be missed) | - | own shape |
| VL6180X breakout | Not searched by exact name | - | own shape |
| ESP32 DevKit (DOIT v1) | STEP in FreeCAD library; OpenSCAD in NopSCADlib | CC-BY 3.0; GPL-3.0 | redistribute the FreeCAD one |
| Buck, motor driver | FreeCAD: LM2596S and L298N STEP. NopSCADlib: MP1584EN, MT3608 (OpenSCAD) | CC-BY 3.0; GPL-3.0 | redistribute the FreeCAD ones |
| LED 5 mm, 6 mm button, JST PH, pin header, barrel jack, ESP32-S3-WROOM-1 | KiCad packages3D, each file seen (E https://gitlab.com/kicad/libraries/kicad-packages3D) | CC-BY-SA 4.0 with design exception | redistribute with attribution, or fetch |
| Perfboard, breadboard | Adafruit Perma-Proto STEP (not our boards). NopSCADlib has perfboards by size. No breadboard STEP found. | MIT; GPL-3.0 | draw our own: holes are simple |
| OLED, LCD, e-paper | Adafruit and SparkFun have their own OLEDs; FreeCAD has a 4x20 LCD. The MH-ET 2.9 inch e-paper: not searched. | MIT; CC-BY-SA; CC-BY | fetch or own shape |

## Sources

| Source | What it holds | Licence as written | spark may |
|---|---|---|---|
| KiCad packages3D | Generic parts and ESP32 modules. No XIAO or FireBeetle (H). | CC-BY-SA 4.0, design exception. E https://www.kicad.org/libraries/license/ | redistribute (share-alike) or fetch |
| Espressif kicad-libraries | Module STEP | CC-BY-SA 4.0, same exception. E https://github.com/espressif/kicad-libraries/blob/main/LICENSE.md | same |
| Seeed OPL_Kicad_Library | XIAO footprints and symbols. 4 STEP/WRL files in the whole repo; for XIAO only the Wio-SX1262. The C6 footprints in the zip name STEP files of other XIAO boards (C3, S3 and others), none of a C6, under a `${AMZPATH}` that is not shipped. E https://github.com/Seeed-Studio/OPL_Kicad_Library | CC-BY-SA 4.0 | redistribute, but little to take |
| Seeed wiki | Links to files and to GrabCAD | "Documents and Images" CC BY-SA 4.0; the page names no CAD files. E https://wiki.seeedstudio.com/License/ | unclear for CAD: fetch |
| Seeed OSHW-XIAO-Series | No STEP file seen in the file list | MIT. E https://github.com/Seeed-Studio/OSHW-XIAO-Series | nothing to take |
| DFRobot wiki | STEP per product, some products | none found | fetch |
| FreeCAD parts library | DevKit, buck, L298N, LEDs, buttons, LCD | "All of it is licensed under the Creative Commons Attribution 3.0". Each part's author is in the git history. E https://github.com/FreeCAD/FreeCAD-library/blob/master/LICENSE-Assets | redistribute with the author's name |
| tscircuit jscad-electronics | Shapes made by code: headers, JST, LEDs, buttons, screens | MIT. E https://github.com/tscircuit/jscad-electronics | redistribute with the notice |
| tscircuit registry | `tsci search "xiao"` gave no result (E, that one search). ESP32 imports point to `modelcdn.tscircuit.com/easyeda_models` (E, search result), so EasyEDA's models. | Terms: no content "copied, reproduced, aggregated, republished" without written permission; no systematic retrieval. E https://registry.tscircuit.com/legal/terms-of-service.html | use through the tool; no copy |
| atopile packages | 1316 STEP files inside part folders. The one checked is a module marked `source="easyeda:C3013922"`. E https://github.com/atopile/packages | repo MIT; the STEP comes from EasyEDA, which a repo licence cannot relicense (H) | fetch at most |
| EasyEDA/LCSC, SnapMagic | Vendor parts | see P1197. SnapMagic: no more than 10 files "to or through any one location" and no upload to another site. E https://www.snapeda.com/about/terms/ | no |
| NopSCADlib | OpenSCAD boards: XIAO (first Seeeduino XIAO), L9110S, MP1584EN, ESP32 DOIT, perfboards. Mesh only, no STEP. | GPL-3.0; some STL are MIT or CC BY-SA. E https://github.com/nophead/NopSCADlib | not into spark's code; a person may run it |
| cq_warehouse, bd_warehouse | Mechanical parts by code (fasteners, bearings and so on, H); no ESP boards | Apache-2.0 (E, GitHub licence field) | useful for a case, not for boards |
| Adafruit_CAD_Parts | Adafruit boards, Perma-Proto, buttons | MIT (P1197) | redistribute |
| SparkFun 3d_models | SparkFun products, screw terminals | CC BY-SA 4.0 (P1197) | redistribute (share-alike) |
| Wokwi (wokwi-boards, wokwi-elements) | 2D SVG and JSON. No STEP, STL or GLB in wokwi-boards. | wokwi-elements MIT; wokwi-boards shows no licence. E https://github.com/wokwi/wokwi-boards | no 3D to take |
| Fritzing parts | 2D drawings only (H). A forum thread has a FireBeetle 2 S3 part. | CC BY-SA 3.0. E https://github.com/fritzing/fritzing-parts/blob/develop/LICENSE.txt | no 3D to take |
| Printables | Single uploads, such as XIAO models | each model its own: CC, GNU, BSD, Apache, CERN OHL, "Standard Digital File License" and others. E https://www.prusa3d.com/page/terms-of-service-of-printables-com_231249/ | only a model whose own licence allows it |
| Thingiverse, MakerWorld | Single uploads | per model (H); pages not read | same |
| GitHub, third-party XIAO projects | Many C6 footprints; at least one C6 STEP (`notthetup/easy-remote`, origin not stated). `medo64/Medo.KiCad` has footprints and a `3dmodels` folder. | no licence field on either (E, gh) | no |

We found no CERN-OHL or Open Compute hub of module models (two or three searches, so H).

## How a shared spark store could hold models

Today (E, this Mac): `~/.local/share/spark` has `catalog/` (part records), `drawer/` (what the person owns),
`boards/` and `sources/<sha256>/` (186 folders, 77 MB). The repo has `boards/` and `parts/` records. We saw no 3D file in it. The store also holds private things: board files named by MAC address, photos,
the drawer and notes. **So a shared store must be a new, separate repo that takes named records only.** It must never
be a copy of this folder.

[Keeping sources](../../../archive/2026-10-01-keeping-sources.md) already says: the record holds URL, version, sha256
and date, and the file stays on the person's machine. A model fits that with no new idea.

| Option | The shared repo holds | Allows | Limits |
|---|---|---|---|
| A. Own shapes | the record's numbers; the model is generated | any source of numbers that we measured or cite; spark picks the licence | boxes and headers, not photo-real. Do not trace a vendor STEP. spark's PolyForm Noncommercial would stop others from commercial reuse; a data store may want CC-BY 4.0 or CC0 (his choice) |
| B. Pointer plus sha256 | URL, sha256, placement (offset, rotation), licence note | any source, as nothing is redistributed | each person downloads; a vendor can replace or remove the file; GrabCAD needs a hand step; big files (25 MB) |
| C. Open copy | the file, its licence text, author, source URL | KiCad, Espressif, SparkFun (CC-BY-SA: stays CC-BY-SA, also if edited); FreeCAD (CC-BY: name the author); Adafruit, jscad-electronics (MIT: keep the notice) | not DFRobot, GrabCAD, EasyEDA, SnapMagic; each file needs its licence beside it |

Our reading: use all three, in this order. B for a vendor's exact model. A as the fallback that always works. C for
generic parts only. Ask DFRobot and Seeed in writing whether their STEP files may be shared; a yes moves them to C.
A "licence" field on each model entry is needed from the first day.

Note for AGENTS.md: it says never commit a vendor file. Option C in spark's own repo would break that, so C belongs in
the separate store repo, if he allows it.

## What we did not check

- No model was opened in CAD. Size and accuracy are unknown.
- GrabCAD, Printables model pages, Thingiverse and MakerWorld model pages (403 or not read).
- DFRobot's and Seeed's own site terms of use (the addresses we tried gave 404 or no copyright clause).
- Waveshare, LILYGO, AZ-Delivery, Czech shops; e-paper, VL6180X, INMP441, IP2312, DS3231 generic boards.
- modules.tscircuit.com did not resolve. The registry was searched once.
- KiCad third-party libraries beyond the ones above.
