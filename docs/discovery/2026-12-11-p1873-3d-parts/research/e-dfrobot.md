# P1873 research E: DFRobot files for the items the PO owns

Read on 2026-12-11 about 03:15 CET. A script read the wiki page `https://wiki.dfrobot.com/<sku>` of each item.
It read link names only and downloaded no file. E: all counts below come from that run.

## Short answer

- Items checked: 106. They are the DFRobot items in the person's drawer and catalog.
- Pages found: 64. The other 42 gave HTTP 404, mostly `FIT` accessories.
- With a STEP file: 13.
- With a drawing and no STEP file: 20.
- DFRobot states no license on the pages read for the FireBeetle and the amplifier. So spark fetches a file for one
  person and never shares it. (H for the other pages.)

## Items with a STEP file

| SKU | Item | File |
| --- | --- | --- |
| [DFR0669](https://wiki.dfrobot.com/dfr0669) | Fermion: 3.5” 480x320 TFT LCD Capacitive Touchscreen with Mi | [DFR0669_tft-touchscreen-display-module_stpfile_v1.zip](https://dfimg.dfrobot.com/wiki/21129/DFR0669_tft-touchscreen-display-module_stpfile_v1.zip) |
| [DFR0768](https://wiki.dfrobot.com/dfr0768) | Fermion: DFPlayer Pro - A mini MP3 Player with On-board 128M | [DFR0768_dfplayer-pro_stpfile_V1.0.zip](https://dfimg.dfrobot.com/wiki/20169/DFR0768_dfplayer-pro_stpfile_V1.0.zip) |
| [DFR0928](https://wiki.dfrobot.com/dfr0928) | Fermion: 1.8" 128x160 IPS TFT LCD Display with MicroSD Card  | [DFR0928_ips-tft-display-module_stpfile_v1.zip](https://dfimg.dfrobot.com/wiki/21131/DFR0928_ips-tft-display-module_stpfile_v1.zip) |
| [DFR0954](https://wiki.dfrobot.com/dfr0954) | MAX98357 I2S Amplifier Module | [DFR0954_max98357a-i2s_stpfile_1.0.zip](https://dfimg.dfrobot.com/wiki/20560/DFR0954_max98357a-i2s_stpfile_1.0.zip) |
| [DFR0975](https://wiki.dfrobot.com/dfr0975) | FireBeetle 2 Board ESP32-S3 (N16R8) AIoT Microcontroller wit | [DFR0975_firebeetle-esp32-s3-ai-acceleration-board_stpfile_1.zip](https://dfimg.dfrobot.com/wiki/20529/DFR0975_firebeetle-esp32-s3-ai-acceleration-board_stpfile_1.zip) |
| [DFR0994](https://wiki.dfrobot.com/dfr0994) | Romeo ESP32-S3 Development Board for Robotics FPV RC Car | [DFR0994_romeo-esp32-s3_stpfile_V1.0.zip](https://dfimg.dfrobot.com/wiki/22811/DFR0994_romeo-esp32-s3_stpfile_V1.0.zip) |
| [DFR0995](https://wiki.dfrobot.com/dfr0995) | 1.47" 172×320 IPS LCD Display Module | [DFR0995_1-47-inch-display_stpfile_V1.0.zip](https://dfimg.dfrobot.com/wiki/19389/DFR0995_1-47-inch-display_stpfile_V1.0.zip) |
| [DFR0996](https://wiki.dfrobot.com/dfr0996) | Gravity: Magnetic Latching Relay for ESP32 / Arduino | [DFR0996_magnetic-latching-relay_stpfile_1.0.zip](https://dfimg.dfrobot.com/wiki/17651/DFR0996_magnetic-latching-relay_stpfile_1.0.zip) |
| [DFR1073](https://wiki.dfrobot.com/dfr1073) | Gravity: GP8413 2-Channel 15-bit I2C to 0-5V/10V DAC Module | [DFR1073_gravity-gp8413-2-channel-15-bit-i2c-dac-module_stpfile_V1.0.zip](https://dfimg.dfrobot.com/wiki/18681/DFR1073_gravity-gp8413-2-channel-15-bit-i2c-dac-module_stpfile_V1.0.zip) |
| [DFR1075](https://wiki.dfrobot.com/dfr1075) | FireBeetle 2 ESP32 C6 IoT Development Board (Supports Wi-Fi  | [DFR1075_firebeetle-esp32-c6-microcontroller_stpfile_v1.zip](https://dfimg.dfrobot.com/wiki/20576/DFR1075_firebeetle-esp32-c6-microcontroller_stpfile_v1.zip) |
| [SEN0526](https://wiki.dfrobot.com/sen0526) | Fermion: I2S MEMS Microphone (Breakout) | [SEN0526_i2s-mems-microphone_stpfile_v1.0.zip](https://dfimg.dfrobot.com/wiki/19409/SEN0526_i2s-mems-microphone_stpfile_v1.0.zip) |
| [SEN0623](https://wiki.dfrobot.com/sen0623) | C1001 60GHz mmWave Indoor Fall Detection Sensor for Arduino  | [SEN0623_c1001-mmwave-human-detection-sensor_stpfile_v1.zip](https://dfimg.dfrobot.com/wiki/21119/SEN0623_c1001-mmwave-human-detection-sensor_stpfile_v1.zip) |
| [SEN0636](https://wiki.dfrobot.com/sen0636) | Gravity: UV Index Sensor (240-370nm, UVA, UVB, UVC) | [SEN0636_uv-index-sensor_stpfile_v1.zip](https://dfimg.dfrobot.com/wiki/20197/SEN0636_uv-index-sensor_stpfile_v1.zip) |

## Items with a drawing only

[DFR0457](https://wiki.dfrobot.com/dfr0457), [DFR0469](https://wiki.dfrobot.com/dfr0469), [DFR0484](https://wiki.dfrobot.com/dfr0484), [DFR0523](https://wiki.dfrobot.com/dfr0523), [DFR0553](https://wiki.dfrobot.com/dfr0553), [DFR0559](https://wiki.dfrobot.com/dfr0559), [DFR0576](https://wiki.dfrobot.com/dfr0576), [DFR0626](https://wiki.dfrobot.com/dfr0626), [DFR0664](https://wiki.dfrobot.com/dfr0664), [DFR0821](https://wiki.dfrobot.com/dfr0821), [DFR0999](https://wiki.dfrobot.com/dfr0999), [DFR1025](https://wiki.dfrobot.com/dfr1025), [KIT0197](https://wiki.dfrobot.com/kit0197), [SEN0042](https://wiki.dfrobot.com/sen0042), [SEN0315](https://wiki.dfrobot.com/sen0315), [SEN0359](https://wiki.dfrobot.com/sen0359), [SEN0536](https://wiki.dfrobot.com/sen0536), [TEL0112](https://wiki.dfrobot.com/tel0112), [TEL0122](https://wiki.dfrobot.com/tel0122), [TEL0149](https://wiki.dfrobot.com/tel0149).

## Not checked

- No file was opened, so no size, height or version was read from it.
- A file name that holds none of `step`, `stp`, `3d`, `stl` or `f3d` was not counted as a 3D file.
- The product pages on dfrobot.com were not read. A page can link a file that the wiki does not.
