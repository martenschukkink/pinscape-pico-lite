# How-to: "Lite" Virtual Pinball setup with a Pinscape Pico

> Note that this is a work in progress. **Version 3** is a completely redesigned board that has not yet been built and tested. The previous, tested-in-progress version (v1.1) is kept in the [v1](v1/) folder. This project comes with NO WARRANTIES.

This page documents how to build a basic input controller for a Virtual Pinball cabinet, with buttons, nudging and a plunger.

The board is based on the great work of Michael J Roberts aka MJR, who developed the [Pinscape Pico](https://github.com/mjrgh/PinscapePico/) I/O controller for pinball cabinets.

The board connects almost all common pinball buttons. Nudging uses the Adafruit MMA8451 breakout board, and an analog plunger with a potentiometer connects through the Adafruit ADS1115 breakout board.

![Pinscape Pico Lite v3, top view](docs/PinscapePicoLite_v3-top.png)

This project is a Virtual Pinball setup without outputs, hence the "Lite". If you need outputs, this project might not be for you.

## Materials and tools needed

### Materials

- PCB, designed for this project (see [Ordering the PCB](#ordering-the-pcb))
- Raspberry Pi Pico H ([Raspberry Pi](https://www.raspberrypi.com/documentation/microcontrollers/pico-series.html#pico-1-family), [DigiKey](https://www.digikey.nl/nl/products/detail/raspberry-pi/SC0917/16608257))
- Adafruit MMA8451 Triple-Axis Accelerometer ([Adafruit #2019](https://www.adafruit.com/product/2019), [DigiKey](https://www.digikey.nl/nl/products/detail/adafruit-industries-llc/2019/4990790))
- Adafruit ADS1115 16-Bit ADC, **STEMMA QT version** with two 6-pin rows ([Adafruit #1085](https://www.adafruit.com/product/1085), [DigiKey](https://www.digikey.nl/nl/products/detail/adafruit-industries-llc/1085/5761229))
- Analog plunger kit ([GermanGamingSupplies](https://germangamingsupplies.com/Analog-Plunger-Set), [Arnoz](https://shop.arnoz.com/en/19-plunger))
- 2x 10kΩ resistor, 2x 100nF capacitor, 1x 6×6 mm tactile switch (reset, optional)
- Female socket headers: 2x 1×20 for the Pico, 1×8 for the MMA8451, 2x 1×6 for the ADS1115
- Molex KK 254 headers, housings and crimp terminals for the buttons, plunger and coin door
- Solder

There is a [Bill of Materials](BOM.csv) that can be used for ordering; DigiKey part numbers are included where known. It does not include the plunger kit.

### Tools

- Soldering station
- Third hand soldering station (preferable)
- Crimp tool for the KK 254 terminals

## The board

The PCB is 80 × 63.5 mm, has 2 layers, and uses only through-hole parts, so it is easy to hand-solder.
All button GPIO tracks run on the back of the board and all ground tracks on the front.

![PCB back side, mirrored as seen from below](docs/PinscapePicoLite_v3-bottom.png)
Back side (button tracks), mirrored as seen from below

### Connectors

All connectors are Molex KK 254 (2.54 mm, friction lock). Pin 1 is the square pad.
Each button switches between its GPIO pin and GND.

| Connector | Pin 1 | Pin 2 | Pin 3 | Pin 4 | Pin 5 |
|---|---|---|---|---|---|
| J1 LEFT | Left flipper (GP0) | Left 2nd flipper (GP1) | Left MagnaSave (GP2) | GND | |
| J2 RIGHT | Right flipper (GP3) | Right 2nd flipper (GP4) | Right MagnaSave (GP5) | GND | |
| J3 FRONT | Start (GP6) | Buy-In (GP7) | Exit (GP8) | Launch (GP9) | GND |
| J4 CTRL PANEL | Cancel (GP10) | Previous (GP11) | Next (GP12) | Enter (GP13) | GND |
| J5 VOLUME | Vol + (GP14) | Vol − (GP15) | GND | | |
| J6 COIN DOOR | Door (GP18) | Left coin (GP19) | Middle coin (GP20) | Right coin (GP21) | GND |
| J7 SPARE | Spare 1 (GP16) | Spare 2 (GP17) | GND | | |
| J8 PLUNGER | +3.3 V (ADS1115 A+) | Wiper (AIN0) | GND (ADS1115 A−) | | |
| J9 I2C | GND | 3.3 V | SDA (GP26) | SCL (GP27) | |

The Pico's other pins:

| Function | Pico GPIO |
|---|---|
| I2C1 bus (SDA / SCL) | GP26 / GP27 |
| MMA8451 data-ready interrupt (I1) | GP28 |
| ADS1115 ALRT/RDY | GP22 |
| Reset button | RUN |

Every GPIO is in use, so two spare inputs is the maximum. J9 has the same pin order as Qwiic, and is for adding more inputs: Pinscape Pico supports PCA9555 GPIO expanders on I2C.

**If the plunger reads backwards,** swap the +3.3 V and GND wires at the potentiometer, or fix it in the plunger calibration.

## Ordering the PCB

Upload [fabrication/PinscapePicoLite_v3-gerbers.zip](fabrication/PinscapePicoLite_v3-gerbers.zip) to JLCPCB, Aisler, PCBWay or another PCB maker. These settings work everywhere:

- 2 layers, FR-4, 1.6 mm, 1 oz copper, any colour, HASL lead-free or ENIG
- 80 × 63.5 mm, which fits the cheap "≤ 100 × 100 mm" tier
- The design uses 0.38 mm signal tracks, 0.5 mm power and ground tracks, 0.22 mm minimum clearance and 0.4 mm vias, all well within every fab's limits.

**Before ordering:** print [docs/PinscapePicoLite_v3-print-1to1.pdf](docs/PinscapePicoLite_v3-print-1to1.pdf) at 100 % and check that the scale bar measures exactly 100 mm. Then lay the real Pico, modules and connectors on the paper to check the fit.

## Creating the board

### Soldering (lowest parts first)

1. Solder R1 and R2 (10kΩ), C1 and C2 (100nF), and SW1 (reset).
1. Solder the sockets: 2x 1×20 for the Pico, 1×8 for the MMA8451, and 2x 1×6 for the ADS1115. Plug the module into its sockets while soldering, so the sockets stay aligned.
1. Solder the KK headers J1 to J9.
1. Solder the pin headers included in the package to the MMA8451 and the ADS1115.
1. Plug in the modules and the Pico. The Pico's USB connector faces the left board edge.

**Accelerometer rigidity:** the MMA8451 must move together with the cabinet. Either solder the module directly to the board instead of using a socket, or add M2.5 nylon screws and standoffs through its two mounting holes. Mount the board flat on the cabinet floor with its edges square to the cabinet walls, using the four M3 mounting holes.

### Connecting the buttons and plunger

Crimp KK 254 housings onto the button, coin door and plunger wires and plug them into the connectors (see the [Connectors](#connectors) table).

### Software configuration

1. Download the [latest Pinscape Pico release](https://github.com/mjrgh/PinscapePico/releases) and unzip it.
1. Start the GUIConfigTool, connect the Pico and install the latest firmware (it's included in the same directory).
1. Copy the text from [config.json](config.json) and paste it into the configuration tab of the GUIConfigTool, replacing the existing text.
1. Click the "Program Pico" button. The Pinscape Pico reboots with the new configuration. Check the Buttons, Nudge and Plunger tabs to see if everything works, tweak the nudge settings, and calibrate the plunger.

You now should be all set to use the Pinscape Pico as a Virtual Pinball controller.

> The GPIO numbers in v3 differ from v1.1, so use the v3 [config.json](config.json) with this board.

## Background information

- [Schematic (PDF)](docs/PinscapePicoLite_v3-schematic.pdf)
- [KiCad project](kicad/) (KiCad 7 or newer), for viewing or editing the board

The wiring follows MJR's [DIY-Friendly expansion board](https://github.com/mjrgh/PinscapePico/tree/main/ExpansionBoards/DIY-Friendly):

- **MMA8451:** powered through VIN (3.3 V is within Adafruit's 3–5 V range). I2C address 0x1D; the I1 interrupt goes to GP28.
- **ADS1115:** ADDR is tied to GND, so the I2C address is 0x48. ALRT goes to GP22.
- **Plunger:**
  - The potentiometer is fed from the ADS1115's filtered A+/A− pins, and the wiper goes to AIN0.
  - A 10kΩ/10kΩ divider puts a 1.65 V reference on AIN3, and both inputs have a 100nF filter capacitor.
  - In the configuration this is `channel: "AIN0/AIN3"` with `voltageRange: 2.048`.
- **I2C:** the modules have their own 10kΩ pull-ups on SDA/SCL, so `i2c1.pullup` is `false`.
- **Buttons:** active-low, using the Pico's internal pull-ups.

The module footprints (pin and mounting-hole positions) were taken from Adafruit's own open-source EAGLE design files.

### Regenerating the design

The board was generated with the Python scripts in [generator/](generator/). They contain the placement, a 2-layer router, a design-rule and connectivity check, and the Gerber, KiCad and schematic export.
Running `python3 generator/build.py` rebuilds everything, checks it, and updates [kicad/](kicad/), [fabrication/](fabrication/) and [docs/](docs/). It needs Python 3 with numpy, scipy, matplotlib and Pillow.

### How the design was checked

- An exact design-rule check, independent of the router, between all copper on different nets, plus hole, screw keep-out and board-edge distances. Result: 0 errors.
- A connectivity check: all 33 nets are complete, with no shorts and no dangling tracks.
- The Gerber and drill files were read back, rasterised, and their pad-to-pad connectivity compared with the netlist. Result: 0 problems.
- The KiCad file was re-parsed and checked the same way. It has **not** been opened in KiCad itself yet, so run KiCad's DRC before editing it.

## License

Copyright 2025-2026, Marten Schukkink

Released under a [BSD 3-clause license - NO WARRANTY](LICENSE)

## Credits and links

- A big shoutout to Michael J Roberts aka MJR for creating the original Pinscape, the [Pinscape Pico](https://github.com/mjrgh/PinscapePico/), the [PinballY frontend](http://mjrnet.org/pinscape/PinballY.php) and [The New Pinscape Build Guide](http://mjrnet.org/pinscape/BuildGuideV2/BuildGuide.php). The v3 wiring follows his [DIY-Friendly expansion board](https://github.com/mjrgh/PinscapePico/tree/main/ExpansionBoards/DIY-Friendly).
- Use and configuration of the MMA8451Q
  - [adafruit.com &rarr; Adafruit MMA8451 Accelerometer Breakout](https://learn.adafruit.com/adafruit-mma8451-accelerometer-breakout)
  - [mjr github &rarr; MMA8451Q Setup Guide](https://github.com/mjrgh/PinscapePico/blob/main/Guides/MMA8451Q-Setup.md)
  - [mjrnet.org &rarr; JSON Configuration Reference &rarr; MMA8451Q Accelerometer](http://mjrnet.org/pinscape/PinscapePico/Help/JSONConfigRef.htm#mma8451q)
- Use and configuration of the ADS1115
  - [adafruit.com &rarr; Adafruit 4-Channel ADC Breakouts](https://learn.adafruit.com/adafruit-4-channel-adc-breakouts)
  - [mjr github &rarr; Pinscape Pico - DIY-Friendly Expansion Board &rarr; ADS1115 ADC](https://github.com/mjrgh/PinscapePico/tree/main/ExpansionBoards/DIY-Friendly#ads1115-adc)
  - [mjrnet.org &rarr; JSON Configuration Reference &rarr; ADS1115 ADC](http://mjrnet.org/pinscape/PinscapePico/Help/JSONConfigRef.htm#ads1115)
- Adafruit's open-source board files, used for the module footprints: [MMA8451 breakout](https://github.com/adafruit/Adafruit-MMA8451-Breakout-PCB), [ADS1x15 breakouts](https://github.com/adafruit/ADS1X15-Breakout-Board-PCBs)

## Updates

### Version 3 (not yet tested)
- Completely redesigned 80 × 63.5 mm board, made in KiCad format, with Gerbers ready to order
- No copper fill: every connection, ground included, is an explicit track; button tracks on the back, ground on the front
- Buttons grouped on Molex KK 254 connectors, each group with its own GND: left, right, front, control panel, volume, coin door, spare
- Pico, MMA8451 and ADS1115 in sockets; MMA8451 powered through VIN; ADS1115 ADDR tied to GND
- Plunger reference divider fed from the ADS1115's filtered supply, with filter capacitors
- Added a reset button and an I2C expansion connector
- New GPIO assignment, so use the updated config.json

### Version 1.1
- Fixed ground fill in PCB design not actually connected to GND which caused ADS1115 to not be properly grounded
- Increased size of texts on PCB for better readability

### Version 1.0
- First version of PCB, based on breadboard prototype
