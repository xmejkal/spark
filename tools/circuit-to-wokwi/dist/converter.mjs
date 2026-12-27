// cli.ts
import { readFile, writeFile } from "node:fs/promises";
import { basename } from "node:path";

// lib/geometry.ts
import { readdirSync, readFileSync as readFileSync2 } from "node:fs";
import { join } from "node:path";

// node_modules/@wokwi/diagram-lint/dist/registry/parts.json
var parts_default = [
  {
    type: "board-aitewinrobot-esp32c3-supermini",
    pins: [
      "0",
      "1",
      "2",
      "3",
      "3V3",
      "4",
      "5",
      "5V",
      "6",
      "7",
      "8",
      "9",
      "10",
      "GND",
      "RX",
      "TX"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-aitewinrobot-esp32h2-supermini",
    pins: [
      "0",
      "1",
      "2",
      "3",
      "3V3",
      "4",
      "5",
      "5V",
      "8",
      "9",
      "10",
      "11",
      "12",
      "13",
      "14",
      "22",
      "25",
      "26",
      "27",
      "GND",
      "RX",
      "TX"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-arduino-nano-esp32",
    pins: [
      "3V3",
      "$gpio45",
      "A0",
      "A1",
      "A2",
      "A3",
      "A4",
      "A5",
      "A6",
      "A7",
      "B0",
      "B1",
      "D10",
      "D11",
      "D12",
      "D13",
      "D2",
      "D3",
      "D4",
      "D5",
      "D6",
      "D7",
      "D8",
      "D9",
      "GND.1",
      "GND.2",
      "RST",
      "RX0",
      "TX1",
      "VBUS",
      "VIN"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-cd74hc4067",
    pins: [
      "COM",
      "EN",
      "GND",
      "I0",
      "I1",
      "I10",
      "I11",
      "I12",
      "I13",
      "I14",
      "I15",
      "I2",
      "I3",
      "I4",
      "I5",
      "I6",
      "I7",
      "I8",
      "I9",
      "S0",
      "S1",
      "S2",
      "S3",
      "VCC"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-ds18b20",
    pins: [
      "DQ",
      "GND",
      "VCC"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-epaper-2in9",
    pins: [
      "BUSY",
      "CLK",
      "CS",
      "DC",
      "DIN",
      "GND",
      "RST",
      "VCC"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-esp-01",
    pins: [
      "CH_PD",
      "GND",
      "GPIO0",
      "GPIO2",
      "RESET",
      "RX",
      "TX",
      "VCC"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-esp32-c3-devkitm-1",
    pins: [
      "0",
      "1",
      "2",
      "3",
      "3V3.1",
      "3V3.2",
      "4",
      "5",
      "5V.1",
      "5V.2",
      "6",
      "7",
      "8",
      "9",
      "10",
      "18",
      "19",
      "GND.1",
      "GND.10",
      "GND.2",
      "GND.3",
      "GND.4",
      "GND.5",
      "GND.6",
      "GND.7",
      "GND.8",
      "GND.9",
      "RST",
      "RX",
      "TX"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-esp32-c3-rust-1",
    pins: [
      "0",
      "1",
      "2",
      "3",
      "3V3",
      "4",
      "5",
      "5V",
      "6",
      "7",
      "8.1",
      "8.2",
      "9",
      "10",
      "18",
      "19",
      "20",
      "21",
      "$sens1_SCL",
      "$sens1_SDA",
      "$sens2_SCL",
      "$sens2_SDA",
      "BAT+",
      "EN",
      "GND",
      "NC1",
      "NC2",
      "NC3",
      "NC4",
      "NC5",
      "NC6",
      "RST"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-esp32-c5-devkitc-1",
    pins: [
      "0",
      "1",
      "2",
      "3",
      "3V3",
      "4",
      "5",
      "5V",
      "6",
      "7",
      "8",
      "9",
      "10",
      "13",
      "14",
      "15",
      "23",
      "24",
      "25",
      "26",
      "27",
      "28",
      "GND.1",
      "GND.2",
      "GND.3",
      "GND.4",
      "NC0",
      "NC1",
      "NC2",
      "RST",
      "RX",
      "TX"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-esp32-c6-devkitc-1",
    pins: [
      "0",
      "1",
      "2",
      "3",
      "3V3",
      "4",
      "5",
      "5V",
      "6",
      "7",
      "8",
      "9",
      "10",
      "11",
      "12",
      "13",
      "15",
      "18",
      "19",
      "20",
      "21",
      "22",
      "23",
      "GND.1",
      "GND.2",
      "GND.3",
      "GND.4",
      "NC0",
      "NC1",
      "RST",
      "RX",
      "TX"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-esp32-cam",
    pins: [
      "0",
      "2",
      "3V3",
      "4",
      "5V.1",
      "12",
      "13",
      "14",
      "15",
      "16",
      "$gpio33",
      "$gpio4",
      "$sd_clk",
      "$sd_cmd",
      "$sd_d0",
      "$sd_d1",
      "$sd_d2",
      "$sd_d3",
      "GND.1",
      "GND.2",
      "GNd.3",
      "RX",
      "TX",
      "VCC"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-esp32-devkit-c-v4",
    pins: [
      "0",
      "2",
      "3V3",
      "4",
      "5",
      "5V",
      "12",
      "13",
      "14",
      "15",
      "16",
      "17",
      "18",
      "19",
      "21",
      "22",
      "23",
      "25",
      "26",
      "27",
      "32",
      "33",
      "34",
      "35",
      "CLK",
      "CMD",
      "D0",
      "D1",
      "D2",
      "D3",
      "EN",
      "GND.1",
      "GND.2",
      "GND.3",
      "RX",
      "TX",
      "VN",
      "VP"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-esp32-devkit-v1",
    pins: [
      "3V3",
      "D12",
      "D13",
      "D14",
      "D15",
      "D18",
      "D19",
      "D2",
      "D21",
      "D22",
      "D23",
      "D25",
      "D26",
      "D27",
      "D32",
      "D33",
      "D34",
      "D35",
      "D4",
      "D5",
      "EN",
      "GND.1",
      "GND.2",
      "RX0",
      "RX2",
      "TX0",
      "TX2",
      "VIN",
      "VN",
      "VP"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-esp32-h2-devkitm-1",
    pins: [
      "0",
      "1",
      "2",
      "3",
      "3V3",
      "4",
      "5",
      "5V",
      "8",
      "9",
      "10",
      "11",
      "12",
      "13",
      "14",
      "22",
      "25",
      "26",
      "27",
      "GND.1",
      "GND.2",
      "GND.3",
      "GND.4",
      "GND.5",
      "GND.6",
      "NC",
      "RST",
      "RX",
      "TX",
      "VBAT"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-esp32-p4-function-ev",
    pins: [
      "0",
      "1",
      "2",
      "3",
      "3V3.1",
      "3V3.2",
      "4",
      "5",
      "5V.1",
      "5V.2",
      "6",
      "7",
      "8",
      "20",
      "21",
      "22",
      "23",
      "24",
      "25",
      "26",
      "27",
      "32",
      "33",
      "36",
      "37",
      "38",
      "45",
      "46",
      "47",
      "48",
      "53",
      "54",
      "$gpio10",
      "$gpio11",
      "$gpio12",
      "$gpio13",
      "$gpio14",
      "$gpio15",
      "$gpio16",
      "$gpio17",
      "$gpio18",
      "$gpio19",
      "$gpio28",
      "$gpio29",
      "$gpio30",
      "$gpio31",
      "$gpio34",
      "$gpio35",
      "$gpio39",
      "$gpio40",
      "$gpio41",
      "$gpio42",
      "$gpio43",
      "$gpio44",
      "$gpio49",
      "$gpio50",
      "$gpio51",
      "$gpio52",
      "$gpio9",
      "GND.1",
      "GND.2",
      "GND.3",
      "GND.4",
      "GND.5",
      "GND.6",
      "GND.7",
      "GND.8"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-esp32-p4-preview",
    pins: [
      "0",
      "1",
      "2",
      "3",
      "3V3",
      "4",
      "5",
      "5V",
      "6",
      "7",
      "8",
      "9",
      "10",
      "11",
      "12",
      "13",
      "14",
      "15",
      "16",
      "17",
      "18",
      "19",
      "20",
      "21",
      "22",
      "23",
      "24",
      "25",
      "26",
      "27",
      "28",
      "29",
      "30",
      "31",
      "32",
      "33",
      "34",
      "35",
      "36",
      "39",
      "40",
      "41",
      "42",
      "43",
      "44",
      "45",
      "46",
      "47",
      "48",
      "49",
      "50",
      "51",
      "52",
      "53",
      "54",
      "55",
      "GND.1",
      "GND.2",
      "GND.3",
      "RST",
      "RX",
      "TX"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-esp32-s2-devkitm-1",
    pins: [
      "0",
      "1",
      "2",
      "3",
      "3V3",
      "4",
      "5",
      "5V",
      "6",
      "7",
      "8",
      "9",
      "10",
      "11",
      "12",
      "13",
      "14",
      "15",
      "16",
      "17",
      "18",
      "19",
      "20",
      "21",
      "26",
      "33",
      "34",
      "35",
      "36",
      "37",
      "38",
      "39",
      "40",
      "41",
      "42",
      "45",
      "46",
      "GND.1",
      "GND.2",
      "RST",
      "RX",
      "TX"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-esp32-s3-box-3",
    pins: [
      "3V3.1",
      "3V3.2",
      "3V3.3",
      "3V3.4",
      "$gpio18",
      "$gpio3",
      "$gpio4",
      "$gpio48",
      "$gpio5",
      "$gpio6",
      "$gpio7",
      "$gpio8",
      "G10",
      "G11",
      "G12",
      "G13",
      "G14",
      "G19",
      "G20",
      "G21",
      "G38",
      "G39",
      "G40",
      "G41",
      "G42",
      "G43",
      "G44",
      "G9",
      "GND.1",
      "GND.2",
      "GND.3",
      "GND.4"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-esp32-s3-box",
    pins: [
      "3V3.1",
      "3V3.2",
      "3V3.3",
      "3V3.4",
      "$gpio18",
      "$gpio3",
      "$gpio4",
      "$gpio48",
      "$gpio5",
      "$gpio6",
      "$gpio7",
      "$gpio8",
      "G10",
      "G11",
      "G12",
      "G13",
      "G14",
      "G19",
      "G20",
      "G21",
      "G38",
      "G39",
      "G40",
      "G41",
      "G42",
      "G43",
      "G44",
      "G9",
      "GND.1",
      "GND.2",
      "GND.3",
      "GND.4"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-esp32-s3-devkitc-1",
    pins: [
      "0",
      "1",
      "2",
      "3",
      "3V3.1",
      "3V3.2",
      "4",
      "5",
      "5V",
      "6",
      "7",
      "8",
      "9",
      "10",
      "11",
      "12",
      "13",
      "14",
      "15",
      "16",
      "17",
      "18",
      "19",
      "20",
      "21",
      "35",
      "36",
      "37",
      "38",
      "39",
      "40",
      "41",
      "42",
      "45",
      "46",
      "47",
      "48",
      "GND.1",
      "GND.2",
      "GND.3",
      "GND.4",
      "RST",
      "RX",
      "TX"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-franzininho-wifi",
    pins: [
      "0",
      "1",
      "2",
      "3",
      "3V3.1",
      "3V3.2",
      "4",
      "5",
      "5V.1",
      "5V.2",
      "5V.3",
      "6",
      "7",
      "8",
      "9",
      "10",
      "11",
      "12",
      "13",
      "14",
      "15",
      "16",
      "17",
      "18",
      "21",
      "21.2",
      "26",
      "33",
      "34",
      "35",
      "36",
      "37",
      "38",
      "39",
      "40",
      "41",
      "42",
      "43",
      "44",
      "45",
      "46",
      "GND.1",
      "GND.2",
      "GND.3",
      "GND.4",
      "GND.5",
      "GND.6",
      "GND.7",
      "SCL",
      "SDA"
    ],
    documented: true,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-grove-oled-sh1107",
    pins: [
      "GND.1",
      "SCL.1",
      "SDA",
      "VCC"
    ],
    documented: true,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-ili9341-cap-touch",
    pins: [
      "CS",
      "D/C",
      "GND",
      "LED",
      "MISO",
      "MOSI",
      "RST",
      "SCK",
      "SCL",
      "SDA",
      "VCC"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-ili9881c-8in",
    pins: [],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-lm35",
    pins: [
      "GND",
      "OUT",
      "VCC"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-m5stack-core-s3",
    pins: [
      "3V3.1",
      "5V.1",
      "$gpio3",
      "$gpio35",
      "$gpio36",
      "$gpio37",
      "BAT",
      "G0",
      "G1",
      "G10",
      "G11",
      "G12",
      "G13",
      "G14",
      "G17",
      "G18",
      "G2",
      "G35",
      "G36",
      "G37",
      "G43",
      "G44",
      "G5",
      "G6",
      "G7",
      "G8",
      "G8.2",
      "G9",
      "G9.2",
      "GND.1",
      "GND.2",
      "GND.3",
      "GND.4",
      "GND.5",
      "GND.6",
      "RST.1",
      "RX",
      "SCL",
      "SDA",
      "TX",
      "VCC.1",
      "VCC.2",
      "VCC.3"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-mch2022-badge",
    pins: [
      "3V3",
      "$kite1",
      "$kite2",
      "$kite3",
      "$kite4",
      "D12",
      "D13",
      "D14",
      "D15",
      "D18",
      "D19",
      "D2",
      "D21",
      "D22",
      "D23",
      "D25",
      "D26",
      "D27",
      "D32",
      "D33",
      "D34",
      "D35",
      "D4",
      "D5",
      "EN",
      "GND",
      "RX0",
      "RX2",
      "TX0",
      "TX2",
      "VIN",
      "VN",
      "VP"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-nokia-5110",
    pins: [
      "BL",
      "BL.2",
      "CE",
      "CE.2",
      "CLK",
      "CLK.2 ",
      "DC",
      "DC.2",
      "DIN",
      "DIN.2 ",
      "GND",
      "GND.2 ",
      "RST",
      "RST.2 ",
      "VCC",
      "VCC.2 "
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-notecarrier-a",
    pins: [
      "ATTN",
      "AUX1",
      "AUX2",
      "AUX3",
      "AUX4",
      "AUXEN",
      "AUXRX",
      "AUXTX",
      "BAT",
      "EN",
      "GND",
      "MAIN",
      "NC1",
      "NC2",
      "RST",
      "RX",
      "SCL",
      "SDA",
      "TX",
      "V+",
      "VIO",
      "VUSB"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-pi-pico-w",
    pins: [
      "3V3",
      "3V3_EN",
      "$gpio24",
      "$gpio29",
      "ADC_VREF",
      "GND.1",
      "GND.2",
      "GND.3",
      "GND.4",
      "GND.5",
      "GND.6",
      "GND.7",
      "GND.8",
      "GP0",
      "GP1",
      "GP10",
      "GP11",
      "GP12",
      "GP13",
      "GP14",
      "GP15",
      "GP16",
      "GP17",
      "GP18",
      "GP19",
      "GP2",
      "GP20",
      "GP21",
      "GP22",
      "GP26",
      "GP27",
      "GP28",
      "GP3",
      "GP4",
      "GP5",
      "GP6",
      "GP7",
      "GP8",
      "GP9",
      "RUN",
      "TP4",
      "TP5",
      "VBUS",
      "VSYS"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-pi-pico",
    pins: [
      "3V3",
      "3V3_EN",
      "ADC_VREF",
      "GND.1",
      "GND.2",
      "GND.3",
      "GND.4",
      "GND.5",
      "GND.6",
      "GND.7",
      "GND.8",
      "GP0",
      "GP1",
      "GP10",
      "GP11",
      "GP12",
      "GP13",
      "GP14",
      "GP15",
      "GP16",
      "GP17",
      "GP18",
      "GP19",
      "GP2",
      "GP20",
      "GP21",
      "GP22",
      "GP26",
      "GP27",
      "GP28",
      "GP3",
      "GP4",
      "GP5",
      "GP6",
      "GP7",
      "GP8",
      "GP9",
      "RUN",
      "TP4",
      "TP5",
      "VBUS",
      "VSYS"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-ssd1306",
    pins: [
      "GND",
      "SCL",
      "SDA",
      "VCC"
    ],
    documented: true,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-st-nucleo-c031c6",
    pins: [
      "3V3.1",
      "3V3.2",
      "5V.1",
      "5V.2",
      "5V.3",
      "A0",
      "A1",
      "A2",
      "A3",
      "A4",
      "A5",
      "AGND",
      "AVDD.1",
      "AVDD.2",
      "D0",
      "D1",
      "D10",
      "D11",
      "D12",
      "D13",
      "D14",
      "D15",
      "D2",
      "D3",
      "D4",
      "D5",
      "D6",
      "D7",
      "D8",
      "D9",
      "E5V",
      "GND.1",
      "GND.2",
      "GND.3",
      "GND.4",
      "GND.5",
      "GND.6",
      "GND.7",
      "GND.8",
      "GND.9",
      "IOREF.1",
      "IOREF.2",
      "NRST.1",
      "NRST.2",
      "PA0",
      "PA1",
      "PA10",
      "PA11",
      "PA12",
      "PA13",
      "PA14",
      "PA15",
      "PA2",
      "PA3",
      "PA4",
      "PA5",
      "PA6",
      "PA7",
      "PA8",
      "PA9",
      "PB0.1",
      "PB0.2",
      "PB1",
      "PB10",
      "PB11",
      "PB12.1",
      "PB12.2",
      "PB13",
      "PB14",
      "PB15",
      "PB2",
      "PB3",
      "PB4",
      "PB5",
      "PB6",
      "PB7",
      "PB8",
      "PB9",
      "PC13",
      "PC14",
      "PC15",
      "PC6",
      "PC7",
      "PD0",
      "PD1",
      "PD2",
      "PD2.2",
      "PD3",
      "PF0",
      "PF1",
      "PF3",
      "VDD",
      "VIN.1",
      "VIN.2"
    ],
    documented: true,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-st-nucleo-l031k6",
    pins: [
      "3V3",
      "5V",
      "A0",
      "A1",
      "A2",
      "A3",
      "A4",
      "A5",
      "A6",
      "A7",
      "D0",
      "D1",
      "D10",
      "D11",
      "D12",
      "D13",
      "D2",
      "D3",
      "D4",
      "D5",
      "D6",
      "D7",
      "D8",
      "D9",
      "GND.1",
      "GND.2",
      "REF",
      "RST.1",
      "RST.2",
      "VCP_RX",
      "VCP_TX",
      "VIN"
    ],
    documented: true,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-st-nucleo-l432kc",
    pins: [
      "3V3",
      "5V",
      "A0",
      "A1",
      "A2",
      "A3",
      "A4",
      "A5",
      "A6",
      "A7",
      "D0",
      "D1",
      "D10",
      "D11",
      "D12",
      "D13",
      "D2",
      "D3",
      "D4",
      "D5",
      "D6",
      "D7",
      "D8",
      "D9",
      "GND.1",
      "GND.2",
      "REF",
      "RST.1",
      "RST.2",
      "VCP_RX",
      "VCP_TX",
      "VIN"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-st7789",
    pins: [
      "BL",
      "CS",
      "DC",
      "GND",
      "RST",
      "SCL",
      "SDA",
      "VCC"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-stm32-blackpill",
    pins: [
      "3V3.1",
      "3V3.2",
      "5V.1",
      "5V.2",
      "A0",
      "A1",
      "A10",
      "A11",
      "A12",
      "A15",
      "A2",
      "A3",
      "A4",
      "A5",
      "A6",
      "A7",
      "A8",
      "A9",
      "B0",
      "B1",
      "B10",
      "B12",
      "B13",
      "B14",
      "B15",
      "B2",
      "B3",
      "B4",
      "B5",
      "B6",
      "B7",
      "B8",
      "B9",
      "C13",
      "C14",
      "C15",
      "GND.1",
      "GND.3",
      "led",
      "R",
      "VB"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-stm32-bluepill",
    pins: [
      "3V3.1",
      "3V3.2",
      "5V.1",
      "A0",
      "A1",
      "A10",
      "A11",
      "A12",
      "A15",
      "A2",
      "A3",
      "A4",
      "A5",
      "A6",
      "A7",
      "A8",
      "A9",
      "B0",
      "B1",
      "B10",
      "B11",
      "B12",
      "B13",
      "B14",
      "B15",
      "B3",
      "B4",
      "B5",
      "B6",
      "B7",
      "B8",
      "B9",
      "C13",
      "C14",
      "C15",
      "GND.1",
      "GND.2",
      "GND.3",
      "R",
      "VBAT"
    ],
    documented: true,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-tt-block-bidirectional-io",
    pins: [
      "IN",
      "OE",
      "OUT",
      "UIO"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-tt-block-input-8",
    pins: [
      "EXTIN0",
      "EXTIN1",
      "EXTIN2",
      "EXTIN3",
      "EXTIN4",
      "EXTIN5",
      "EXTIN6",
      "EXTIN7",
      "IN0",
      "IN1",
      "IN2",
      "IN3",
      "IN4",
      "IN5",
      "IN6",
      "IN7"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-tt-block-input",
    pins: [
      "CLK",
      "EXTCLK",
      "EXTIN0",
      "EXTIN1",
      "EXTIN2",
      "EXTIN3",
      "EXTIN4",
      "EXTIN5",
      "EXTIN6",
      "EXTIN7",
      "EXTRST_N",
      "IN0",
      "IN1",
      "IN2",
      "IN3",
      "IN4",
      "IN5",
      "IN6",
      "IN7",
      "RST_N"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-tt-block-output",
    pins: [
      "EXTOUT0",
      "EXTOUT1",
      "EXTOUT2",
      "EXTOUT3",
      "EXTOUT4",
      "EXTOUT5",
      "EXTOUT6",
      "EXTOUT7",
      "OUT0",
      "OUT1",
      "OUT2",
      "OUT3",
      "OUT4",
      "OUT5",
      "OUT6",
      "OUT7"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-wemos-lolin32-lite",
    pins: [
      "3V",
      "BAT-",
      "BAT+",
      "EN",
      "GND",
      "GPIO0",
      "GPIO12",
      "GPIO13",
      "GPIO14",
      "GPIO15",
      "GPIO16",
      "GPIO17",
      "GPIO18",
      "GPIO19",
      "GPIO2",
      "GPIO22",
      "GPIO23",
      "GPIO25",
      "GPIO26",
      "GPIO27",
      "GPIO32",
      "GPIO33",
      "GPIO34",
      "GPIO35",
      "GPIO4",
      "GPIO5",
      "RX",
      "TX",
      "VN",
      "VP"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-wemos-s2-mini",
    pins: [
      "1",
      "2",
      "3",
      "3V3",
      "4",
      "5",
      "6",
      "7(SCK)",
      "8",
      "9(MISO)",
      "10",
      "11(MOSI)",
      "12",
      "13",
      "14",
      "15",
      "16",
      "17",
      "18",
      "21",
      "33(SDA)",
      "34",
      "35(SCL)",
      "36",
      "37",
      "38",
      "39",
      "40",
      "EN",
      "GND.1",
      "GND.2",
      "VBUS"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-xiao-esp32-c3",
    pins: [
      "3V3",
      "5V",
      "D0",
      "D1",
      "D10",
      "D2",
      "D3",
      "D4",
      "D5",
      "D6",
      "D7",
      "D8",
      "D9",
      "GND"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-xiao-esp32-c6",
    pins: [
      "3V3",
      "5V",
      "$gpio15",
      "D0",
      "D1",
      "D10",
      "D2",
      "D3",
      "D4",
      "D5",
      "D6",
      "D7",
      "D8",
      "D9",
      "GND"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "board-xiao-esp32-s3",
    pins: [
      "3V3",
      "5V",
      "$gpio21",
      "D0",
      "D1",
      "D10",
      "D2",
      "D3",
      "D4",
      "D5",
      "D6",
      "D7",
      "D8",
      "D9",
      "GND"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "wokwi-74hc165",
    pins: [
      "PL",
      "CP",
      "D4",
      "D5",
      "D6",
      "D7",
      "Q7_N",
      "GND",
      "Q7",
      "DS",
      "D0",
      "D1",
      "D2",
      "D3",
      "CE",
      "VCC"
    ],
    documented: true,
    category: "logic"
  },
  {
    type: "wokwi-74hc595",
    pins: [
      "Q1",
      "Q2",
      "Q3",
      "Q4",
      "Q5",
      "Q6",
      "Q7",
      "GND",
      "Q7S",
      "MR",
      "SHCP",
      "STCP",
      "OE",
      "DS",
      "Q0",
      "VCC"
    ],
    documented: true,
    category: "logic"
  },
  {
    type: "wokwi-7segment",
    pins: [
      "A",
      "B",
      "C",
      "D",
      "E",
      "F",
      "G",
      "DP",
      "DIG1",
      "DIG2",
      "DIG3",
      "DIG4",
      "COM",
      "COM.1",
      "COM.2",
      "CLN"
    ],
    attrs: [
      {
        name: "color",
        type: "string"
      },
      {
        name: "colon",
        type: "string"
      },
      {
        name: "common",
        type: "string",
        validValues: [
          "anode",
          "cathode"
        ]
      },
      {
        name: "digits",
        type: "string"
      }
    ],
    documented: true,
    category: "displays"
  },
  {
    type: "wokwi-a4988",
    pins: [
      "ENABLE",
      "MS1",
      "MS2",
      "MS3",
      "RESET",
      "SLEEP",
      "STEP",
      "DIR",
      "GND",
      "GND.1",
      "GND.2",
      "VDD",
      "1B",
      "1A",
      "2A",
      "2B",
      "VMOT"
    ],
    documented: true,
    category: "motors"
  },
  {
    type: "wokwi-analog-joystick",
    pins: [
      "VCC",
      "VERT",
      "HORZ",
      "SEL",
      "GND"
    ],
    attrs: [
      {
        name: "bounce",
        type: "string"
      }
    ],
    documented: true,
    category: "input"
  },
  {
    type: "wokwi-apa102-matrix",
    pins: [
      "DI",
      "CI",
      "VCC",
      "GND",
      "DO",
      "CO"
    ],
    attrs: [
      {
        name: "rows",
        type: "number"
      },
      {
        name: "cols",
        type: "number"
      },
      {
        name: "matrixLayout",
        type: "string"
      },
      {
        name: "matrixBrightness",
        type: "number"
      }
    ],
    documented: false,
    category: "leds"
  },
  {
    type: "wokwi-arduino-mega",
    pins: [
      "0",
      "1",
      "2",
      "3",
      "4",
      "5",
      "6",
      "7",
      "8",
      "9",
      "10",
      "11",
      "12",
      "13",
      "14",
      "15",
      "16",
      "17",
      "18",
      "19",
      "20",
      "21",
      "22",
      "23",
      "24",
      "25",
      "26",
      "27",
      "28",
      "29",
      "30",
      "31",
      "32",
      "33",
      "34",
      "35",
      "36",
      "37",
      "38",
      "39",
      "40",
      "41",
      "42",
      "43",
      "44",
      "45",
      "46",
      "47",
      "48",
      "49",
      "50",
      "51",
      "52",
      "53",
      "GND",
      "GND.1",
      "GND.2",
      "GND.3",
      "GND.4",
      "GND.5",
      "5V",
      "5V.1",
      "5V.2",
      "3.3V",
      "VIN",
      "IOREF",
      "RESET",
      "SCL",
      "SDA",
      "A0",
      "A1",
      "A2",
      "A3",
      "A4",
      "A5",
      "A6",
      "A7",
      "A8",
      "A9",
      "A10",
      "A11",
      "A12",
      "A13",
      "A14",
      "A15",
      "AREF"
    ],
    documented: true,
    isBoard: true,
    category: "boards"
  },
  {
    type: "wokwi-arduino-nano",
    pins: [
      "0",
      "1",
      "2",
      "3",
      "4",
      "5",
      "6",
      "7",
      "8",
      "9",
      "10",
      "11",
      "12",
      "13",
      "GND",
      "GND.1",
      "GND.2",
      "GND.3",
      "5V",
      "5V.2",
      "3.3V",
      "VIN",
      "RESET",
      "RESET.2",
      "RESET.3",
      "A0",
      "A1",
      "A2",
      "A3",
      "A4",
      "A5",
      "A6",
      "A7",
      "AREF",
      "11.2",
      "12.2",
      "13.2"
    ],
    documented: true,
    isBoard: true,
    category: "boards"
  },
  {
    type: "wokwi-arduino-uno",
    pins: [
      "0",
      "1",
      "2",
      "3",
      "4",
      "5",
      "6",
      "7",
      "8",
      "9",
      "10",
      "11",
      "12",
      "13",
      "GND",
      "GND.1",
      "GND.2",
      "GND.3",
      "5V",
      "3.3V",
      "VIN",
      "IOREF",
      "RESET",
      "A0",
      "A1",
      "A2",
      "A3",
      "A4",
      "A4.2",
      "A5",
      "A5.2",
      "AREF"
    ],
    documented: true,
    isBoard: true,
    category: "boards"
  },
  {
    type: "wokwi-attiny85",
    pins: [
      "PB0",
      "PB1",
      "PB2",
      "PB3",
      "PB4",
      "PB5",
      "GND",
      "VCC",
      "RST"
    ],
    documented: true,
    isBoard: true,
    category: "boards"
  },
  {
    type: "wokwi-biaxial-stepper",
    pins: [
      "A1-",
      "A1+",
      "B1+",
      "B1-",
      "A2-",
      "A2+",
      "B2+",
      "B2-"
    ],
    attrs: [
      {
        name: "innerHand",
        type: "string"
      },
      {
        name: "outerHand",
        type: "string"
      }
    ],
    documented: true,
    category: "motors"
  },
  {
    type: "wokwi-breadboard-half",
    pins: [],
    attrs: [],
    documented: true,
    category: "wiring"
  },
  {
    type: "wokwi-breadboard-mini",
    pins: [],
    attrs: [],
    documented: true,
    category: "wiring"
  },
  {
    type: "wokwi-breadboard",
    pins: [],
    attrs: [],
    documented: true,
    category: "wiring"
  },
  {
    type: "wokwi-buzzer",
    pins: [
      "1",
      "2"
    ],
    attrs: [
      {
        name: "volume",
        type: "number"
      },
      {
        name: "mode",
        type: "string",
        validValues: [
          "smooth",
          "accurate"
        ]
      }
    ],
    documented: true,
    category: "passive"
  },
  {
    type: "wokwi-clock-generator",
    pins: [
      "CLK",
      "GND"
    ],
    attrs: [
      {
        name: "frequency",
        type: "number"
      }
    ],
    documented: false,
    category: "timing"
  },
  {
    type: "wokwi-dht22",
    pins: [
      "VCC",
      "SDA",
      "NC",
      "GND"
    ],
    attrs: [
      {
        name: "temperature",
        type: "number"
      },
      {
        name: "humidity",
        type: "number"
      }
    ],
    documented: true,
    category: "sensors"
  },
  {
    type: "wokwi-dip-switch-8",
    pins: [
      "1a",
      "1b",
      "2a",
      "2b",
      "3a",
      "3b",
      "4a",
      "4b",
      "5a",
      "5b",
      "6a",
      "6b",
      "7a",
      "7b",
      "8a",
      "8b"
    ],
    documented: true,
    category: "input"
  },
  {
    type: "wokwi-ds1307",
    pins: [
      "GND",
      "5V",
      "SDA",
      "SCL",
      "SQW"
    ],
    attrs: [
      {
        name: "initTime",
        type: "string"
      }
    ],
    documented: true,
    category: "timing"
  },
  {
    type: "wokwi-ds18b20",
    pins: [
      "VCC",
      "DQ",
      "GND"
    ],
    attrs: [
      {
        name: "temperature",
        type: "number"
      },
      {
        name: "familyCode",
        type: "string"
      },
      {
        name: "deviceID",
        type: "string"
      }
    ],
    documented: false,
    category: "sensors"
  },
  {
    type: "wokwi-esp32-devkit-v1",
    pins: [
      "VIN",
      "GND.1",
      "GND.2",
      "D2",
      "D4",
      "D5",
      "D12",
      "D13",
      "D14",
      "D15",
      "D18",
      "D19",
      "D21",
      "D22",
      "D23",
      "D25",
      "D26",
      "D27",
      "D32",
      "D33",
      "D34",
      "D35",
      "VN",
      "VP",
      "EN",
      "TX0",
      "TX2",
      "RX0",
      "RX2",
      "3V3"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "wokwi-flip-flop-d",
    pins: [
      "D",
      "CLK",
      "Q",
      "NOTQ",
      "S",
      "R"
    ],
    documented: false,
    category: "logic"
  },
  {
    type: "wokwi-flip-flop-dr",
    pins: [
      "D",
      "CLK",
      "Q",
      "NOTQ",
      "S",
      "R"
    ],
    documented: false,
    category: "logic"
  },
  {
    type: "wokwi-flip-flop-dsr",
    pins: [
      "D",
      "CLK",
      "Q",
      "NOTQ",
      "S",
      "R"
    ],
    documented: false,
    category: "logic"
  },
  {
    type: "wokwi-flip-flop-sr",
    pins: [
      "S",
      "CLK",
      "R",
      "Q",
      "NOTQ"
    ],
    documented: false,
    category: "logic"
  },
  {
    type: "wokwi-franzininho",
    pins: [
      "GND.1",
      "VCC.1",
      "PB4",
      "PB5",
      "PB3",
      "PB2",
      "PB1",
      "PB0",
      "VIN",
      "GND.2",
      "VCC.2"
    ],
    documented: true,
    isBoard: true,
    category: "boards"
  },
  {
    type: "wokwi-gas-sensor",
    pins: [
      "VCC",
      "GND",
      "DOUT",
      "AOUT"
    ],
    attrs: [
      {
        name: "ppm",
        type: "number"
      },
      {
        name: "threshold",
        type: "number"
      }
    ],
    documented: true,
    category: "sensors"
  },
  {
    type: "wokwi-gate-and-2",
    pins: [
      "A",
      "B",
      "OUT"
    ],
    documented: false,
    category: "logic"
  },
  {
    type: "wokwi-gate-buffer",
    pins: [
      "IN",
      "OUT"
    ],
    documented: false,
    category: "logic"
  },
  {
    type: "wokwi-gate-nand-2",
    pins: [
      "A",
      "B",
      "OUT"
    ],
    documented: false,
    category: "logic"
  },
  {
    type: "wokwi-gate-nor-2",
    pins: [
      "A",
      "B",
      "OUT"
    ],
    documented: false,
    category: "logic"
  },
  {
    type: "wokwi-gate-not",
    pins: [
      "IN",
      "OUT"
    ],
    documented: false,
    category: "logic"
  },
  {
    type: "wokwi-gate-or-2",
    pins: [
      "A",
      "B",
      "OUT"
    ],
    documented: false,
    category: "logic"
  },
  {
    type: "wokwi-gate-xnor-2",
    pins: [
      "A",
      "B",
      "OUT"
    ],
    documented: false,
    category: "logic"
  },
  {
    type: "wokwi-gate-xor-2",
    pins: [
      "A",
      "B",
      "OUT"
    ],
    documented: false,
    category: "logic"
  },
  {
    type: "wokwi-gnd",
    pins: [
      "GND"
    ],
    documented: false,
    category: "power"
  },
  {
    type: "wokwi-hc-sr04",
    pins: [
      "VCC",
      "TRIG",
      "ECHO",
      "GND"
    ],
    attrs: [
      {
        name: "distance",
        type: "number"
      }
    ],
    documented: true,
    category: "sensors"
  },
  {
    type: "wokwi-hub75-matrix",
    pins: [
      "R1",
      "G1",
      "B1",
      "R2",
      "G2",
      "B2",
      "A",
      "B",
      "C",
      "D",
      "E",
      "CLK",
      "LAT",
      "OE",
      "GND"
    ],
    attrs: [
      {
        name: "rows",
        type: "number"
      },
      {
        name: "cols",
        type: "number"
      }
    ],
    documented: false,
    category: "displays"
  },
  {
    type: "wokwi-hx711",
    pins: [
      "GND",
      "DT",
      "SCK",
      "VCC"
    ],
    attrs: [
      {
        name: "type",
        type: "string",
        validValues: [
          "50kg",
          "5kg",
          "gauge"
        ]
      },
      {
        name: "weight",
        type: "number"
      }
    ],
    documented: true,
    category: "sensors"
  },
  {
    type: "wokwi-il9163",
    pins: [
      "D/C",
      "CS",
      "SDA",
      "SCL",
      "RST",
      "LED",
      "VCC",
      "GND"
    ],
    documented: false,
    category: "displays"
  },
  {
    type: "wokwi-ili9341",
    pins: [
      "D/C",
      "CS",
      "SCK",
      "MOSI",
      "MISO",
      "RST",
      "LED",
      "VCC",
      "GND"
    ],
    attrs: [
      {
        name: "flipHorizontal",
        type: "boolean"
      },
      {
        name: "flipVertical",
        type: "boolean"
      },
      {
        name: "swapXY",
        type: "boolean"
      }
    ],
    documented: true,
    category: "displays"
  },
  {
    type: "wokwi-ir-receiver",
    pins: [
      "VCC",
      "DAT",
      "GND"
    ],
    documented: true,
    category: "communication"
  },
  {
    type: "wokwi-ir-remote",
    pins: [],
    attrs: [
      {
        name: "key",
        type: "string"
      }
    ],
    documented: true,
    category: "communication"
  },
  {
    type: "wokwi-ks2e-m-dc5",
    pins: [
      "COIL1",
      "COIL2",
      "P1",
      "NO1",
      "NC1",
      "P2",
      "NO2",
      "NC2"
    ],
    attrs: [
      {
        name: "bounce",
        type: "string"
      }
    ],
    documented: true,
    category: "motors"
  },
  {
    type: "wokwi-ky-040",
    pins: [
      "CLK",
      "DT",
      "SW",
      "VCC",
      "GND"
    ],
    documented: true,
    category: "input"
  },
  {
    type: "wokwi-lcd1602",
    pins: [
      "A",
      "K",
      "V0",
      "RS",
      "RW",
      "E",
      "D0",
      "D1",
      "D2",
      "D3",
      "D4",
      "D5",
      "D6",
      "D7",
      "VSS",
      "VDD",
      "GND",
      "VCC",
      "SCL",
      "SDA"
    ],
    attrs: [
      {
        name: "i2cAddress",
        type: "string"
      },
      {
        name: "i2c-address",
        type: "string"
      },
      {
        name: "pins",
        type: "string",
        validValues: [
          "full",
          "i2c"
        ]
      },
      {
        name: "variant",
        type: "string"
      },
      {
        name: "color",
        type: "string"
      },
      {
        name: "background",
        type: "string"
      }
    ],
    documented: true,
    category: "displays"
  },
  {
    type: "wokwi-lcd2004",
    pins: [
      "A",
      "K",
      "V0",
      "RS",
      "RW",
      "E",
      "D0",
      "D1",
      "D2",
      "D3",
      "D4",
      "D5",
      "D6",
      "D7",
      "VSS",
      "VDD",
      "GND",
      "VCC",
      "SCL",
      "SDA"
    ],
    attrs: [
      {
        name: "i2cAddress",
        type: "string"
      },
      {
        name: "i2c-address",
        type: "string"
      },
      {
        name: "pins",
        type: "string",
        validValues: [
          "full",
          "i2c"
        ]
      },
      {
        name: "variant",
        type: "string"
      },
      {
        name: "color",
        type: "string"
      },
      {
        name: "background",
        type: "string"
      }
    ],
    documented: true,
    category: "displays"
  },
  {
    type: "wokwi-led-bar-graph",
    pins: [
      "A1",
      "A2",
      "A3",
      "A4",
      "A5",
      "A6",
      "A7",
      "A8",
      "A9",
      "A10",
      "C1",
      "C2",
      "C3",
      "C4",
      "C5",
      "C6",
      "C7",
      "C8",
      "C9",
      "C10"
    ],
    attrs: [
      {
        name: "color",
        type: "string"
      }
    ],
    documented: true,
    category: "leds"
  },
  {
    type: "wokwi-led-matrix",
    pins: [
      "DIN",
      "VDD",
      "VSS",
      "DOUT"
    ],
    attrs: [
      {
        name: "rows",
        type: "number"
      },
      {
        name: "cols",
        type: "number"
      },
      {
        name: "layout",
        type: "string"
      },
      {
        name: "brightness",
        type: "number"
      },
      {
        name: "pixelShape",
        type: "string"
      },
      {
        name: "pixelSize",
        type: "string"
      }
    ],
    documented: true,
    category: "leds"
  },
  {
    type: "wokwi-led-ring",
    pins: [
      "GND",
      "VCC",
      "DIN",
      "DOUT"
    ],
    attrs: [
      {
        name: "pixels",
        type: "number"
      }
    ],
    documented: true,
    category: "leds"
  },
  {
    type: "wokwi-led-strip",
    pins: [
      "VDD",
      "DIN",
      "VSS",
      "VDD.2",
      "DOUT",
      "VSS.2"
    ],
    attrs: [
      {
        name: "pixels",
        type: "number"
      },
      {
        name: "pixelShape",
        type: "string"
      },
      {
        name: "pixelSize",
        type: "string"
      }
    ],
    documented: true,
    category: "leds"
  },
  {
    type: "wokwi-led",
    pins: [
      "A",
      "C"
    ],
    attrs: [
      {
        name: "color",
        type: "string",
        validValues: [
          "red",
          "green",
          "blue",
          "yellow",
          "orange",
          "white",
          "purple",
          "cyan"
        ]
      },
      {
        name: "lightColor",
        type: "string"
      },
      {
        name: "label",
        type: "string"
      },
      {
        name: "gamma",
        type: "number"
      },
      {
        name: "flip",
        type: "string"
      },
      {
        name: "fps",
        type: "number"
      }
    ],
    documented: true,
    category: "leds"
  },
  {
    type: "wokwi-logic-analyzer",
    pins: [
      "D0",
      "D1",
      "D2",
      "D3",
      "D4",
      "D5",
      "D6",
      "D7",
      "GND"
    ],
    attrs: [
      {
        name: "bufferSize",
        type: "number"
      },
      {
        name: "filename",
        type: "string"
      },
      {
        name: "triggerPin",
        type: "string"
      },
      {
        name: "triggerMode",
        type: "string"
      },
      {
        name: "triggerLevel",
        type: "string"
      }
    ],
    documented: true,
    category: "communication"
  },
  {
    type: "wokwi-logo",
    pins: [],
    attrs: [],
    documented: false,
    category: "misc"
  },
  {
    type: "wokwi-max7219-matrix",
    pins: [
      "DIN",
      "DOUT",
      "CS",
      "CS.2",
      "GND",
      "GND.2",
      "V+",
      "V+.2",
      "CLK",
      "CLK.2"
    ],
    attrs: [
      {
        name: "chain",
        type: "number"
      },
      {
        name: "layout",
        type: "string",
        validValues: [
          "parola",
          "fc16"
        ]
      },
      {
        name: "color",
        type: "string"
      }
    ],
    documented: true,
    category: "displays"
  },
  {
    type: "wokwi-membrane-keypad",
    pins: [
      "R1",
      "R2",
      "R3",
      "R4",
      "C1",
      "C2",
      "C3",
      "C4"
    ],
    attrs: [
      {
        name: "columns",
        type: "string",
        validValues: [
          "3",
          "4"
        ]
      },
      {
        name: "keys",
        type: "string"
      }
    ],
    documented: true,
    category: "input"
  },
  {
    type: "wokwi-microphone",
    pins: [
      "1",
      "2"
    ],
    documented: false,
    category: "sensors"
  },
  {
    type: "wokwi-microsd-card",
    pins: [
      "CS",
      "SCK",
      "DI",
      "DO",
      "CD",
      "GND",
      "VCC"
    ],
    documented: true,
    category: "communication"
  },
  {
    type: "wokwi-mpu6050",
    pins: [
      "INT",
      "AD0",
      "XCL",
      "XDA",
      "SDA",
      "SCL",
      "GND",
      "VCC"
    ],
    attrs: [
      {
        name: "accelX",
        type: "number"
      },
      {
        name: "accelY",
        type: "number"
      },
      {
        name: "accelZ",
        type: "number"
      },
      {
        name: "rotationX",
        type: "number"
      },
      {
        name: "rotationY",
        type: "number"
      },
      {
        name: "rotationZ",
        type: "number"
      },
      {
        name: "temperature",
        type: "number"
      }
    ],
    documented: true,
    category: "sensors"
  },
  {
    type: "wokwi-mux-2",
    pins: [
      "A",
      "B",
      "SEL",
      "OUT"
    ],
    documented: false,
    category: "logic"
  },
  {
    type: "wokwi-neopixel-canvas",
    pins: [
      "DIN",
      "VDD",
      "VSS",
      "DOUT"
    ],
    attrs: [
      {
        name: "rows",
        type: "number"
      },
      {
        name: "cols",
        type: "number"
      },
      {
        name: "matrixLayout",
        type: "string"
      },
      {
        name: "matrixBrightness",
        type: "number"
      }
    ],
    documented: false,
    category: "leds"
  },
  {
    type: "wokwi-neopixel-matrix",
    pins: [
      "GND",
      "VCC",
      "DIN",
      "DOUT"
    ],
    attrs: [
      {
        name: "rows",
        type: "number"
      },
      {
        name: "cols",
        type: "number"
      },
      {
        name: "matrixLayout",
        type: "string"
      },
      {
        name: "matrixBrightness",
        type: "number"
      }
    ],
    documented: false,
    category: "leds"
  },
  {
    type: "wokwi-neopixel-meter",
    pins: [
      "DIN"
    ],
    attrs: [
      {
        name: "pixels",
        type: "number"
      }
    ],
    documented: false,
    category: "leds"
  },
  {
    type: "wokwi-neopixel-serial",
    pins: [
      "DIN",
      "VDD",
      "VSS",
      "DOUT"
    ],
    attrs: [
      {
        name: "pixel",
        type: "string"
      },
      {
        name: "pixels",
        type: "number"
      }
    ],
    documented: false,
    category: "leds"
  },
  {
    type: "wokwi-neopixel",
    pins: [
      "DIN",
      "VDD",
      "VSS",
      "DOUT"
    ],
    attrs: [],
    documented: true,
    category: "leds"
  },
  {
    type: "wokwi-nlsf595",
    pins: [
      "QA",
      "QB",
      "QC",
      "QD",
      "QE",
      "QF",
      "QG",
      "QH",
      "GND",
      "SQH",
      "SCLR",
      "SCK",
      "RCK",
      "OE",
      "SI",
      "VCC"
    ],
    documented: true,
    category: "logic"
  },
  {
    type: "wokwi-nokia-5110-screen",
    pins: [
      "RST",
      "CE",
      "DC",
      "DIN",
      "CLK",
      "BL",
      "VCC",
      "GND"
    ],
    documented: true,
    category: "displays"
  },
  {
    type: "wokwi-ntc-temperature-sensor",
    pins: [
      "VCC",
      "OUT",
      "GND"
    ],
    attrs: [
      {
        name: "temperature",
        type: "number"
      },
      {
        name: "beta",
        type: "number"
      }
    ],
    documented: true,
    category: "sensors"
  },
  {
    type: "wokwi-photoresistor-sensor",
    pins: [
      "VCC",
      "GND",
      "DO",
      "AO"
    ],
    attrs: [
      {
        name: "lux",
        type: "number"
      },
      {
        name: "threshold",
        type: "number"
      },
      {
        name: "rl10",
        type: "number"
      },
      {
        name: "gamma",
        type: "number"
      }
    ],
    documented: true,
    category: "sensors"
  },
  {
    type: "wokwi-pi-pico",
    pins: [
      "GP0",
      "GP1",
      "GP2",
      "GP3",
      "GP4",
      "GP5",
      "GP6",
      "GP7",
      "GP8",
      "GP9",
      "GP10",
      "GP11",
      "GP12",
      "GP13",
      "GP14",
      "GP15",
      "GP16",
      "GP17",
      "GP18",
      "GP19",
      "GP20",
      "GP21",
      "GP22",
      "GP26",
      "GP27",
      "GP28",
      "GND.1",
      "GND.2",
      "GND.3",
      "GND.4",
      "GND.5",
      "GND.6",
      "GND.7",
      "GND.8",
      "VBUS",
      "VSYS",
      "3V3_EN",
      "3V3",
      "ADC_VREF",
      "RUN",
      "TP4",
      "TP5"
    ],
    documented: true,
    isBoard: true,
    category: "boards"
  },
  {
    type: "wokwi-pir-motion-sensor",
    pins: [
      "VCC",
      "OUT",
      "GND"
    ],
    attrs: [
      {
        name: "delayTime",
        type: "number"
      },
      {
        name: "inhibitTime",
        type: "number"
      },
      {
        name: "retrigger",
        type: "string",
        validValues: [
          "yes",
          "no"
        ]
      }
    ],
    documented: true,
    category: "sensors"
  },
  {
    type: "wokwi-potentiometer",
    pins: [
      "GND",
      "SIG",
      "VCC"
    ],
    attrs: [
      {
        name: "value",
        type: "number"
      }
    ],
    documented: true,
    category: "input"
  },
  {
    type: "wokwi-pushbutton-6mm",
    pins: [
      "1.l",
      "2.l",
      "1.r",
      "2.r"
    ],
    attrs: [
      {
        name: "color",
        type: "string"
      },
      {
        name: "bounce",
        type: "string"
      },
      {
        name: "key",
        type: "string"
      }
    ],
    documented: true,
    category: "input"
  },
  {
    type: "wokwi-pushbutton",
    pins: [
      "1.l",
      "2.l",
      "1.r",
      "2.r"
    ],
    attrs: [
      {
        name: "color",
        type: "string"
      },
      {
        name: "bounce",
        type: "string"
      },
      {
        name: "key",
        type: "string"
      },
      {
        name: "xray",
        type: "string"
      },
      {
        name: "label",
        type: "string"
      }
    ],
    documented: true,
    category: "input"
  },
  {
    type: "wokwi-relay-module",
    pins: [
      "IN",
      "NO",
      "NC",
      "COM",
      "VCC",
      "GND"
    ],
    attrs: [
      {
        name: "transistor",
        type: "string",
        validValues: [
          "npn",
          "pnp"
        ]
      }
    ],
    documented: true,
    category: "motors"
  },
  {
    type: "wokwi-resistor",
    pins: [
      "1",
      "2"
    ],
    attrs: [
      {
        name: "value",
        type: "string"
      }
    ],
    documented: true,
    category: "passive"
  },
  {
    type: "wokwi-rgb-led",
    pins: [
      "COM",
      "R",
      "G",
      "B"
    ],
    attrs: [
      {
        name: "common",
        type: "string",
        validValues: [
          "anode",
          "cathode"
        ]
      },
      {
        name: "fps",
        type: "number"
      }
    ],
    documented: true,
    category: "leds"
  },
  {
    type: "wokwi-rotary-dialer",
    pins: [
      "GND",
      "DIAL",
      "PULSE"
    ],
    documented: false,
    category: "input"
  },
  {
    type: "wokwi-servo",
    pins: [
      "GND",
      "V+",
      "PWM"
    ],
    attrs: [
      {
        name: "horn",
        type: "string",
        validValues: [
          "single",
          "double",
          "cross"
        ]
      },
      {
        name: "hornColor",
        type: "string"
      }
    ],
    documented: true,
    category: "motors"
  },
  {
    type: "wokwi-slide-potentiometer",
    pins: [
      "GND",
      "SIG",
      "VCC"
    ],
    attrs: [
      {
        name: "value",
        type: "number"
      },
      {
        name: "travelLength",
        type: "number"
      }
    ],
    documented: true,
    category: "input"
  },
  {
    type: "wokwi-slide-switch",
    pins: [
      "1",
      "2",
      "3"
    ],
    attrs: [
      {
        name: "bounce",
        type: "string"
      }
    ],
    documented: true,
    category: "input"
  },
  {
    type: "wokwi-splendida",
    pins: [
      "DIN",
      "VDD",
      "VSS",
      "DOUT"
    ],
    documented: false,
    category: "leds"
  },
  {
    type: "wokwi-ssd1306",
    pins: [
      "DATA",
      "CLK",
      "DC",
      "RST",
      "CS",
      "3V3",
      "GND",
      "VIN"
    ],
    attrs: [
      {
        name: "i2cAddress",
        type: "string"
      },
      {
        name: "i2c-address",
        type: "string"
      }
    ],
    documented: true,
    category: "displays"
  },
  {
    type: "wokwi-stepper-motor",
    pins: [
      "A-",
      "A+",
      "B+",
      "B-"
    ],
    attrs: [
      {
        name: "arrow",
        type: "string"
      },
      {
        name: "display",
        type: "string",
        validValues: [
          "angle",
          "steps"
        ]
      },
      {
        name: "gearRatio",
        type: "number"
      },
      {
        name: "size",
        type: "string"
      }
    ],
    documented: true,
    category: "motors"
  },
  {
    type: "wokwi-text",
    pins: [],
    attrs: [
      {
        name: "text",
        type: "string"
      },
      {
        name: "fontSize",
        type: "number"
      },
      {
        name: "fontFamily",
        type: "string"
      },
      {
        name: "color",
        type: "string"
      }
    ],
    documented: true,
    category: "misc"
  },
  {
    type: "wokwi-tinypico",
    pins: [
      "$APA_PWR",
      "$APA_CLK",
      "$APA_DATA",
      "GND",
      "3V3",
      "4",
      "5",
      "14",
      "15",
      "18",
      "19",
      "21",
      "22",
      "23",
      "25",
      "26",
      "27",
      "32",
      "33"
    ],
    documented: false,
    isBoard: true,
    category: "boards"
  },
  {
    type: "wokwi-tm1637-7segment",
    pins: [
      "CLK",
      "DIO",
      "GND",
      "VCC"
    ],
    attrs: [
      {
        name: "color",
        type: "string"
      }
    ],
    documented: true,
    category: "displays"
  },
  {
    type: "wokwi-tv",
    pins: [
      "IN",
      "SYNC",
      "GND"
    ],
    documented: true,
    category: "displays"
  },
  {
    type: "wokwi-vcc",
    pins: [
      "VCC"
    ],
    attrs: [
      {
        name: "voltage",
        type: "number"
      }
    ],
    documented: false,
    category: "power"
  }
];

// node_modules/@wokwi/diagram-lint/dist/registry/part-definitions.js
var partDefinitions = parts_default;

// node_modules/@wokwi/diagram-lint/dist/registry/part-registry.js
class PartRegistry {
  constructor() {
    this.parts = new Map;
    for (const part of partDefinitions) {
      this.parts.set(part.type, part);
    }
  }
  loadBoardsBundle(bundle) {
    let count = 0;
    for (const [boardId, entry] of Object.entries(bundle)) {
      const partType = `board-${boardId}`;
      const pins = Object.keys(entry.def.pins || {}).sort((a, b) => {
        const aNum = parseFloat(a);
        const bNum = parseFloat(b);
        const aIsNum = !isNaN(aNum);
        const bIsNum = !isNaN(bNum);
        if (aIsNum && bIsNum)
          return aNum - bNum;
        if (aIsNum)
          return -1;
        if (bIsNum)
          return 1;
        return a.localeCompare(b);
      });
      const existing = this.parts.get(partType);
      this.parts.set(partType, {
        type: partType,
        pins,
        documented: existing?.documented ?? false,
        isBoard: true,
        category: "boards"
      });
      count++;
    }
    return count;
  }
  has(type) {
    return this.parts.has(type);
  }
  isBoard(type) {
    return this.parts.get(type)?.isBoard ?? false;
  }
  isDocumented(type) {
    return this.parts.get(type)?.documented ?? false;
  }
  isValidPin(type, pin) {
    const part = this.parts.get(type);
    return part ? part.pins.includes(pin) : false;
  }
  getPins(type) {
    return this.parts.get(type)?.pins ?? [];
  }
  getAttributes(type) {
    return this.parts.get(type)?.attrs ?? [];
  }
  isCustomChip(type) {
    return type.startsWith("chip-");
  }
  isCustomBoard(type) {
    return type.startsWith("board-") && !this.parts.has(type);
  }
}

// node_modules/@wokwi/diagram-lint/dist/rules/rule.js
function createIssue(rule, message, options) {
  return {
    rule: rule.id,
    severity: options?.severity ?? rule.defaultSeverity,
    message,
    partId: options?.partId,
    connectionIndex: options?.connectionIndex,
    context: options?.context
  };
}
// node_modules/@wokwi/diagram-lint/dist/rules/duplicate-id.js
var duplicateIdRule = {
  id: "duplicate-id",
  name: "Duplicate Part ID",
  description: "Checks for parts with duplicate IDs",
  defaultSeverity: "error",
  check(ctx) {
    const issues = [];
    const seenIds = new Map;
    for (let i = 0;i < ctx.diagram.parts.length; i++) {
      const part = ctx.diagram.parts[i];
      const existingIndex = seenIds.get(part.id);
      if (existingIndex !== undefined) {
        issues.push(createIssue(this, `Duplicate part ID "${part.id}" (first occurrence at index ${existingIndex})`, {
          partId: part.id,
          context: { firstIndex: existingIndex, secondIndex: i }
        }));
      } else {
        seenIds.set(part.id, i);
      }
    }
    return issues;
  }
};
// node_modules/@wokwi/diagram-lint/dist/rules/invalid-attribute.js
var invalidAttributeRule = {
  id: "invalid-attribute",
  name: "Invalid Attribute",
  description: "Checks for unknown or invalid attribute names and values",
  defaultSeverity: "warning",
  check(ctx) {
    const issues = [];
    for (const part of ctx.diagram.parts) {
      if (!part.attrs)
        continue;
      if (!ctx.registry.has(part.type) || ctx.registry.isCustomChip(part.type)) {
        continue;
      }
      const knownAttrs = ctx.registry.getAttributes(part.type);
      if (knownAttrs.length === 0)
        continue;
      for (const [attrName, attrValue] of Object.entries(part.attrs)) {
        const attrDef = knownAttrs.find((a) => a.name === attrName);
        if (!attrDef) {
          issues.push(createIssue(this, `Unknown attribute "${attrName}" for part "${part.id}" (type: ${part.type})`, {
            partId: part.id,
            context: {
              attrName,
              attrValue,
              partType: part.type,
              knownAttrs: knownAttrs.map((a) => a.name)
            }
          }));
        } else if (attrDef.validValues && !attrDef.validValues.includes(attrValue)) {
          issues.push(createIssue(this, `Invalid value "${attrValue}" for attribute "${attrName}" on part "${part.id}". Valid values: ${attrDef.validValues.join(", ")}`, {
            partId: part.id,
            context: {
              attrName,
              attrValue,
              validValues: attrDef.validValues
            }
          }));
        }
      }
    }
    return issues;
  }
};
// node_modules/@wokwi/diagram-lint/dist/utils/connection-parser.js
function parseEndpoint(endpoint) {
  const colonIndex = endpoint.indexOf(":");
  if (colonIndex === -1) {
    return { partId: endpoint, pin: "" };
  }
  return {
    partId: endpoint.substring(0, colonIndex),
    pin: endpoint.substring(colonIndex + 1)
  };
}

// node_modules/@wokwi/diagram-lint/dist/rules/invalid-pin.js
function isBreadboard(type) {
  return type.startsWith("wokwi-breadboard");
}
function isValidBreadboardPin(pin) {
  const rowPinPattern = /^([1-9]|[1-5][0-9]|6[0-3])[tb]\.[a-j]$/;
  const powerRailPattern = /^[tb][pn]\.([1-9]|[1-4][0-9]|50)$/;
  return rowPinPattern.test(pin) || powerRailPattern.test(pin);
}
var invalidPinRule = {
  id: "invalid-pin",
  name: "Invalid Pin",
  description: "Checks for connections using non-existent pins",
  defaultSeverity: "error",
  check(ctx) {
    const issues = [];
    for (let i = 0;i < ctx.diagram.connections.length; i++) {
      const [source, target] = ctx.diagram.connections[i];
      const { partId: sourcePartId, pin: sourcePin } = parseEndpoint(source);
      const { partId: targetPartId, pin: targetPin } = parseEndpoint(target);
      const sourcePart = ctx.diagram.parts.find((p) => p.id === sourcePartId);
      const targetPart = ctx.diagram.parts.find((p) => p.id === targetPartId);
      if (sourcePart && sourcePin) {
        if (!ctx.registry.isCustomChip(sourcePart.type)) {
          if (isBreadboard(sourcePart.type)) {
            if (!isValidBreadboardPin(sourcePin)) {
              issues.push(createIssue(this, `Invalid breadboard pin "${sourcePin}" for part "${sourcePartId}". Expected format: row (e.g., "5t.a") or power rail (e.g., "tp.1")`, {
                connectionIndex: i,
                partId: sourcePartId,
                context: { pin: sourcePin, partType: sourcePart.type }
              }));
            }
          } else if (ctx.registry.has(sourcePart.type) && !ctx.registry.isValidPin(sourcePart.type, sourcePin)) {
            const validPins = ctx.registry.getPins(sourcePart.type);
            issues.push(createIssue(this, `Invalid pin "${sourcePin}" for part "${sourcePartId}" (type: ${sourcePart.type}). Valid pins: ${validPins.join(", ") || "none"}`, {
              connectionIndex: i,
              partId: sourcePartId,
              context: { pin: sourcePin, partType: sourcePart.type, validPins }
            }));
          }
        }
      }
      if (targetPart && targetPin) {
        if (!ctx.registry.isCustomChip(targetPart.type)) {
          if (isBreadboard(targetPart.type)) {
            if (!isValidBreadboardPin(targetPin)) {
              issues.push(createIssue(this, `Invalid breadboard pin "${targetPin}" for part "${targetPartId}". Expected format: row (e.g., "5t.a") or power rail (e.g., "tp.1")`, {
                connectionIndex: i,
                partId: targetPartId,
                context: { pin: targetPin, partType: targetPart.type }
              }));
            }
          } else if (ctx.registry.has(targetPart.type) && !ctx.registry.isValidPin(targetPart.type, targetPin)) {
            const validPins = ctx.registry.getPins(targetPart.type);
            issues.push(createIssue(this, `Invalid pin "${targetPin}" for part "${targetPartId}" (type: ${targetPart.type}). Valid pins: ${validPins.join(", ") || "none"}`, {
              connectionIndex: i,
              partId: targetPartId,
              context: { pin: targetPin, partType: targetPart.type, validPins }
            }));
          }
        }
      }
    }
    return issues;
  }
};
// node_modules/@wokwi/diagram-lint/dist/rules/misplaced-coords.js
var COORD_ATTRS = ["top", "left", "rotate"];
var misplacedCoordsRule = {
  id: "misplaced-coords",
  name: "Misplaced Coordinates",
  description: 'Checks for "top", "left", or "rotate" in attrs instead of at the part level',
  defaultSeverity: "warning",
  check(ctx) {
    const issues = [];
    for (const part of ctx.diagram.parts) {
      if (!part.attrs)
        continue;
      for (const coordAttr of COORD_ATTRS) {
        if (coordAttr in part.attrs) {
          issues.push(createIssue(this, `"${coordAttr}" should be a property of the part, not in "attrs". Move it outside of attrs.`, {
            partId: part.id,
            context: { attr: coordAttr, value: part.attrs[coordAttr] }
          }));
        }
      }
    }
    return issues;
  }
};
// node_modules/@wokwi/diagram-lint/dist/rules/missing-component.js
var missingComponentRule = {
  id: "missing-component",
  name: "Missing Component",
  description: "Checks for connections referencing parts that do not exist",
  defaultSeverity: "error",
  check(ctx) {
    const issues = [];
    const partIds = new Set(ctx.diagram.parts.map((p) => p.id));
    partIds.add("$serialMonitor");
    for (let i = 0;i < ctx.diagram.connections.length; i++) {
      const [source, target] = ctx.diagram.connections[i];
      const sourcePartId = parseEndpoint(source).partId;
      const targetPartId = parseEndpoint(target).partId;
      if (!partIds.has(sourcePartId)) {
        issues.push(createIssue(this, `Connection references non-existent part "${sourcePartId}"`, {
          connectionIndex: i,
          context: { missingPartId: sourcePartId, position: "source" }
        }));
      }
      if (!partIds.has(targetPartId)) {
        issues.push(createIssue(this, `Connection references non-existent part "${targetPartId}"`, {
          connectionIndex: i,
          context: { missingPartId: targetPartId, position: "target" }
        }));
      }
    }
    return issues;
  }
};
// node_modules/@wokwi/diagram-lint/dist/rules/redundant-parts.js
var EXCLUDED_TYPES = [
  "wokwi-text",
  "wokwi-logo",
  "wokwi-ir-remote"
];
var redundantPartsRule = {
  id: "redundant-parts",
  name: "Redundant Parts",
  description: "Checks for parts that have no connections (excluding boards)",
  defaultSeverity: "warning",
  check(ctx) {
    const issues = [];
    const connectedPartIds = new Set;
    for (const [source, target] of ctx.diagram.connections) {
      connectedPartIds.add(parseEndpoint(source).partId);
      connectedPartIds.add(parseEndpoint(target).partId);
    }
    for (const part of ctx.diagram.parts) {
      if (ctx.registry.isBoard(part.type)) {
        continue;
      }
      if (EXCLUDED_TYPES.includes(part.type)) {
        continue;
      }
      if (ctx.registry.isCustomChip(part.type)) {
        continue;
      }
      if (!connectedPartIds.has(part.id)) {
        issues.push(createIssue(this, `Part "${part.id}" (type: ${part.type}) has no connections`, {
          partId: part.id,
          context: { partType: part.type }
        }));
      }
    }
    return issues;
  }
};
// node_modules/@wokwi/diagram-lint/dist/rules/unknown-part-type.js
var unknownPartTypeRule = {
  id: "unknown-part-type",
  name: "Unknown Part Type",
  description: "Checks for parts with unrecognized types",
  defaultSeverity: "error",
  check(ctx) {
    const issues = [];
    for (const part of ctx.diagram.parts) {
      if (ctx.registry.isCustomChip(part.type) || ctx.registry.isCustomBoard(part.type)) {
        continue;
      }
      if (!ctx.registry.has(part.type)) {
        issues.push(createIssue(this, `Unknown part type "${part.type}" for part "${part.id}"`, {
          partId: part.id,
          context: { partType: part.type }
        }));
      }
    }
    return issues;
  }
};
// node_modules/@wokwi/diagram-lint/dist/rules/unsupported-part.js
var unsupportedPartRule = {
  id: "unsupported-part",
  name: "Unsupported Part",
  description: "Warns about parts that are not in the official documentation",
  defaultSeverity: "info",
  check(ctx) {
    const issues = [];
    for (const part of ctx.diagram.parts) {
      if (!ctx.registry.has(part.type)) {
        continue;
      }
      if (ctx.registry.isCustomChip(part.type) || ctx.registry.isCustomBoard(part.type)) {
        continue;
      }
      if (!ctx.registry.isDocumented(part.type)) {
        issues.push(createIssue(this, `Part "${part.id}" uses undocumented type "${part.type}". This part may change or be removed in future versions.`, {
          partId: part.id,
          context: { partType: part.type }
        }));
      }
    }
    return issues;
  }
};
// node_modules/@wokwi/diagram-lint/dist/rules/wrong-coord-names.js
var wrongCoordNamesRule = {
  id: "wrong-coord-names",
  name: "Wrong Coordinate Names",
  description: 'Checks for "x" or "y" instead of "left" or "top"',
  defaultSeverity: "error",
  check(ctx) {
    const issues = [];
    for (const part of ctx.diagram.parts) {
      const partAny = part;
      if ("x" in partAny) {
        issues.push(createIssue(this, `Part "${part.id}" uses "x" instead of "left" for horizontal position`, {
          partId: part.id,
          context: { wrongProp: "x", correctProp: "left", value: partAny.x }
        }));
      }
      if ("y" in partAny) {
        issues.push(createIssue(this, `Part "${part.id}" uses "y" instead of "top" for vertical position`, {
          partId: part.id,
          context: { wrongProp: "y", correctProp: "top", value: partAny.y }
        }));
      }
      if (part.attrs) {
        if ("x" in part.attrs) {
          issues.push(createIssue(this, `Part "${part.id}" has "x" in attrs instead of "left" at part level`, {
            partId: part.id,
            context: { wrongProp: "x", correctProp: "left", inAttrs: true }
          }));
        }
        if ("y" in part.attrs) {
          issues.push(createIssue(this, `Part "${part.id}" has "y" in attrs instead of "top" at part level`, {
            partId: part.id,
            context: { wrongProp: "y", correctProp: "top", inAttrs: true }
          }));
        }
      }
    }
    return issues;
  }
};
// node_modules/@wokwi/diagram-lint/dist/rules/index.js
var allRules = [
  duplicateIdRule,
  invalidPinRule,
  missingComponentRule,
  unknownPartTypeRule,
  invalidAttributeRule,
  misplacedCoordsRule,
  redundantPartsRule,
  wrongCoordNamesRule,
  unsupportedPartRule
];

// node_modules/@wokwi/diagram-lint/dist/linter.js
class DiagramLinter {
  constructor(options) {
    this.registry = new PartRegistry;
    this.rules = [...allRules];
    this.ruleConfigs = new Map;
    if (options?.rules) {
      for (const [ruleId, config] of Object.entries(options.rules)) {
        if (typeof config === "boolean") {
          this.ruleConfigs.set(ruleId, { enabled: config });
        } else {
          this.ruleConfigs.set(ruleId, config);
        }
      }
    }
  }
  lint(diagram) {
    const issues = [];
    const ctx = { diagram, registry: this.registry };
    for (const rule of this.rules) {
      const config = this.ruleConfigs.get(rule.id);
      if (config?.enabled === false) {
        continue;
      }
      const severityOverride = config?.severity;
      const ruleIssues = rule.check(ctx);
      for (const issue of ruleIssues) {
        if (severityOverride) {
          issue.severity = severityOverride;
        }
        issues.push(issue);
      }
    }
    const stats = {
      errors: issues.filter((i) => i.severity === "error").length,
      warnings: issues.filter((i) => i.severity === "warning").length,
      infos: issues.filter((i) => i.severity === "info").length,
      total: issues.length
    };
    return {
      valid: stats.errors === 0,
      issues,
      stats
    };
  }
  lintJSON(json) {
    try {
      const diagram = JSON.parse(json);
      return this.lint(diagram);
    } catch (error) {
      return {
        valid: false,
        issues: [
          {
            rule: "json-parse",
            severity: "error",
            message: `Failed to parse JSON: ${error instanceof Error ? error.message : String(error)}`
          }
        ],
        stats: {
          errors: 1,
          warnings: 0,
          infos: 0,
          total: 1
        }
      };
    }
  }
  getRegistry() {
    return this.registry;
  }
  setRuleEnabled(ruleId, enabled) {
    const existing = this.ruleConfigs.get(ruleId) ?? {};
    this.ruleConfigs.set(ruleId, { ...existing, enabled });
  }
  setRuleSeverity(ruleId, severity) {
    const existing = this.ruleConfigs.get(ruleId) ?? {};
    this.ruleConfigs.set(ruleId, { ...existing, severity });
  }
  getRuleIds() {
    return this.rules.map((r) => r.id);
  }
  getRule(ruleId) {
    return this.rules.find((r) => r.id === ruleId);
  }
}
// lib/board.ts
import { readFileSync } from "node:fs";
var BOARD_FROM_CALLER = process.env.SPARK_BOARD_JSON;
if (!BOARD_FROM_CALLER) {
  throw new Error("SPARK_BOARD_JSON is not set, so this does not know which board it is converting. " + "It names the DESIGN's resolved board file — spark's spine sets it; set it yourself when " + "running this by hand. There is deliberately no default: a converter that guesses the " + "board silently converts one design against another's pin map.");
}
var board = JSON.parse(readFileSync(BOARD_FROM_CALLER, "utf8"));

// lib/geometry.ts
var GRID_PX = 9.6;
var SIZES = {
  [board.wokwi_part_type]: board.physical.wokwi_size_px,
  "wokwi-pushbutton": { width: 70, height: 40 },
  "board-ssd1306": { width: 150, height: 120 },
  "wokwi-led": { width: 20, height: 40 },
  "wokwi-resistor": { width: 60, height: 20 },
  "chip-vl6180x": { width: 80, height: 60 },
  "chip-l9110s": { width: 80, height: 60 }
};
var DEFAULT_SIZE = { width: 80, height: 60 };
function sizeOf(wokwiType) {
  return SIZES[wokwiType] ?? DEFAULT_SIZE;
}
function snapToGrid(value) {
  return Math.round(value / GRID_PX) * GRID_PX;
}

class PinOracle {
  registry = new PartRegistry;
  chipPins = new Map;
  constructor(chipsDirectory) {
    if (chipsDirectory)
      this.loadChips(chipsDirectory);
  }
  loadChips(directory) {
    let entries;
    try {
      entries = readdirSync(directory);
    } catch {
      return;
    }
    for (const entry of entries) {
      if (!entry.endsWith(".chip.json"))
        continue;
      try {
        const definition = JSON.parse(readFileSync2(join(directory, entry), "utf8"));
        const chipName = entry.replace(/\.chip\.json$/, "");
        const pins = (definition.pins ?? []).filter((pin) => pin !== "");
        this.chipPins.set(`chip-${chipName}`, pins);
      } catch {}
    }
  }
  knowsPart(wokwiType) {
    return this.pinsOf(wokwiType).length > 0;
  }
  pinsOf(wokwiType) {
    const chip = this.chipPins.get(wokwiType);
    if (chip)
      return chip;
    try {
      return this.registry.getPins(wokwiType) ?? [];
    } catch {
      return [];
    }
  }
  isValidPin(wokwiType, pin) {
    if (!this.knowsPart(wokwiType))
      return true;
    return this.pinsOf(wokwiType).includes(pin);
  }
}

// lib/mapping.ts
import { readFileSync as readFileSync3 } from "node:fs";
var fromRecords = {};
function loadMappingFile(path) {
  useMappings(JSON.parse(readFileSync3(path, "utf8")));
  return Object.keys(fromRecords).length;
}
function useMappings(entries) {
  fromRecords = entries;
}
var WOKWI_NAMES_PINS_BY_GPIO = board.wokwi_pin_naming === "gpio";
var WOKWI_PINS = (() => {
  const byName = {};
  const aliases = board.physical?.pad_aliases ?? {};
  for (const [name, gpio] of Object.entries(board.pins)) {
    byName[name] = WOKWI_NAMES_PINS_BY_GPIO ? String(gpio) : name;
    const pad = aliases[name];
    if (pad !== undefined) {
      byName[pad] = WOKWI_NAMES_PINS_BY_GPIO ? String(gpio) : pad;
    }
  }
  return { ...byName, ...board.wokwi_power_pins ?? {} };
})();
var BOARD = {
  match: "Mcu",
  wokwiType: board.wokwi_part_type,
  pins: WOKWI_PINS
};
var PARTS = [
  BOARD,
  {
    match: /^Btn|Button/,
    wokwiType: "wokwi-pushbutton",
    pins: { A: "1.l", B: "2.l", pin1: "1.l", pin2: "2.l" },
    attrs: { color: "green" },
    side: "left"
  },
  {
    match: /Oled|SSD1306/,
    wokwiType: "board-ssd1306",
    pins: { VCC: "VCC", GND: "GND", SDA: "SDA", SCL: "SCL" },
    side: "right"
  },
  {
    match: /SensorHeader|Ir(Sensor)?|Tof|Rangefinder|Vl6180/i,
    wokwiType: "chip-vl6180x",
    pins: {
      VIN: "VIN",
      VCC: "VIN",
      GND: "GND",
      SDA: "SDA",
      SCL: "SCL",
      INT: "INT",
      OUT: "INT",
      GPIO1: "INT"
    },
    attrs: { distance: "200" },
    side: "right"
  },
  {
    match: /^MotorDriver$|L9110/i,
    wokwiType: "chip-l9110s",
    pins: {
      AIA: "IA",
      AIB: "IB",
      AIN1: "IA",
      AIN2: "IB",
      AO1: "OA",
      AO2: "OB",
      GND: "GND",
      BIA: null,
      BIB: null,
      PWMA: null,
      STBY: null,
      VM: null,
      VCC: null
    },
    side: "left"
  },
  {
    match: /StatusLed/,
    wokwiType: "wokwi-rgb-led",
    pins: { RED: "R", GREEN: "G", CATHODE: "COM", BLUE: "B" },
    side: "right"
  },
  {
    match: /^Led/,
    wokwiType: "wokwi-led",
    pins: { anode: "A", cathode: "C", pin1: "A", pin2: "C" },
    attrs: { color: "red" },
    side: "right"
  },
  {
    match: /^R\d|Resistor|^Pullup/,
    wokwiType: "wokwi-resistor",
    pins: { pin1: "1", pin2: "2", anode: "1", cathode: "2", left: "1", right: "2" },
    side: "right"
  }
];
var SKIP = [
  {
    match: /^(Decoup|Motor(Bulk|Brush))|Cap$/,
    reason: "decoupling and bulk capacitors do nothing in a digital simulation"
  },
  {
    match: /^BinConnector$|PowerInlet|^Jst/i,
    reason: "a connector is wiring, not a part to simulate. Matched by KIND rather than by one " + "board's name for it, so a generated design naming its inlet after the part is covered " + "too"
  },
  { match: /^Speaker$/, reason: "no Wokwi part; the firmware's log says which cue it played" },
  {
    match: /^(CurrentShunt|PulldownIa|PulldownIb)$/,
    reason: "hardware with no behaviour to simulate: a sense shunt, and the pulldowns that hold " + "the motor still while the board boots"
  },
  { match: /^AudioAmp$/, reason: "no Wokwi part for the I2S amplifier; cues are visible in the serial log" },
  {
    match: /^(TofInt|BtnOpen)Pull(up|down)$/,
    reason: "these hold a deep-sleep wake input at a defined level while the chip is off. Wokwi " + "does not wake this chip from a GPIO at all and has no floating-input model, so every " + "part it drives is driven — the exact condition these resistors exist for cannot be " + "simulated here, and must be checked on the bench. Matched in BOTH directions because " + "which one they are is the board's decision, not this file's: they became pull-DOWNS " + "when the wake sources moved to 3V3, and a rule naming only one spelling silently " + "stopped covering them"
  },
  {
    match: /^(Sda|Scl)Pullup$/,
    reason: "Wokwi's I2C is idealised — its bus reads back correctly with no pull-ups at all, " + "so simulating them proves nothing. Which is exactly why their absence on the real " + "board went unnoticed: no simulation could ever have caught it"
  }
];
function findMapping(componentName) {
  const entry = fromRecords[componentName];
  if (entry?.wokwiType) {
    return { match: componentName, wokwiType: entry.wokwiType, pins: entry.pins, attrs: entry.attrs, side: entry.side };
  }
  return PARTS.find((part) => matches(part.match, componentName));
}
function findSkipRule(componentName) {
  const entry = fromRecords[componentName];
  if (entry?.skip)
    return { match: componentName, reason: entry.skip };
  return SKIP.find((rule) => matches(rule.match, componentName));
}
function matches(pattern, name) {
  return typeof pattern === "string" ? pattern === name : pattern.test(name);
}
function wokwiPinName(mapping, designPin) {
  if (mapping.pins && designPin in mapping.pins)
    return mapping.pins[designPin] ?? null;
  return designPin;
}

// lib/placement.ts
var PART_GAP_PX = GRID_PX * 4;
var COLUMN_GAP_PX = GRID_PX * 12;

class ColumnPlacer {
  boardType;
  constructor(boardType = board.wokwi_part_type) {
    this.boardType = boardType;
  }
  place(parts) {
    const placements = new Map;
    const board2 = parts.find((part) => part.wokwiType === this.boardType);
    const boardSize = sizeOf(this.boardType);
    if (board2)
      placements.set(board2.id, { top: 0, left: 0 });
    const columns = {
      left: { x: -(COLUMN_GAP_PX + sizeOf("board-ssd1306").width), y: 0 },
      right: { x: boardSize.width + COLUMN_GAP_PX, y: 0 }
    };
    for (const part of parts) {
      if (part === board2)
        continue;
      const column = columns[part.side];
      placements.set(part.id, {
        left: snapToGrid(column.x),
        top: snapToGrid(column.y)
      });
      column.y += sizeOf(part.wokwiType).height + PART_GAP_PX;
    }
    return placements;
  }
}

// lib/emitters/wokwi.ts
var GROUND_WIRE = "black";
var POWER_WIRE = "red";
var SIGNAL_WIRE = "green";
function emitWokwiDiagram(netlist, options = {}) {
  const problems = [];
  const skipped = [];
  const oracle = new PinOracle(options.chipsDirectory);
  const mapped = mapComponents(netlist, problems, skipped);
  const placer = options.placer ?? new ColumnPlacer;
  const placements = placer.place(mapped.parts);
  const diagram = {
    version: 1,
    author: options.author ?? "generated from board.tsx",
    editor: "wokwi",
    parts: mapped.parts.map((part) => ({
      type: part.wokwiType,
      id: part.id,
      top: placements.get(part.id)?.top ?? 0,
      left: placements.get(part.id)?.left ?? 0,
      attrs: mapped.mappingByPartId.get(part.id)?.attrs ?? {}
    })),
    connections: []
  };
  const netOutcomes = [];
  diagram.connections = wireNets(netlist, mapped, oracle, problems, netOutcomes);
  diagram.connections.push(...serialMonitor(mapped, oracle));
  return { diagram, problems, skipped, netOutcomes };
}
function serialMonitor(mapped, oracle) {
  const board = mapped.parts.find((part) => part.wokwiType === BOARD.wokwiType);
  if (!board)
    return [];
  if (!oracle.isValidPin(BOARD.wokwiType, "TX") || !oracle.isValidPin(BOARD.wokwiType, "RX"))
    return [];
  return [
    [`${board.id}:TX`, "$serialMonitor:RX", "", []],
    [`${board.id}:RX`, "$serialMonitor:TX", "", []]
  ];
}
function mapComponents(netlist, problems, skipped) {
  const parts = [];
  const partIdByComponent = new Map;
  const mappingByComponent = new Map;
  const mappingByPartId = new Map;
  for (const component of netlist.components) {
    const skipRule = findSkipRule(component.name);
    if (skipRule) {
      skipped.push({ component: component.name, reason: skipRule.reason });
      continue;
    }
    const mapping = findMapping(component.name);
    if (!mapping) {
      problems.push({
        message: "no Wokwi part is mapped to this component. Say in its part record how it is " + "simulated (`simulation`: a stand-in part, a chip, or a skip with its reason), or " + "add it to lib/mapping.ts for a hand-written board",
        context: { component: component.name }
      });
      continue;
    }
    const partId = component.name.toLowerCase();
    parts.push({ id: partId, wokwiType: mapping.wokwiType, side: mapping.side ?? "right" });
    partIdByComponent.set(component.id, partId);
    mappingByComponent.set(component.id, mapping);
    mappingByPartId.set(partId, mapping);
  }
  return { parts, partIdByComponent, mappingByComponent, mappingByPartId };
}
function wireNets(netlist, mapped, oracle, problems, netOutcomes) {
  const connections = [];
  for (const net of netlist.nets) {
    const endpoints = [];
    let skippedEndpoints = 0;
    for (const member of net.members) {
      const partId = mapped.partIdByComponent.get(member.componentId);
      const mapping = mapped.mappingByComponent.get(member.componentId);
      if (!partId || !mapping) {
        skippedEndpoints += 1;
        continue;
      }
      const pin = wokwiPinName(mapping, member.pinName);
      if (pin === null) {
        skippedEndpoints += 1;
        continue;
      }
      if (!oracle.isValidPin(mapping.wokwiType, pin)) {
        problems.push({
          message: `"${pin}" is not a pin of ${mapping.wokwiType}. Valid pins: ` + oracle.pinsOf(mapping.wokwiType).join(", "),
          context: { component: partId, pin: member.pinName, net: net.name ?? net.id }
        });
        continue;
      }
      endpoints.push({ partId, pin, isBoard: mapping.wokwiType === BOARD.wokwiType });
    }
    const outcome = {
      netId: net.id,
      name: net.name,
      simulatedEndpoints: endpoints.length,
      skippedEndpoints,
      wires: 0
    };
    netOutcomes.push(outcome);
    if (endpoints.length < 2)
      continue;
    const colour = wireColour(net.name);
    const hub = endpoints.find((endpoint) => endpoint.isBoard) ?? endpoints[0];
    for (const endpoint of endpoints) {
      if (endpoint === hub)
        continue;
      connections.push([
        `${hub.partId}:${hub.pin}`,
        `${endpoint.partId}:${endpoint.pin}`,
        colour,
        []
      ]);
      outcome.wires += 1;
    }
  }
  return connections;
}
function wireColour(netName) {
  if (!netName)
    return SIGNAL_WIRE;
  if (/gnd|ground/i.test(netName))
    return GROUND_WIRE;
  if (/^v|power|vcc|vbat|3v3|5v/i.test(netName))
    return POWER_WIRE;
  return SIGNAL_WIRE;
}

// lib/merge.ts
var HAND_ADDED_ATTR = "handAdded";
function mergeWithExisting(generated, existing) {
  const summary = { keptPositions: 0, keptHandAddedParts: [], keptRoutes: 0 };
  if (!existing)
    return { diagram: generated, summary };
  const existingParts = new Map(existing.parts.map((part) => [part.id, part]));
  const parts = generated.parts.map((part) => {
    const previous = existingParts.get(part.id);
    if (!previous)
      return part;
    summary.keptPositions += 1;
    return {
      ...part,
      top: previous.top ?? part.top,
      left: previous.left ?? part.left,
      ...previous.rotate !== undefined ? { rotate: previous.rotate } : {},
      attrs: { ...previous.attrs, ...part.attrs }
    };
  });
  for (const part of existing.parts) {
    const isHandAdded = part.attrs?.[HAND_ADDED_ATTR] === "true";
    if (isHandAdded && !parts.some((candidate) => candidate.id === part.id)) {
      parts.push(part);
      summary.keptHandAddedParts.push(part.id);
    }
  }
  const connections = generated.connections.map((connection) => {
    const previous = findMatchingConnection(existing.connections, connection);
    if (previous && previous[3]?.length) {
      summary.keptRoutes += 1;
      return [connection[0], connection[1], connection[2], previous[3]];
    }
    return connection;
  });
  for (const connection of existing.connections) {
    const involvesHandAdded = summary.keptHandAddedParts.some((partId) => connection.some((end) => typeof end === "string" && end.startsWith(`${partId}:`)));
    if (involvesHandAdded)
      connections.push(connection);
  }
  return {
    diagram: { ...generated, parts, connections },
    summary
  };
}
function findMatchingConnection(connections, wanted) {
  return connections.find((candidate) => candidate[0] === wanted[0] && candidate[1] === wanted[1] || candidate[0] === wanted[1] && candidate[1] === wanted[0]);
}

// node_modules/circuit-json-to-connectivity-map/dist/index.js
function findConnectedNetworks(connections) {
  const networks = /* @__PURE__ */ new Map;
  let netCounter = 0;
  function getOrCreateNetwork(nodeId) {
    for (const [, network] of networks) {
      if (network.has(nodeId)) {
        return network;
      }
    }
    const newNetwork = /* @__PURE__ */ new Set;
    networks.set(`connectivity_net${netCounter++}`, newNetwork);
    return newNetwork;
  }
  for (const connection of connections) {
    let network = null;
    for (const nodeId of connection) {
      if (!network) {
        network = getOrCreateNetwork(nodeId);
      } else if (!network.has(nodeId)) {
        const existingNetwork = getOrCreateNetwork(nodeId);
        if (existingNetwork !== network) {
          for (const node of existingNetwork) {
            network.add(node);
          }
          networks.delete(Array.from(networks.entries()).find(([, net]) => net === existingNetwork)[0]);
        }
      }
      network.add(nodeId);
    }
  }
  return Object.fromEntries(Array.from(networks.entries()).map(([netId, connectedNodes]) => [
    netId,
    Array.from(connectedNodes)
  ]));
}
var ConnectivityMap = class {
  netMap;
  idToNetMap;
  constructor(netMap) {
    this.netMap = netMap;
    this.idToNetMap = {};
    for (const [netId, ids] of Object.entries(netMap)) {
      for (const id of ids) {
        this.idToNetMap[id] = netId;
      }
    }
  }
  addConnections(connections) {
    for (const connection of connections) {
      const existingNets = /* @__PURE__ */ new Set;
      for (const id of connection) {
        const existingNetId = this.idToNetMap[id];
        if (existingNetId) {
          existingNets.add(existingNetId);
        }
      }
      let targetNetId;
      if (existingNets.size === 0) {
        targetNetId = `connectivity_net${Object.keys(this.netMap).length}`;
        this.netMap[targetNetId] = [];
      } else if (existingNets.size === 1) {
        targetNetId = existingNets.values().next().value ?? `connectivity_net${Object.keys(this.netMap).length}`;
      } else {
        targetNetId = existingNets.values().next().value ?? `connectivity_net${Object.keys(this.netMap).length}`;
        for (const netId of existingNets) {
          if (netId !== targetNetId) {
            this.netMap[targetNetId].push(...this.netMap[netId]);
            this.netMap[netId] = this.netMap[targetNetId];
            for (const id of this.netMap[targetNetId]) {
              this.idToNetMap[id] = targetNetId;
            }
          }
        }
      }
      for (const id of connection) {
        if (!this.netMap[targetNetId].includes(id)) {
          this.netMap[targetNetId].push(id);
        }
        this.idToNetMap[id] = targetNetId;
      }
    }
  }
  getIdsConnectedToNet(netId) {
    return this.netMap[netId] || [];
  }
  getNetConnectedToId(id) {
    return this.idToNetMap[id];
  }
  areIdsConnected(id1, id2) {
    if (id1 === id2)
      return true;
    const netId1 = this.getNetConnectedToId(id1);
    if (!netId1)
      return false;
    const netId2 = this.getNetConnectedToId(id2);
    if (!netId2)
      return false;
    return netId1 === netId2 || netId2 === id1 || netId2 === id1;
  }
  areAllIdsConnected(ids) {
    const netId = this.getNetConnectedToId(ids[0]);
    for (const id of ids) {
      const nextNetId = this.getNetConnectedToId(id);
      if (nextNetId === undefined) {
        return false;
      }
      if (nextNetId !== netId) {
        return false;
      }
    }
    return true;
  }
};
var getSourcePortConnectivityMapFromCircuitJson = (circuitJson) => {
  const connections = [];
  for (const element of circuitJson) {
    if (element.type === "source_trace") {
      connections.push([
        ...element.connected_source_port_ids ?? [],
        ...element.connected_source_net_ids ?? []
      ]);
    } else if (element.type === "source_component") {
      if (element.internally_connected_source_port_ids) {
        for (const portGroup of element.internally_connected_source_port_ids) {
          connections.push(portGroup);
        }
      }
    } else if (element.type === "source_component_internal_connection") {
      connections.push(element.source_port_ids);
    }
  }
  const netMap = findConnectedNetworks(connections);
  return new ConnectivityMap(netMap);
};

// lib/types.ts
class ConversionFailed extends Error {
  problems;
  constructor(problems) {
    super(`${problems.length} problem(s) converting the board:
` + problems.map((problem) => `  - ${describe(problem)}`).join(`
`));
    this.problems = problems;
    this.name = "ConversionFailed";
  }
}
function describe(problem) {
  const context = problem.context ?? {};
  const parts = [
    context.component && `component ${context.component}`,
    context.pin && `pin ${context.pin}`,
    context.net && `net ${context.net}`
  ].filter(Boolean);
  return parts.length ? `${problem.message} (${parts.join(", ")})` : problem.message;
}

// lib/netlist.ts
function buildNetlist(circuitJson) {
  const problems = [];
  const components = readComponents(circuitJson, problems);
  const portOwner = indexPortsByComponent(components);
  const nets = readNets(circuitJson, portOwner, problems);
  carryOverDesignWarnings(circuitJson, problems);
  return { netlist: { components, nets }, problems };
}
function readNetlist(json) {
  if (!Array.isArray(json?.components) || !Array.isArray(json?.nets)) {
    throw new ConversionFailed([{ message: "the netlist file needs a components list and a nets list" }]);
  }
  return { components: json.components, nets: json.nets };
}
function addNetlist(base, added) {
  const problems = [];
  const idOf = new Map;
  const components = [...base.components];
  for (const component of added.components) {
    if (component.type === "board") {
      const same = base.components.find((each) => each.name === component.name);
      if (same)
        idOf.set(component.id, same.id);
      else
        problems.push({ message: "the added netlist names a board that the design does not hold", context: { component: component.name } });
      continue;
    }
    const clash = base.components.find((each) => each.id === component.id || each.name.toLowerCase() === component.name.toLowerCase());
    if (clash) {
      problems.push({ message: "the added netlist names a component the design already holds", context: { component: component.name } });
      continue;
    }
    idOf.set(component.id, component.id);
    components.push(component);
  }
  if (problems.length)
    throw new ConversionFailed(problems);
  const nets = added.nets.map((net) => ({
    ...net,
    members: net.members.map((member) => ({ ...member, componentId: idOf.get(member.componentId) ?? member.componentId }))
  }));
  return { components, nets: [...base.nets, ...nets] };
}
var elementsOf = (circuitJson, type) => circuitJson.filter((element) => element.type === type);
function readComponents(circuitJson, problems) {
  const ports = elementsOf(circuitJson, "source_port");
  return elementsOf(circuitJson, "source_component").map((sourceComponent) => {
    const pins = ports.filter((port) => port.source_component_id === sourceComponent.source_component_id).map((port) => ({
      name: pinNameOf(port),
      portId: port.source_port_id
    }));
    if (pins.length === 0) {
      problems.push({
        message: "component has no pins in the design, so nothing can be wired to it",
        context: { component: sourceComponent.name }
      });
    }
    return {
      id: sourceComponent.source_component_id,
      name: sourceComponent.name,
      type: sourceComponent.ftype ?? "unknown",
      pins
    };
  });
}
function pinNameOf(port) {
  const hints = port.port_hints ?? [];
  const named = hints.filter((hint) => !/^(pin)?\d+$/.test(hint));
  return named[0] ?? port.name ?? hints[0] ?? port.source_port_id;
}
function indexPortsByComponent(components) {
  const owner = new Map;
  for (const component of components) {
    for (const pin of component.pins) {
      owner.set(pin.portId, { componentId: component.id, pinName: pin.name });
    }
  }
  return owner;
}
function readNets(circuitJson, portOwner, problems) {
  const connectivity = getSourcePortConnectivityMapFromCircuitJson(circuitJson);
  const nets = [];
  for (const [netId, portIds] of Object.entries(connectivity.netMap ?? {})) {
    const members = portIds.map((portId) => portOwner.get(portId)).filter(Boolean);
    if (members.length < 2) {
      continue;
    }
    nets.push({ id: netId, name: netNameOf(portIds, circuitJson), members });
  }
  return nets.sort((a, b) => a.id.localeCompare(b.id));
}
function netNameOf(portIds, circuitJson) {
  for (const net of elementsOf(circuitJson, "source_net")) {
    const trace = elementsOf(circuitJson, "source_trace").find((candidate) => candidate.connected_source_net_ids?.includes(net.source_net_id) && candidate.connected_source_port_ids?.some((portId) => portIds.includes(portId)));
    if (trace)
      return net.name;
  }
  return;
}
function carryOverDesignWarnings(circuitJson, problems) {
  const warnings = circuitJson.filter((element) => String(element.type).endsWith("_warning"));
  const counts = new Map;
  for (const warning of warnings) {
    counts.set(warning.type, (counts.get(warning.type) ?? 0) + 1);
  }
  for (const [type, count] of counts) {
    problems.push({ message: `the board design reports ${count} x ${type}` });
  }
}

// lib/validate.ts
var HAND_ADDED_UNWIRED = "hand-added-unwired";
function validate(emitted, componentCount, handAddedIds = []) {
  const { problems: lintProblems, warnings } = lint(emitted, handAddedIds);
  const coverageProblems = [
    ...checkNetCoverage(emitted),
    ...checkNothingVanished(emitted, componentCount)
  ];
  return {
    problems: [...lintProblems, ...coverageProblems],
    checkedNets: emitted.netOutcomes.length,
    wiredNets: emitted.netOutcomes.filter((outcome) => outcome.wires > 0).length,
    lintIssues: lintProblems.length,
    warnings
  };
}
function lint(emitted, handAddedIds) {
  const result = new DiagramLinter().lint(emitted.diagram);
  const problems = [];
  const warnings = [];
  for (const issue of result.issues) {
    if (issue.severity === "info")
      continue;
    const partId = issue.partId;
    if (issue.rule === "invalid-attribute" && issue.context?.attrName === HAND_ADDED_ATTR)
      continue;
    if (issue.rule === "redundant-parts" && handAddedIds.includes(partId)) {
      warnings.push({
        code: HAND_ADDED_UNWIRED,
        message: `${partId} was added by hand and has no wire yet. It stays in the diagram. ` + "Wire it in Wokwi if it should do something."
      });
      continue;
    }
    problems.push({ message: `${issue.rule}: ${issue.message}`, context: { component: partId } });
  }
  return { problems, warnings };
}
function checkNothingVanished(emitted, componentCount) {
  if (componentCount === undefined)
    return [];
  const accountedFor = emitted.diagram.parts.length + emitted.skipped.length + emitted.problems.length;
  if (accountedFor >= componentCount)
    return [];
  return [
    {
      message: `${componentCount - accountedFor} component(s) in the design became neither a part nor ` + `a stated omission. Something is being dropped silently`
    }
  ];
}
function checkNetCoverage(emitted) {
  return emitted.netOutcomes.filter((outcome) => outcome.simulatedEndpoints >= 2 && outcome.wires === 0).map((outcome) => ({
    message: "this net connects two simulated parts but produced no wire",
    context: { net: outcome.name ?? outcome.netId }
  }));
}

// cli.ts
function parseArguments(argv) {
  const options = { check: false };
  for (let index = 0;index < argv.length; index++) {
    const argument = argv[index];
    if (argument === "--check")
      options.check = true;
    else if (argument === "--circuit")
      options.circuit = argv[++index] ?? options.circuit;
    else if (argument === "--netlist")
      options.netlist = argv[++index] ?? options.netlist;
    else if (argument === "--add-netlist")
      options.addNetlist = argv[++index] ?? options.addNetlist;
    else if (argument === "--out")
      options.out = argv[++index] ?? options.out;
    else if (argument === "--mapping")
      options.mapping = argv[++index];
    else if (argument === "--chips")
      options.chips = argv[++index] ?? options.chips;
    else if (argument === "--help") {
      console.log(__doc__());
      process.exit(0);
    }
  }
  const missing = ["out", "chips"].filter((name) => !options[name]);
  if (missing.length) {
    throw new ConversionFailed([
      {
        message: `--${missing.join(", --")} ${missing.length === 1 ? "is" : "are"} required. ` + "This tool has no default paths: it is given a design to convert, and a default " + "would be one project's layout imposed on every other."
      }
    ]);
  }
  if (!options.circuit === !options.netlist) {
    throw new ConversionFailed([
      { message: "exactly one of --circuit and --netlist is required: the design to convert, as a circuit.json or as a netlist" }
    ]);
  }
  return options;
}
function __doc__() {
  return `Usage: bun run cli.ts (--circuit <circuit.json> | --netlist <netlist.json>) [--add-netlist <netlist.json>] --out <diagram.json> --chips <dir> [--mapping <wokwi-mapping.json>] [--check]

Exactly one of --circuit and --netlist, and --out and --chips, are required, and SPARK_BOARD_JSON must name the design's board file.`;
}
async function main() {
  const options = parseArguments(process.argv.slice(2));
  if (options.mapping) {
    const spokenFor = loadMappingFile(options.mapping);
    console.log(`mapping from the part records: ${spokenFor} component(s)`);
  }
  const { netlist: designed, problems: designProblems } = options.netlist ? { netlist: readNetlist(JSON.parse(await readFile(options.netlist, "utf8"))), problems: [] } : buildNetlist(JSON.parse(await readFile(options.circuit, "utf8")));
  const netlist = options.addNetlist ? addNetlist(designed, readNetlist(JSON.parse(await readFile(options.addNetlist, "utf8")))) : designed;
  const author = options.netlist ? `generated from ${basename(options.netlist)}` : undefined;
  const emitted = emitWokwiDiagram(netlist, { chipsDirectory: options.chips, author });
  const existing = await readExisting(options.out);
  const { diagram, summary } = mergeWithExisting(emitted.diagram, existing);
  const validation = validate({ ...emitted, diagram }, netlist.components.length, summary.keptHandAddedParts);
  report({ netlist, emitted, summary, validation, designProblems });
  const blocking = [...emitted.problems, ...validation.problems];
  if (blocking.length)
    throw new ConversionFailed(blocking);
  for (const { code, message } of validation.warnings)
    console.log(`
warning[${code}]: ${message}`);
  const serialised = JSON.stringify(diagram, null, 2) + `
`;
  if (options.check) {
    const committed = await readFile(options.out, "utf8").catch(() => "") || "";
    if (committed !== serialised) {
      console.error(`
${options.out} is out of date.
` + `The board design has changed since the diagram was generated. Run:
` + `  bun run tools/circuit-to-wokwi/cli.ts
`);
      process.exit(1);
    }
    console.log(`
up to date: the simulation matches the board`);
    return;
  }
  await writeFile(options.out, serialised);
  console.log(`
wrote ${options.out}`);
}
async function readExisting(path) {
  try {
    return JSON.parse(await readFile(path, "utf8"));
  } catch {
    return;
  }
}
function report({ netlist, emitted, summary, validation, designProblems }) {
  console.log(`board: ${netlist.components.length} components, ${netlist.nets.length} nets
` + `diagram: ${emitted.diagram.parts.length} parts, ` + `${emitted.diagram.connections.length} wires, ` + `${validation.wiredNets}/${validation.checkedNets} nets wired`);
  if (emitted.skipped.length) {
    console.log(`
not simulated, on purpose:`);
    for (const { component, reason } of emitted.skipped) {
      console.log(`  ${component}: ${reason}`);
    }
  }
  if (summary.keptPositions || summary.keptHandAddedParts.length || summary.keptRoutes) {
    console.log(`
kept from the existing diagram: ${summary.keptPositions} positions, ` + `${summary.keptRoutes} wire routes` + (summary.keptHandAddedParts.length ? `, hand-added parts: ${summary.keptHandAddedParts.join(", ")}` : ""));
  }
  if (designProblems.length) {
    console.log(`
the board design itself reports:`);
    for (const problem of designProblems)
      console.log(`  ${problem.message}`);
  }
}
main().catch((error) => {
  console.error(`
${error.message}`);
  process.exit(1);
});
