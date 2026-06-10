# Design References

Project: ESP32-S3 + W5500 Ethernet

Updated: 2026-06-06

## W5500 SPI-to-Ethernet Module Reference

Source files provided by the user:

- `/home/fbetancourt/Desktop/W5500_SCH_PCB-main.zip`
- `/home/fbetancourt/Desktop/W5500-Schematics.png`
- `/home/fbetancourt/Desktop/81KhpVLoIbL._AC_SL1500_.jpg`

The zip contains an Altium project:

- `W5500_SCH_PCB/W5500_SCH.SchDoc`
- `W5500_SCH_PCB/W5500_PCB.PcbDoc`
- `figures/sch.png`
- `figures/pcb1.png`
- `figures/pcb2.png`

## Decisions Transferred Into This KiCad Prototype

- Keep `HR911105A` as the Ethernet connector strategy because it integrates RJ45, magnetics, and LEDs.
- Do not add `H1102NL` in this revision. It is only needed if the design changes to a plain RJ45 connector without integrated magnetics.
- Add a filtered W5500 analog rail:
  - `L1` between `3V3` and `3V3A`
  - Local `3V3A` decoupling capacitors around the W5500 block
- Add W5500 configuration/support passives:
  - PMODE pullups to `3V3A`
  - `1V2O` capacitors on the W5500 internal regulator output
  - 25 MHz crystal and load capacitor area
- Add Ethernet-side signal conditioning:
  - 33 ohm series resistors between W5500 TX/RX pins and the HR911105A-side nets
  - LINK/ACT LED nets with pullup/limiting resistors

## Current Limitations

- The schematic is still block-oriented and not yet a full pin-by-pin KiCad schematic.
- The PCB has pads assigned to real nets, but the Ethernet block is not physically routed yet.
- HR911105A now uses the project-local EasyEDA/LCSC C12074 STEP model for 3D visualization because the exact STEP referenced by KiCad is missing in this snap install.
