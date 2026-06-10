#!/usr/bin/env python3
"""Regenerate the ESP32-C5 MCU / USB / headers schematic sheet.

The block follows the ESP32-C5-DevKitC-1 v1.2 reference schematic, with two
project-level changes:

* USB VBUS is used for detection/input only. It does not feed the board rails.
* Board rails come from the dedicated 12 V power-supply sheet (+5V and +3V3).
"""

from __future__ import annotations

import re
from pathlib import Path
from uuid import uuid4


ROOT = Path(__file__).resolve().parent
PROJECT_NAME = "ESP32-C5-IOT-POWER-ENERGY-MONITOR-BOARD"
ROOT_SCH = ROOT / f"{PROJECT_NAME}.kicad_sch"
MCU_SCH = ROOT / "mcu.kicad_sch"
SYM = Path("/snap/kicad/22/usr/share/kicad/symbols")
ESPRESSIF_SYM = ROOT / "lib" / "espressif" / "Espressif.kicad_sym"
MCU_SHEET_PATH = "/b32932f8-40e6-402b-a264-c3a0982f3a5e"
POWER_REF = 300
GRID_MM = 1.27


def snap(value: float) -> float:
    return round(round(value / GRID_MM) * GRID_MM, 2)


def fmt(value: float) -> str:
    return f"{snap(value):.2f}".rstrip("0").rstrip(".")


def uid() -> str:
    return str(uuid4())


def next_power_ref() -> str:
    global POWER_REF
    POWER_REF += 1
    return f"#PWR{POWER_REF:04d}"


def extract_symbol(lib_file: Path, symbol_name: str, lib_id: str) -> str:
    text = lib_file.read_text()
    marker = f'(symbol "{symbol_name}"'
    start = text.find(marker)
    if start < 0:
        raise RuntimeError(f"Missing symbol {symbol_name} in {lib_file}")

    depth = 0
    in_string = False
    escaped = False
    for pos in range(start, len(text)):
        char = text[pos]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                symbol = text[start : pos + 1]
                return symbol.replace(marker, f'(symbol "{lib_id}"', 1)
    raise RuntimeError(f"Unbalanced symbol {symbol_name} in {lib_file}")


def symbol_name_from_lib_id(lib_id: str) -> str:
    return lib_id.split(":", 1)[1] if ":" in lib_id else lib_id


def extract_symbol_with_parents(lib_file: Path, symbol_name: str, lib_id: str) -> str:
    extracted: list[str] = []
    seen: set[str] = set()
    lib_prefix = lib_id.split(":", 1)[0] if ":" in lib_id else ""

    def walk(name: str, target_lib_id: str) -> None:
        if target_lib_id in seen:
            return
        seen.add(target_lib_id)
        symbol = extract_symbol(lib_file, name, target_lib_id)
        for parent in re.findall(r'\(extends "([^"]+)"\)', symbol):
            parent_name = symbol_name_from_lib_id(parent)
            parent_id = f"{lib_prefix}:{parent_name}" if lib_prefix else parent_name
            walk(parent_name, parent_id)
            symbol = symbol.replace(f'(extends "{parent}")', f'(extends "{parent_id}")')
        extracted.append(symbol)

    walk(symbol_name, lib_id)
    return "\n".join(extracted)


def pin_numbers(symbol_text: str) -> list[str]:
    seen: set[str] = set()
    pins: list[str] = []
    for number in re.findall(r'\(number "([^"]+)"', symbol_text):
        if number not in seen:
            seen.add(number)
            pins.append(number)
    return pins


def symbol_inst(
    lib_id: str,
    ref: str,
    value: str,
    footprint: str,
    x: float,
    y: float,
    pins: list[str],
    unit: int = 1,
    angle: float = 0,
    dnp: bool = False,
) -> str:
    x = snap(x)
    y = snap(y)
    pin_rows = "\n".join(f'    (pin "{number}" (uuid "{uid()}"))' for number in pins)
    in_bom = "no" if dnp else "yes"
    on_board = "no" if dnp else "yes"
    dnp_text = "yes" if dnp else "no"
    instances = ""
    if not ref.startswith("#"):
        instances = f'''    (instances
      (project "{PROJECT_NAME}"
        (path "{MCU_SHEET_PATH}"
          (reference "{ref}")
          (unit {unit})
        )
      )
    )
'''
    return f'''  (symbol
    (lib_id "{lib_id}")
    (at {x} {y} {angle})
    (unit {unit})
    (in_bom {in_bom}) (on_board {on_board}) (dnp {dnp_text})
    (uuid "{uid()}")
    (property "Reference" "{ref}" (at {x} {y - 8} 0)
      (effects (font (size 1.0 1.0)))
    )
    (property "Value" "{value}" (at {x} {y + 8} 0)
      (effects (font (size 1.0 1.0)))
    )
    (property "Footprint" "{footprint}" (at {x} {y} 0)
      (effects (font (size 1.0 1.0)) hide)
    )
{pin_rows}
{instances}  )
'''


def wire(x1: float, y1: float, x2: float, y2: float) -> str:
    return f'''  (wire (pts (xy {fmt(x1)} {fmt(y1)}) (xy {fmt(x2)} {fmt(y2)}))
    (stroke (width 0) (type default))
    (uuid "{uid()}")
  )
'''


def label(name: str, x: float, y: float, rot: float = 0, shape: str = "input") -> str:
    # Keep vertical alignment centered. KiCad defaults to center vertically
    # when only left/right justification is specified.
    justify = "right" if rot == 180 else "left"
    return f'''  (global_label "{name}" (shape {shape}) (at {fmt(x)} {fmt(y)} {rot})
    (effects (font (size 1.27 1.27)) (justify {justify}))
    (uuid "{uid()}")
  )
'''


def no_connect(x: float, y: float) -> str:
    return f'''  (no_connect
    (at {fmt(x)} {fmt(y)})
    (uuid "{uid()}")
  )
'''


def power(lib_id: str, value: str, x: float, y: float, pins: list[str]) -> str:
    return symbol_inst(lib_id, next_power_ref(), value, "", x, y, pins)


def text_item(text: str, x: float, y: float, size: float = 1.0, bold: bool = False) -> str:
    weight = " bold" if bold else ""
    return f'''  (text "{text}" (at {fmt(x)} {fmt(y)} 0)
    (effects (font (size {size} {size}){weight}) (justify left))
    (uuid "{uid()}")
  )
'''


def box(title: str, x1: float, y1: float, x2: float, y2: float) -> str:
    return f'''  (rectangle (start {fmt(x1)} {fmt(y1)}) (end {fmt(x2)} {fmt(y2)})
    (stroke (width 0.35) (type default))
    (fill (type none))
    (uuid "{uid()}")
  )
  (text "{title}" (at {fmt(x1 + 3)} {fmt(y1 + 6)} 0)
    (effects (font (size 2.2 2.2) bold) (justify left))
    (uuid "{uid()}")
  )
'''


def xy(base: tuple[float, float], dx: float, dy: float) -> tuple[float, float]:
    return (snap(base[0] + dx), snap(base[1] + dy))


def pin_xy(base: tuple[float, float], local_x: float, local_y: float) -> tuple[float, float]:
    """Return sheet coordinates for a KiCad symbol pin local coordinate.

    KiCad symbol pin coordinates use a local Y axis that is visually mirrored
    when the symbol is placed on the schematic sheet. Using this helper keeps
    labels on the actual electrical endpoint instead of the neighboring pin.
    """
    return (snap(base[0] + local_x), snap(base[1] - local_y))


def stub_label(
    items: list[str],
    net: str,
    x: float,
    y: float,
    direction: str,
    length: float = 6.0,
) -> None:
    if direction == "right":
        items.append(wire(x, y, x + length, y))
        items.append(label(net, x + length, y, rot=0))
    elif direction == "left":
        items.append(wire(x, y, x - length, y))
        items.append(label(net, x - length, y, rot=180))
    elif direction == "up":
        items.append(wire(x, y, x, y - length))
        items.append(label(net, x, y - length, rot=90))
    elif direction == "down":
        items.append(wire(x, y, x, y + length))
        items.append(label(net, x, y + length, rot=270))
    else:
        raise ValueError(direction)


def make_sheet() -> None:
    libs = {
        "Espressif:ESP32-C5-WROOM-1": (ESPRESSIF_SYM, "ESP32-C5-WROOM-1"),
        "Connector:USB_C_Receptacle_USB2.0_16P": (SYM / "Connector.kicad_sym", "USB_C_Receptacle_USB2.0_16P"),
        "Connector_Generic:Conn_02x16_Odd_Even": (SYM / "Connector_Generic.kicad_sym", "Conn_02x16_Odd_Even"),
        "Device:C": (SYM / "Device.kicad_sym", "C"),
        "Device:D_TVS": (SYM / "Device.kicad_sym", "D_TVS"),
        "Device:R": (SYM / "Device.kicad_sym", "R"),
        "Interface_USB:CP2102N-Axx-xQFN28": (SYM / "Interface_USB.kicad_sym", "CP2102N-Axx-xQFN28"),
        "LED:WS2812B": (SYM / "LED.kicad_sym", "WS2812B"),
        "Switch:SW_Push": (SYM / "Switch.kicad_sym", "SW_Push"),
        "Transistor_BJT:Q_Dual_NPN_NPN_E1B1C2E2B2C1": (SYM / "Transistor_BJT.kicad_sym", "Q_Dual_NPN_NPN_E1B1C2E2B2C1"),
        "Transistor_FET:Q_NMOS_GSD": (SYM / "Transistor_FET.kicad_sym", "Q_NMOS_GSD"),
        "power:+3V3": (SYM / "power.kicad_sym", "+3V3"),
        "power:+5V": (SYM / "power.kicad_sym", "+5V"),
        "power:GND": (SYM / "power.kicad_sym", "GND"),
    }
    extracted = {
        lib_id: extract_symbol_with_parents(path, symbol_name, lib_id)
        for lib_id, (path, symbol_name) in libs.items()
    }
    pins = {lib_id: pin_numbers(text) for lib_id, text in extracted.items()}
    defs = "\n".join(extracted.values())

    items: list[str] = [
        box("MCU / USB / HEADERS", 10, 10, 285, 190),
        box("USB TO UART", 18, 24, 92, 86),
        box("NATIVE USB", 18, 92, 92, 148),
        box("ESP32-C5-WROOM-1/1U", 100, 24, 196, 100),
        box("BOOT / RESET / AUTO PROGRAM", 100, 108, 196, 180),
        box("RGB LED", 204, 108, 275, 148),
        box("2x16 DEVKIT HEADER", 204, 24, 275, 100),
        text_item("USB VBUS is sensing/input only and does not power the board.", 14, 184, 1.0),
        text_item("Board power comes from the 12V power-supply sheet: +5V and +3V3.", 14, 188, 1.0),
    ]

    # Main parts. References are kept in the 50+ MCU range to avoid clashes with
    # the power and Ethernet sheets.
    uart_usb = (37.0, 57.0)
    native_usb = (37.0, 122.0)
    cp2102 = (76.0, 57.0)
    esp = (150.0, 58.0)
    header = (236.0, 62.0)
    items += [
        symbol_inst("Connector:USB_C_Receptacle_USB2.0_16P", "J50", "USB-C UART", "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", *uart_usb, pins["Connector:USB_C_Receptacle_USB2.0_16P"]),
        symbol_inst("Connector:USB_C_Receptacle_USB2.0_16P", "J51", "USB-C NATIVE", "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", *native_usb, pins["Connector:USB_C_Receptacle_USB2.0_16P"]),
        symbol_inst("Interface_USB:CP2102N-Axx-xQFN28", "U50", "CP2102N-A02-GQFN28", "Package_DFN_QFN:QFN-28-1EP_5x5mm_P0.5mm_EP3.1x3.1mm_ThermalVias", *cp2102, pins["Interface_USB:CP2102N-Axx-xQFN28"]),
        symbol_inst("Espressif:ESP32-C5-WROOM-1", "U51", "ESP32-C5-WROOM-1", "PCM_Espressif:ESP32-C5-WROOM-1", *esp, pins["Espressif:ESP32-C5-WROOM-1"]),
        symbol_inst("Connector_Generic:Conn_02x16_Odd_Even", "J52", "DEVKIT_2x16", "Connector_PinHeader_2.54mm:PinHeader_2x16_P2.54mm_Vertical", *header, pins["Connector_Generic:Conn_02x16_Odd_Even"]),
        symbol_inst("Transistor_BJT:Q_Dual_NPN_NPN_E1B1C2E2B2C1", "U52", "BC847BDW1T1G", "Package_TO_SOT_SMD:SOT-363_SC-70-6", 135, 142, pins["Transistor_BJT:Q_Dual_NPN_NPN_E1B1C2E2B2C1"], unit=1),
        symbol_inst("Transistor_BJT:Q_Dual_NPN_NPN_E1B1C2E2B2C1", "U52", "BC847BDW1T1G", "Package_TO_SOT_SMD:SOT-363_SC-70-6", 168, 142, pins["Transistor_BJT:Q_Dual_NPN_NPN_E1B1C2E2B2C1"], unit=2),
        symbol_inst("Switch:SW_Push", "SW50", "BOOT", "Button_Switch_SMD:SW_SPST_PTS645Sx43SMTR92", 122, 166, pins["Switch:SW_Push"]),
        symbol_inst("Switch:SW_Push", "SW51", "RESET", "Button_Switch_SMD:SW_SPST_PTS645Sx43SMTR92", 172, 166, pins["Switch:SW_Push"]),
        symbol_inst("Transistor_FET:Q_NMOS_GSD", "Q50", "LBSS138LT1G", "Package_TO_SOT_SMD:SOT-23", 230, 130, pins["Transistor_FET:Q_NMOS_GSD"]),
        symbol_inst("LED:WS2812B", "D56", "WS2812B", "LED_SMD:LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm", 256, 130, pins["LED:WS2812B"]),
    ]

    # Passives and ESD protection from the DevKitC reference.
    passives = [
        ("R50", "5.1k", 24, 38), ("R51", "5.1k", 30, 38),
        ("R52", "5.1k", 24, 104), ("R53", "5.1k", 30, 104),
        ("R54", "33", 83, 112), ("R55", "33", 83, 118),
        ("R56", "10k", 122, 120), ("R57", "10k", 172, 120),
        ("R58", "0", 126, 142), ("R59", "0", 159, 142),
        ("R60", "10k", 122, 152), ("R61", "10k", 172, 152),
        ("R62", "0", 218, 130), ("R63", "10k", 230, 120),
        ("R64", "10k", 230, 140), ("R65", "0", 244, 130),
        ("R66", "10k", 124, 38),
    ]
    caps = [
        ("C50", "10uF", 72, 34), ("C51", "100nF", 78, 34),
        ("C52", "10uF", 122, 38), ("C53", "100nF", 128, 38),
        ("C54", "100nF NC", 122, 174), ("C55", "100nF NC", 172, 174),
        ("C56", "10uF", 72, 100), ("C57", "100nF", 78, 100),
        ("C58", "100nF", 76, 88), ("C59", "100nF", 76, 25),
    ]
    tvs = [
        ("D50", "UART_VBUS", 82, 48), ("D51", "UART_DN", 82, 56), ("D52", "UART_DP", 82, 64),
        ("D53", "NATIVE_VBUS", 82, 112), ("D54", "NATIVE_DN_RAW", 82, 120), ("D55", "NATIVE_DP_RAW", 82, 128),
    ]
    for ref, value, x, y in passives:
        items.append(symbol_inst("Device:R", ref, value, "Resistor_SMD:R_0603_1608Metric", x, y, pins["Device:R"]))
    for ref, value, x, y in caps:
        items.append(symbol_inst("Device:C", ref, value, "Capacitor_SMD:C_0603_1608Metric", x, y, pins["Device:C"]))
    for ref, value, x, y in tvs:
        items.append(symbol_inst("Device:D_TVS", ref, "LESD5D5.0CT1G", "Diode_SMD:D_SOD-523", x, y, pins["Device:D_TVS"]))

    # USB-C UART nets. Duplicated USB-C pins are intentionally given the same
    # labels so both reversible plug orientations are electrically defined.
    for net, dx, dy in [
        ("UART_VBUS", 15.24, 15.24), ("UART_CC1", 15.24, 10.16), ("UART_CC2", 15.24, 7.62),
        ("UART_DN", 15.24, 2.54), ("UART_DN", 15.24, 0), ("UART_DP", 15.24, -2.54),
        ("UART_DP", 15.24, -5.08),
    ]:
        stub_label(items, net, *pin_xy(uart_usb, dx, dy), "right")
    for net, dx, dy in [("GND", 0, -22.86), ("GND", -7.62, -22.86)]:
        stub_label(items, net, *pin_xy(uart_usb, dx, dy), "down")

    # USB-C native nets.
    for net, dx, dy in [
        ("NATIVE_VBUS", 15.24, 15.24), ("NATIVE_CC1", 15.24, 10.16), ("NATIVE_CC2", 15.24, 7.62),
        ("NATIVE_DN_RAW", 15.24, 2.54), ("NATIVE_DN_RAW", 15.24, 0),
        ("NATIVE_DP_RAW", 15.24, -2.54), ("NATIVE_DP_RAW", 15.24, -5.08),
    ]:
        stub_label(items, net, *pin_xy(native_usb, dx, dy), "right")
    for net, dx, dy in [("GND", 0, -22.86), ("GND", -7.62, -22.86)]:
        stub_label(items, net, *pin_xy(native_usb, dx, dy), "down")

    # CP2102N labels.
    cp_labels = [
        ("UART_VBUS", -12.7, 15.24), ("UART_DN", -12.7, 12.7), ("UART_DP", -12.7, 10.16),
        ("UART_VBUS", -2.54, 33.02), ("CP2102_VDD", 0, 33.02), ("GND", 0, -33.02),
        ("RX0", 12.7, 27.94), ("TX0", 12.7, 25.4), ("RTS", 12.7, 22.86), ("DTR", 12.7, 15.24),
    ]
    for net, dx, dy in cp_labels:
        if dx > 0:
            stub_label(items, net, *pin_xy(cp2102, dx, dy), "right", length=2.0)
        elif dy > 25:
            stub_label(items, net, *pin_xy(cp2102, dx, dy), "up", length=2.0)
        elif dy < -25:
            stub_label(items, net, *pin_xy(cp2102, dx, dy), "down", length=2.0)
        else:
            stub_label(items, net, *pin_xy(cp2102, dx, dy), "left", length=2.0)

    # ESP32-C5 module labels.
    esp_labels = [
        ("+3V3", 0, 25.4), ("GND", 0, -22.86), ("CHIP_PU", -30.48, 20.32),
        ("GPIO2", -30.48, 12.7), ("GPIO3", -30.48, 10.16), ("GPIO5", -30.48, 7.62),
        ("GPIO4", -30.48, 5.08), ("GPIO0", -30.48, 2.54), ("GPIO1", -30.48, 0),
        ("GPIO6", -30.48, -2.54), ("GPIO7", -30.48, -5.08), ("GPIO8", -30.48, -10.16),
        ("GPIO9", -30.48, -12.7), ("GPIO10", -30.48, -15.24),
        ("RX0", 30.48, 20.32), ("TX0", 30.48, 17.78), ("NATIVE_DN", 30.48, 12.7),
        ("NATIVE_DP", 30.48, 10.16), ("GPIO28", 30.48, 5.08), ("GPIO27", 30.48, 2.54),
        ("GPIO15", 30.48, 0), ("GPIO23", 30.48, -2.54), ("GPIO24", 30.48, -5.08),
        ("GPIO25", 30.48, -7.62), ("GPIO26", 30.48, -10.16),
    ]
    for net, dx, dy in esp_labels:
        if dx > 0:
            stub_label(items, net, *pin_xy(esp, dx, dy), "right")
        elif dx < 0:
            stub_label(items, net, *pin_xy(esp, dx, dy), "left")
        elif dy > 20:
            stub_label(items, net, *pin_xy(esp, dx, dy), "up")
        else:
            stub_label(items, net, *pin_xy(esp, dx, dy), "down")

    # Header labels, matching a single 2x16 DevKit-style connector.
    left_header = [
        "+3V3", "CHIP_PU", "GPIO2", "GPIO3", "GPIO0", "GPIO1", "GPIO6", "GPIO7",
        "GPIO8", "GPIO9", "GPIO10", "GPIO26", "GPIO25", "+5V", "GND", "GND",
    ]
    right_header = [
        "GND", "TX0", "RX0", "GPIO24", "GPIO23", "GPIO15", "GPIO27", "GPIO4",
        "GPIO5", "GPIO28", "NATIVE_DP", "NATIVE_DN", "NATIVE_VBUS", "NATIVE_VBUS", "GND", "NC",
    ]
    for idx, net in enumerate(left_header):
        items.append(label(net, header[0] - 5.08, header[1] + 17.78 - idx * 2.54))
    for idx, net in enumerate(right_header):
        items.append(label(net, header[0] + 7.62, header[1] + 17.78 - idx * 2.54, rot=180))

    # Passive pin labels. These define the intended nets without long wires.
    passive_labels = {
        "R50": ("UART_CC1", "GND"), "R51": ("UART_CC2", "GND"),
        "R52": ("NATIVE_CC1", "GND"), "R53": ("NATIVE_CC2", "GND"),
        "R54": ("NATIVE_DN_RAW", "NATIVE_DN"), "R55": ("NATIVE_DP_RAW", "NATIVE_DP"),
        "R56": ("+3V3", "CHIP_PU"), "R57": ("+3V3", "GPIO28"),
        "R58": ("DTR", "U52A_BASE"), "R59": ("RTS", "U52B_BASE"),
        "R60": ("+3V3", "GPIO28"), "R61": ("+3V3", "CHIP_PU"),
        "R62": ("GPIO27", "Q50_GATE"), "R63": ("+5V", "RGB_CTRL"),
        "R64": ("GND", "GPIO27"), "R65": ("RGB_CTRL", "WS2812_DIN"),
        "R66": ("+3V3", "CHIP_PU"),
    }
    cap_labels = {
        "C50": ("UART_VBUS", "GND"), "C51": ("UART_VBUS", "GND"),
        "C52": ("+3V3", "GND"), "C53": ("+3V3", "GND"),
        "C54": ("GPIO28", "GND"), "C55": ("CHIP_PU", "GND"),
        "C56": ("NATIVE_VBUS", "GND"), "C57": ("NATIVE_VBUS", "GND"),
        "C58": ("CP2102_VDD", "GND"), "C59": ("CP2102_VDD", "GND"),
    }
    diode_labels = {ref: (net, "GND") for ref, net, _, _ in tvs}
    ref_positions = {ref: (x, y) for ref, _, x, y in passives + caps + tvs}
    for ref, (top, bottom) in passive_labels.items():
        x, y = ref_positions[ref]
        stub_label(items, top, snap(x), snap(y) - 3.81, "up", length=3.81)
        stub_label(items, bottom, snap(x), snap(y) + 3.81, "down", length=3.81)
    for ref, (top, bottom) in cap_labels.items():
        x, y = ref_positions[ref]
        stub_label(items, top, snap(x), snap(y) - 3.81, "up", length=3.81)
        stub_label(items, bottom, snap(x), snap(y) + 3.81, "down", length=3.81)
    for ref, (left, right) in diode_labels.items():
        x, y = ref_positions[ref]
        stub_label(items, left, snap(x) - 3.81, snap(y), "left", length=3.81)
        stub_label(items, right, snap(x) + 3.81, snap(y), "right", length=3.81)

    # Auto-program transistor pins. Unit A drives CHIP_PU, unit B drives GPIO28.
    for net, x, y, rot in [
        ("U52A_BASE", 129.92, 142, 0), ("CHIP_PU", 137.54, 136.92, 90), ("GND", 137.54, 147.08, 270),
        ("U52B_BASE", 162.92, 142, 0), ("GPIO28", 170.54, 136.92, 90), ("GND", 170.54, 147.08, 270),
        ("GPIO28", 116.92, 166, 0), ("GND", 127.08, 166, 180),
        ("CHIP_PU", 166.92, 166, 0), ("GND", 177.08, 166, 180),
    ]:
        items.append(label(net, x, y, rot=rot))

    # RGB pins and power symbols.
    for net, x, y, rot in [
        ("Q50_GATE", 224.92, 130, 0), ("RGB_CTRL", 232.54, 124.92, 90), ("GPIO27", 232.54, 135.08, 270),
        ("WS2812_DIN", 248.38, 130, 0), ("+5V", 256, 122.38, 90), ("GND", 256, 137.62, 270),
    ]:
        items.append(label(net, x, y, rot=rot))

    # Explicitly mark unused pins from the reference design. This keeps ERC
    # useful without adding dummy labels to nets that are intentionally unused.
    for base, local_points in [
        (uart_usb, [(15.24, -12.7), (15.24, -15.24)]),  # SBU1/SBU2
        (native_usb, [(15.24, -12.7), (15.24, -15.24)]),  # SBU1/SBU2
        (
            cp2102,
            [
                (-12.7, 27.94),  # RST
                (12.7, 20.32), (12.7, 17.78), (12.7, 12.7), (12.7, 10.16),
                (12.7, 5.08), (12.7, 2.54), (12.7, -2.54), (12.7, -5.08),
                (12.7, -7.62), (12.7, -10.16), (12.7, -12.7), (12.7, -15.24),
                (12.7, -17.78), (12.7, -22.86), (12.7, -25.4), (12.7, -27.94),
            ],
        ),
        (header, [(-5.08, -20.32), (7.62, -20.32)]),  # 2x16 spare pins 31/32
        ((256.0, 130.0), [(7.62, 0)]),  # WS2812 DOUT
    ]:
        for local_x, local_y in local_points:
            items.append(no_connect(*pin_xy(base, local_x, local_y)))

    MCU_SCH.write_text(
        f'''(kicad_sch
  (version 20250114)
  (generator "eeschema")
  (generator_version "9.0")
  (uuid "52e2cccf-63fa-4f53-a7c2-5e76c0ece50c")
  (paper "A3")
  (lib_symbols
{defs}
  )
{''.join(items)}
  (embedded_fonts no)
)
'''
    )


def find_block_end(text: str, start: int) -> int:
    depth = 0
    in_string = False
    escaped = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i + 1
    raise RuntimeError("Unterminated schematic block")


def ensure_root_sheet_instances(text: str) -> str:
    out: list[str] = []
    pos = 0
    page = 2
    instance_rows = ['\t\t(path "/"', '\t\t\t(page "1")', '\t\t)']
    while True:
        match = re.search(r"\n\t\(sheet\s", text[pos:])
        if not match:
            out.append(text[pos:])
            break
        start = pos + match.start() + 1
        out.append(text[pos:start])
        end = find_block_end(text, start)
        block = text[start:end]
        uuid_match = re.search(r'\(uuid "([^"]+)"\)', block)
        if uuid_match:
            sheet_uuid = uuid_match.group(1)
            instance_rows.extend([f'\t\t(path "/{sheet_uuid}"', f'\t\t\t(page "{page}")', '\t\t)'])
        out.append(block)
        pos = end
        page += 1

    text = "".join(out)
    replacement = "\t(sheet_instances\n" + "\n".join(instance_rows) + "\n\t)"
    idx = text.find("\n\t(sheet_instances")
    if idx < 0:
        return text.replace("\n\t(embedded_fonts no)", f"\n{replacement}\n\t(embedded_fonts no)")
    start = idx + 1
    end = find_block_end(text, start)
    return text[:start] + replacement + text[end:]


def update_root_sheet() -> None:
    text = ROOT_SCH.read_text()
    text = text.replace('"MAIN MCU"', '"MCU / USB / HEADERS"')
    text = ensure_root_sheet_instances(text)
    ROOT_SCH.write_text(text)


if __name__ == "__main__":
    make_sheet()
    update_root_sheet()
    print(f"Updated {MCU_SCH}")
    print(f"Updated {ROOT_SCH}")
