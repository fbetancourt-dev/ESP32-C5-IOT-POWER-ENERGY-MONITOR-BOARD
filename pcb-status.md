# PCB Layout Status

Project: ESP32-C5 IoT Power Energy Monitor Board

## Board Specifications
- Size: 54 x 100 mm
- Layers: 2 copper layers
- Assembly: all intentional footprints on F.Cu/top side

## Placement Intent
- ESP32-C5-WROOM-1/1U target module for the next MCU/PCB revision, with antenna toward the board edge.
- RJ45 at the bottom end, opposite the ESP32 module.
- microSD connector placed above the W5500 area, matching the T-ETH-Lite functional grouping.
- W5500, 25 MHz crystal, straps and decoupling centered between ESP32 and RJ45.
- USB-C/LDO on left-middle, close to power entry.
- Reset and boot buttons near the lower left/right edges, like the reference board.
- SMD GPIO headers on left/right edges to keep assembly top-side only.

## Net Mapping
- ETH_SCLK: GPIO10 -> W5500 SCLK
- ETH_MISO: GPIO11 -> W5500 MISO
- ETH_MOSI: GPIO12 -> W5500 MOSI
- ETH_CS: GPIO9 -> W5500 SCSn
- ETH_INT: GPIO13 -> W5500 INTn
- ETH_RST: GPIO14 -> W5500 RSTn

- SD_MISO: GPIO5 -> microSD DAT0
- SD_MOSI: GPIO6 -> microSD CMD
- SD_SCLK: GPIO7 -> microSD CLK
- SD_CS: GPIO42 -> microSD DAT3/CD

## Notes
- This is a first-pass KiCad prototype, not a production-ready Ethernet layout.
- The schematic is grouped into readable functional blocks: MAIN MCU, ETHERNET IC + XTAL, TYPE-C / POWER, MICRO SD, RJ45 / MAGNETICS, RESET / BOOT, and GPIO HEADERS / PICO.
- Schematic readability rule: block-to-block connectivity should use net labels to avoid long cross-sheet wires; local circuitry inside each blue block should use visible wires where practical, with labels used only when they improve clarity or avoid accidental net merges.
- PCB pads are assigned to block-to-block nets so KiCad displays the intended ratsnest for routing.
- The SPI-to-Ethernet block now follows the provided W5500 module schematic reference: 3V3 to 3V3A bead/filter, W5500 local bulk/decoupling capacitors, PMODE pullups, 1V2O capacitors, 25 MHz crystal, 33 ohm TX/RX series resistors, and HR911105A MagJack LED nets.
- The schematic uses labels for block-to-block connectivity, while keeping visible local wiring inside blocks such as TYPE-C / POWER, RESET / BOOT, RJ45 / MAGNETICS, and W5500 local passives.
- USB-C now uses KiCad's 16-pin GCT USB4105 footprint so VBUS, CC1, CC2, D+, and D- are all represented on the PCB; R33/R34 provide the 5.1k Rd pulldowns for USB-C device mode.
- ESP32 reset/boot, USB native pins, and microSD SPI nets are now named and matched between schematic and board: EN, BOOT, USB_D_N, USB_D_P, SD_MISO, SD_MOSI, SD_SCLK, and SD_CS.
- The MCU schematic sheet now follows the Espressif ESP32-C5-DevKitC-1 reference architecture: two USB-C connectors, CP2102N USB-to-UART, auto-program transistor pair, BOOT/RESET buttons, WS2812B RGB LED, ESP32-C5-WROOM-1/1U module, and a single 2x16 development header.
- The DevKitC reference uses the ESP32-C5-WROOM module with integrated flash, so no separate external SPI flash component is currently added to the MCU block.
- Symbols and footprints are pulled from the installed official KiCad 9 libraries under /snap/kicad/22/usr/share/kicad.
- W5500, USB-C, CP2102N, WS2812B, microSD, RJ45 Hanrun, passives, crystal, buttons, mounting holes, headers and regulator footprints use existing KiCad library assets where available. The BC847BDW1T1G auto-program circuit now uses KiCad's official `Transistor_BJT:BC847BDW1` symbol.
- ESP32-C5-WROOM-1/1U now uses Espressif's official KiCad library copied into `lib/espressif/`, with project-local symbol, footprint and STEP references through `sym-lib-table` and `fp-lib-table`.
- AP2112K-3.3 is represented with KiCad's official AP2204K SOT-23-5 pin graphic and AP2112K value/footprint, because the AP2112K library symbol is inherited and did not load reliably when embedded by the generator.
- microSD uses KiCad's Hirose DM3D-SF footprint because its local STEP model exists; the prior Molex 104031-0811 footprint referenced a missing STEP in this KiCad snap install.
- RJ45/magnetics keeps KiCad's Hanrun HR911105A footprint for electrical/mechanical intent, but uses the project-local EasyEDA/LCSC C12074 HR911105A STEP model because the exact STEP referenced by KiCad is missing in this snap install.
- HR911105A is intentionally preferred over a separate H1102NL transformer for this revision because it integrates RJ45, magnetics, and LEDs, reducing BOM count, PCB area, and Ethernet pair routing complexity.
- H1102NL would only be added if the design changes to a plain RJ45 connector without integrated magnetics.
- Differential Ethernet and USB routing should be impedance-reviewed before fabrication.

## Latest Validation
- Netlist export: passes with `kicad-cli sch export netlist`.
- W5500/RJ45 block: schematic and PCB now use matching references and nets for U4 W5500, J5 HR911105A, Q2 25 MHz crystal, L1 3V3A bead, C9-C24, R11-R14, and R19-R32.
- HR911105A integrated LINK/ACT LEDs are used; external D1/D2 LED placeholders and duplicate R5/R6 LED pullups were removed from this block.
- MCU block: schematic has been replaced with a cleaner ESP32-C5 DevKitC-derived sheet using U7 ESP32-C5-WROOM-1, J2 USB-C UART, J4 USB-C native, U3 CP2102N, U6 BC847BDW1T1G auto-program circuit, SW1 BOOT, SW2 RESET, D6 WS2812B, and J1 2x16 header.
- The old separate `RESET / BOOT` and `GPIO HEADERS / PICO` sheets were removed from the root schematic index; their files remain on disk only as historical/reference material.
- ERC: full-project ERC currently reports 725 violations after the MCU block became active in the netlist. Many are expected from the new first-pass MCU sheet because several component pins/labels still need final grid-aligned wiring or explicit no-connect markers. Older sheets still retain their previous ERC cleanup needs as well.
- DRC: 54 current PCB violations and 185 unconnected items remain; no shorting-items or copper clearance errors are currently reported.
- PCB state: pads are assigned to nets and KiCad displays the ratsnest, but copper traces are not routed yet.
- Remaining work: add copper routing by block, then reduce intentional placeholder ERC/DRC warnings toward a fabrication-oriented review.
- Physical copper routing is intentionally deferred to the next pass to avoid scripted shorts in the compact ESP32/microSD/W5500 escape area.
