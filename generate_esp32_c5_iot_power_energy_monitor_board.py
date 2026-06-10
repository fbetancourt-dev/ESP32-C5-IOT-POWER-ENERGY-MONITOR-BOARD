#!/usr/bin/env python3
import re
from pathlib import Path
from uuid import uuid4

import pcbnew


ROOT = Path(__file__).resolve().parent
PROJECT_NAME = "ESP32-C5-IOT-POWER-ENERGY-MONITOR-BOARD"
PROJECT_TITLE = "ESP32-C5 IoT Power Energy Monitor Board"
PROJECT = ROOT / f"{PROJECT_NAME}.kicad_pro"
SCHEMATIC = ROOT / f"{PROJECT_NAME}.kicad_sch"
POWER_SHEET = ROOT / "power-supply.kicad_sch"
BOARD = ROOT / f"{PROJECT_NAME}.kicad_pcb"
STATUS = ROOT / "pcb-status.md"
FP = Path("/snap/kicad/22/usr/share/kicad/footprints")
SYM = Path("/snap/kicad/22/usr/share/kicad/symbols")


def uid() -> str:
    return str(uuid4())


def mm(v: float) -> int:
    return pcbnew.FromMM(v)


def vec(x: float, y: float) -> pcbnew.VECTOR2I:
    return pcbnew.VECTOR2I(mm(x), mm(y))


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
                symbol = symbol.replace(marker, f'(symbol "{lib_id}"', 1)
                if ":" in lib_id:
                    lib_prefix = lib_id.split(":", 1)[0]
                    symbol = re.sub(
                        r'\(extends "([^":]+)"\)',
                        lambda m: f'(extends "{lib_prefix}:{m.group(1)}")',
                        symbol,
                    )
                return symbol
    raise RuntimeError(f"Unbalanced symbol {symbol_name} in {lib_file}")


def pin_numbers(symbol_text: str) -> list[str]:
    seen = set()
    pins = []
    for number in re.findall(r'\(number "([^"]+)"', symbol_text):
        if number not in seen:
            seen.add(number)
            pins.append(number)
    return pins


def instance_pins(lib_id: str, extracted: dict[str, str]) -> list[str]:
    pins = pin_numbers(extracted[lib_id])
    if pins:
        return pins
    match = re.search(r'\(extends "([^"]+)"\)', extracted[lib_id])
    if match and match.group(1) in extracted:
        return pin_numbers(extracted[match.group(1)])
    return pins


def symbol_inst(lib_id: str, ref: str, value: str, footprint: str, x: float, y: float, pins: list[str]) -> str:
    pin_rows = "\n".join(f'    (pin "{number}" (uuid "{uid()}"))' for number in pins)
    if lib_id.startswith("Device:"):
        ref_x, ref_y = x - 2.5, y - 5.0
        val_x, val_y = x + 2.5, y + 5.0
        field_size = 1.0
    elif lib_id.startswith("Switch:"):
        ref_x, ref_y = x - 4.0, y - 6.0
        val_x, val_y = x + 4.0, y + 6.0
        field_size = 1.0
    else:
        ref_x, ref_y = x, y - 12.7
        val_x, val_y = x, y + 12.7
        field_size = 1.27
    return f'''  (symbol (lib_id "{lib_id}") (at {x} {y} 0) (unit 1)
    (in_bom yes) (on_board yes) (dnp no)
    (uuid "{uid()}")
    (property "Reference" "{ref}" (at {ref_x} {ref_y} 0)
      (effects (font (size {field_size} {field_size})))
    )
    (property "Value" "{value}" (at {val_x} {val_y} 0)
      (effects (font (size {field_size} {field_size})))
    )
    (property "Footprint" "{footprint}" (at {x} {y} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
{pin_rows}
  )
'''


def block_title(text: str, x: float, y: float) -> str:
    return f'''  (text "{text}" (at {x} {y} 0)
    (effects (font (size 2.2 2.2) bold) (justify left bottom))
    (uuid "{uid()}")
  )
'''


def block_box(title: str, x1: float, y1: float, x2: float, y2: float) -> str:
    return f'''  (rectangle (start {x1} {y1}) (end {x2} {y2})
    (stroke (width 0.35) (type default))
    (fill (type none))
    (uuid "{uid()}")
  )
  (text "{title}" (at {x1 + 3} {y1 + 7} 0)
    (effects (font (size 3.2 3.2) bold) (justify left bottom))
    (uuid "{uid()}")
  )
'''


def note(text: str, x: float, y: float, size: float = 1.2) -> str:
    return f'''  (text "{text}" (at {x} {y} 0)
    (effects (font (size {size} {size})) (justify left bottom))
    (uuid "{uid()}")
  )
'''


def label(text: str, x: float, y: float) -> str:
    return f'''  (global_label "{text}" (shape input) (at {x} {y} 0)
    (effects (font (size 1.0 1.0)) (justify left bottom))
    (uuid "{uid()}")
  )
'''


def hierarchical_label(text: str, shape: str, x: float, y: float, orientation: float = 0) -> str:
    return f'''  (hierarchical_label "{text}" (shape {shape}) (at {x} {y} {orientation})
    (effects (font (size 1.0 1.0)) (justify left bottom))
    (uuid "{uid()}")
  )
'''


def wire(x1: float, y1: float, x2: float, y2: float) -> str:
    return f'''  (wire (pts (xy {x1} {y1}) (xy {x2} {y2}))
    (stroke (width 0) (type default))
    (uuid "{uid()}")
  )
'''


def sheet_symbol(
    name: str,
    filename: str,
    x: float,
    y: float,
    w: float,
    h: float,
    pins: list[tuple[str, str, float, float, float]],
    sheet_uuid: str,
    page: str = "1",
) -> str:
    pin_rows = "\n".join(
        f'''    (pin "{pin_name}" {pin_type} (at {pin_x} {pin_y} {pin_orientation})
      (effects (font (size 1.0 1.0)) (justify left))
      (uuid "{uid()}")
    )'''
        for pin_name, pin_type, pin_x, pin_y, pin_orientation in pins
    )
    return f'''  (sheet (at {x} {y}) (size {w} {h})
    (stroke (width 0.35) (type default))
    (fill (color 0 0 0 0.0000))
    (uuid "{sheet_uuid}")
    (property "Sheetname" "{name}" (at {x} {y - 1.27} 0)
      (effects (font (size 1.27 1.27)) (justify left bottom))
    )
    (property "Sheetfile" "{filename}" (at {x} {y + h + 1.27} 0)
      (effects (font (size 1.27 1.27)) (justify left top))
    )
{pin_rows}
    (instances
      (project "{PROJECT_NAME}"
        (path "/{sheet_uuid}"
          (page "{page}")
        )
      )
    )
  )
'''


def item_first_x(item: str) -> float | None:
    match = re.search(r'\((?:at|xy|start|end)\s+(-?\d+(?:\.\d+)?)\s+', item)
    if not match:
        return None
    return float(match.group(1))


def item_first_xy(item: str) -> tuple[float, float] | None:
    match = re.search(r'\((?:at|xy|start|end)\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)', item)
    if not match:
        return None
    return float(match.group(1)), float(match.group(2))


def item_is_power_block(item: str) -> bool:
    x = item_first_x(item)
    return x is not None and x >= 290


def in_box(item: str, box: tuple[float, float, float, float]) -> bool:
    xy = item_first_xy(item)
    if xy is None:
        return False
    x, y = xy
    x1, y1, x2, y2 = box
    return x1 <= x <= x2 and y1 <= y <= y2


def schematic():
    library_symbols = {
        "RF_Module:ESP32-S3-WROOM-1": (SYM / "RF_Module.kicad_sym", "ESP32-S3-WROOM-1"),
        "Interface_Ethernet:W5500": (SYM / "Interface_Ethernet.kicad_sym", "W5500"),
        "Connector:RJ45_Hanrun_HR911105A_Horizontal": (SYM / "Connector.kicad_sym", "RJ45_Hanrun_HR911105A_Horizontal"),
        "Connector:USB_C_Receptacle_USB2.0_16P": (SYM / "Connector.kicad_sym", "USB_C_Receptacle_USB2.0_16P"),
        "Connector:Micro_SD_Card": (SYM / "Connector.kicad_sym", "Micro_SD_Card"),
        "Regulator_Linear:AP2204K-1.5": (SYM / "Regulator_Linear.kicad_sym", "AP2204K-1.5"),
        "Device:Crystal": (SYM / "Device.kicad_sym", "Crystal"),
        "Device:C": (SYM / "Device.kicad_sym", "C"),
        "Device:L": (SYM / "Device.kicad_sym", "L"),
        "Device:R": (SYM / "Device.kicad_sym", "R"),
        "Device:LED": (SYM / "Device.kicad_sym", "LED"),
        "Device:Polyfuse": (SYM / "Device.kicad_sym", "Polyfuse"),
        "Device:D_TVS": (SYM / "Device.kicad_sym", "D_TVS"),
        "Device:D_Zener": (SYM / "Device.kicad_sym", "D_Zener"),
        "Device:Q_PMOS": (SYM / "Device.kicad_sym", "Q_PMOS"),
        "Switch:SW_Push": (SYM / "Switch.kicad_sym", "SW_Push"),
        "Connector:TestPoint": (SYM / "Connector.kicad_sym", "TestPoint"),
        "Connector_Generic:Conn_01x02": (SYM / "Connector_Generic.kicad_sym", "Conn_01x02"),
        "Connector_Generic:Conn_01x20": (SYM / "Connector_Generic.kicad_sym", "Conn_01x20"),
        "Regulator_Switching:AP63200WU": (SYM / "Regulator_Switching.kicad_sym", "AP63200WU"),
        "power:PWR_FLAG": (SYM / "power.kicad_sym", "PWR_FLAG"),
    }
    extracted = {lib_id: extract_symbol(path, symbol, lib_id) for lib_id, (path, symbol) in library_symbols.items()}
    defs = "\n".join(extracted.values())
    instances = [
        symbol_inst("RF_Module:ESP32-S3-WROOM-1", "U1", "ESP32-S3-WROOM-1", "RF_Module:ESP32-S3-WROOM-1", 72, 75, instance_pins("RF_Module:ESP32-S3-WROOM-1", extracted)),
        symbol_inst("Interface_Ethernet:W5500", "U4", "W5500", "Package_QFP:LQFP-48_7x7mm_P0.5mm", 190, 82, instance_pins("Interface_Ethernet:W5500", extracted)),
        symbol_inst("Connector:USB_C_Receptacle_USB2.0_16P", "J1", "USB-C", "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", 48, 165, instance_pins("Connector:USB_C_Receptacle_USB2.0_16P", extracted)),
        symbol_inst("Regulator_Linear:AP2204K-1.5", "U3", "AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5", 98, 165, instance_pins("Regulator_Linear:AP2204K-1.5", extracted)),
        symbol_inst("Connector:Micro_SD_Card", "TF1", "microSD", "Connector_Card:microSD_HC_Hirose_DM3D-SF", 150, 165, instance_pins("Connector:Micro_SD_Card", extracted)),
        symbol_inst("Connector:RJ45_Hanrun_HR911105A_Horizontal", "J5", "HR911105A", "Connector_RJ:RJ45_Hanrun_HR911105A_Horizontal", 205, 170, instance_pins("Connector:RJ45_Hanrun_HR911105A_Horizontal", extracted)),
        symbol_inst("Device:Crystal", "Q2", "25MHz", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", 160, 110, instance_pins("Device:Crystal", extracted)),
        symbol_inst("Switch:SW_Push", "SW1", "RESET", "Button_Switch_SMD:SW_SPST_PTS645Sx43SMTR92", 48, 238, instance_pins("Switch:SW_Push", extracted)),
        symbol_inst("Switch:SW_Push", "SW2", "BOOT", "Button_Switch_SMD:SW_SPST_PTS645Sx43SMTR92", 78, 238, instance_pins("Switch:SW_Push", extracted)),
        symbol_inst("Connector_Generic:Conn_01x20", "J3", "GPIO-L", "Connector_PinHeader_2.54mm:PinHeader_1x20_P2.54mm_Vertical_SMD_Pin1Left", 150, 250, instance_pins("Connector_Generic:Conn_01x20", extracted)),
        symbol_inst("Connector_Generic:Conn_01x20", "J4", "GPIO-R", "Connector_PinHeader_2.54mm:PinHeader_1x20_P2.54mm_Vertical_SMD_Pin1Right", 205, 250, instance_pins("Connector_Generic:Conn_01x20", extracted)),
        symbol_inst("Device:R", "R1", "10k EN pull-up", "Resistor_SMD:R_0603_1608Metric", 104, 238, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R2", "10k BOOT pull-up", "Resistor_SMD:R_0603_1608Metric", 126, 238, instance_pins("Device:R", extracted)),
        symbol_inst("Device:C", "C1", "10u 5V", "Capacitor_SMD:C_0603_1608Metric", 48, 198, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C2", "10u 3V3", "Capacitor_SMD:C_0603_1608Metric", 98, 198, instance_pins("Device:C", extracted)),
        symbol_inst("Device:R", "R33", "5k1 CC1", "Resistor_SMD:R_0603_1608Metric", 66, 165, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R34", "5k1 CC2", "Resistor_SMD:R_0603_1608Metric", 74, 165, instance_pins("Device:R", extracted)),
        symbol_inst("Device:L", "L1", "15uH/1A ferrite/bead", "Inductor_SMD:L_0603_1608Metric", 160, 38, instance_pins("Device:L", extracted)),
        symbol_inst("Device:C", "C9", "10u VDD", "Capacitor_SMD:C_0603_1608Metric", 145, 48, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C10", "100n VDD", "Capacitor_SMD:C_0603_1608Metric", 153, 48, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C11", "1u 3V3A", "Capacitor_SMD:C_0603_1608Metric", 165, 48, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C12", "1u 3V3A", "Capacitor_SMD:C_0603_1608Metric", 173, 48, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C13", "1u 3V3A", "Capacitor_SMD:C_0603_1608Metric", 181, 48, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C14", "1u 3V3A", "Capacitor_SMD:C_0603_1608Metric", 189, 48, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C15", "1u 3V3A", "Capacitor_SMD:C_0603_1608Metric", 197, 48, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C16", "1u 3V3A", "Capacitor_SMD:C_0603_1608Metric", 205, 48, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C17", "100n 3V3A", "Capacitor_SMD:C_0603_1608Metric", 213, 48, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C18", "10n 1V2O", "Capacitor_SMD:C_0603_1608Metric", 225, 48, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C19", "4u7 1V2O", "Capacitor_SMD:C_0603_1608Metric", 233, 48, instance_pins("Device:C", extracted)),
        symbol_inst("Device:R", "R21", "33 TXN", "Resistor_SMD:R_0603_1608Metric", 225, 68, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R22", "33 TXP", "Resistor_SMD:R_0603_1608Metric", 225, 75, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R23", "33 RXN", "Resistor_SMD:R_0603_1608Metric", 225, 82, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R24", "33 RXP", "Resistor_SMD:R_0603_1608Metric", 225, 89, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R14", "1M XTAL", "Resistor_SMD:R_0603_1608Metric", 152, 110, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R19", "10k RST", "Resistor_SMD:R_0603_1608Metric", 170, 104, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R20", "10k INT", "Resistor_SMD:R_0603_1608Metric", 170, 111, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R25", "12.4 1%", "Resistor_SMD:R_0603_1608Metric", 246, 76, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R26", "50", "Resistor_SMD:R_0603_1608Metric", 246, 83, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R27", "50", "Resistor_SMD:R_0603_1608Metric", 246, 90, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R28", "50", "Resistor_SMD:R_0603_1608Metric", 246, 97, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R29", "50", "Resistor_SMD:R_0603_1608Metric", 246, 104, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R30", "1k", "Resistor_SMD:R_0603_1608Metric", 246, 111, instance_pins("Device:R", extracted)),
        symbol_inst("Device:C", "C20", "10n", "Capacitor_SMD:C_0603_1608Metric", 264, 76, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C21", "22n", "Capacitor_SMD:C_0603_1608Metric", 264, 83, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C22", "6.8n", "Capacitor_SMD:C_0603_1608Metric", 264, 90, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C23", "6.8n", "Capacitor_SMD:C_0603_1608Metric", 264, 97, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C24", "1n", "Capacitor_SMD:C_0603_1608Metric", 264, 104, instance_pins("Device:C", extracted)),
        symbol_inst("Device:R", "R31", "2k2 ACTLED", "Resistor_SMD:R_0603_1608Metric", 260, 178, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R32", "2k2 LINKLED", "Resistor_SMD:R_0603_1608Metric", 260, 162, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R11", "10k PMODE0", "Resistor_SMD:R_0603_1608Metric", 170, 78, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R12", "10k PMODE1", "Resistor_SMD:R_0603_1608Metric", 170, 85, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R13", "10k PMODE2", "Resistor_SMD:R_0603_1608Metric", 170, 92, instance_pins("Device:R", extracted)),
        symbol_inst("Connector_Generic:Conn_01x02", "J10", "VIN_12V", "TerminalBlock:TerminalBlock_MaiXu_MX126-5.0-02P_1x02_P5.00mm", 300, 48, instance_pins("Connector_Generic:Conn_01x02", extracted)),
        symbol_inst("Device:Polyfuse", "F2", "PTC 2.6A hold", "Fuse:Fuse_2920_7451Metric", 318, 45, instance_pins("Device:Polyfuse", extracted)),
        symbol_inst("Device:Q_PMOS", "Q3", "P-MOS reverse protection", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", 336, 45, instance_pins("Device:Q_PMOS", extracted)),
        symbol_inst("Device:R", "R40", "100k gate pull-down", "Resistor_SMD:R_0603_1608Metric", 331, 64, instance_pins("Device:R", extracted)),
        symbol_inst("Device:D_Zener", "D10", "12V gate clamp", "Diode_SMD:D_SOD-123", 344, 64, instance_pins("Device:D_Zener", extracted)),
        symbol_inst("Device:D_TVS", "D11", "SMAJ18A TVS", "Diode_SMD:D_SMA", 358, 64, instance_pins("Device:D_TVS", extracted)),
        symbol_inst("Device:C", "C40", "220uF 35V bulk", "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm", 372, 64, instance_pins("Device:C", extracted)),
        symbol_inst("Connector:TestPoint", "TP10", "TP_VIN_12V", "TestPoint:TestPoint_Pad_D1.5mm", 304, 76, instance_pins("Connector:TestPoint", extracted)),
        symbol_inst("Connector:TestPoint", "TP11", "TP_12V_PROTECTED", "TestPoint:TestPoint_Pad_D1.5mm", 372, 76, instance_pins("Connector:TestPoint", extracted)),
        symbol_inst("Connector:TestPoint", "TP14", "TP_GND", "TestPoint:TestPoint_Pad_D1.5mm", 402, 76, instance_pins("Connector:TestPoint", extracted)),
        symbol_inst("Regulator_Switching:AP63200WU", "U10", "AP63205WU-7", "Package_TO_SOT_SMD:TSOT-23-6", 332, 112, instance_pins("Regulator_Switching:AP63200WU", extracted)),
        symbol_inst("Device:C", "C41", "10uF 25V", "Capacitor_SMD:C_0805_2012Metric", 304, 102, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C42", "100nF 25V", "Capacitor_SMD:C_0603_1608Metric", 312, 102, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C43", "100nF BOOT", "Capacitor_SMD:C_0603_1608Metric", 355, 112, instance_pins("Device:C", extracted)),
        symbol_inst("Device:L", "L10", "4.7uH >=3A", "Inductor_SMD:L_Bourns_SRN6045TA", 365, 102, instance_pins("Device:L", extracted)),
        symbol_inst("Device:C", "C44", "22uF 10V", "Capacitor_SMD:C_0805_2012Metric", 382, 108, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C45", "22uF 10V", "Capacitor_SMD:C_0805_2012Metric", 390, 108, instance_pins("Device:C", extracted)),
        symbol_inst("Device:R", "R41", "100k EN pull-up", "Resistor_SMD:R_0603_1608Metric", 308, 122, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R42", "0R +5V link", "Resistor_SMD:R_0603_1608Metric", 402, 102, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R43", "2.2k", "Resistor_SMD:R_0603_1608Metric", 402, 122, instance_pins("Device:R", extracted)),
        symbol_inst("Device:LED", "D12", "+5V LED", "LED_SMD:LED_0603_1608Metric", 412, 122, instance_pins("Device:LED", extracted)),
        symbol_inst("Connector:TestPoint", "TP12", "TP_5V", "TestPoint:TestPoint_Pad_D1.5mm", 412, 102, instance_pins("Connector:TestPoint", extracted)),
        symbol_inst("Regulator_Switching:AP63200WU", "U11", "AP63203WU-7", "Package_TO_SOT_SMD:TSOT-23-6", 332, 172, instance_pins("Regulator_Switching:AP63200WU", extracted)),
        symbol_inst("Device:C", "C46", "10uF 25V", "Capacitor_SMD:C_0805_2012Metric", 304, 162, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C47", "100nF 25V", "Capacitor_SMD:C_0603_1608Metric", 312, 162, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C48", "100nF BOOT", "Capacitor_SMD:C_0603_1608Metric", 355, 172, instance_pins("Device:C", extracted)),
        symbol_inst("Device:L", "L11", "3.9uH >=3A", "Inductor_SMD:L_Bourns_SRN6045TA", 365, 162, instance_pins("Device:L", extracted)),
        symbol_inst("Device:C", "C49", "22uF 10V", "Capacitor_SMD:C_0805_2012Metric", 382, 168, instance_pins("Device:C", extracted)),
        symbol_inst("Device:C", "C50", "22uF 10V", "Capacitor_SMD:C_0805_2012Metric", 390, 168, instance_pins("Device:C", extracted)),
        symbol_inst("Device:R", "R44", "100k EN pull-up", "Resistor_SMD:R_0603_1608Metric", 308, 182, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R45", "0R +3V3 link", "Resistor_SMD:R_0603_1608Metric", 402, 162, instance_pins("Device:R", extracted)),
        symbol_inst("Device:R", "R46", "2.2k", "Resistor_SMD:R_0603_1608Metric", 402, 182, instance_pins("Device:R", extracted)),
        symbol_inst("Device:LED", "D13", "+3V3 LED", "LED_SMD:LED_0603_1608Metric", 412, 182, instance_pins("Device:LED", extracted)),
        symbol_inst("Connector:TestPoint", "TP13", "TP_3V3", "TestPoint:TestPoint_Pad_D1.5mm", 412, 162, instance_pins("Connector:TestPoint", extracted)),
    ]

    note_items = [
            block_box("MAIN MCU", 20, 25, 125, 125),
            block_box("ETHERNET IC + XTAL", 140, 25, 280, 135),
            block_box("TYPE-C / POWER", 20, 135, 120, 215),
            block_box("MICRO SD", 130, 135, 190, 215),
            block_box("RJ45 / MAGNETICS", 140, 145, 280, 215),
            block_box("RESET / BOOT", 20, 225, 135, 275),
            block_box("GPIO HEADERS / PICO", 145, 225, 280, 280),
            block_box("12V POWER SUPPLY", 290, 25, 418, 215),
            note("MCU integration: USB_D_N/P, ETH SPI/control, SD SPI, EN/BOOT, 3V3/GND.", 26, 118),
            note("W5500 local wiring: 3V3A bead, decoupling caps, PMODE pullups, 25MHz crystal, 33R TX/RX series, 1V2O/EXRES/TOCAP support.", 146, 128),
            note("USB-C VBUS -> 5V -> AP2112K-3.3 -> 3V3 and 3V3A.", 26, 208),
            note("microSD SPI: SD_MISO=GPIO5, SD_MOSI=GPIO6, SD_SCLK=GPIO7, SD_CS=GPIO42.", 134, 208),
            note("RJ45 mapping uses KiCad HR911105A: TXP/TXN/RXP/RXN plus LINK/ACT LEDs.", 146, 208),
            note("Libraries: official KiCad 9 symbols/footprints from /snap/kicad/22/usr/share/kicad; custom libraries are not used in this pass.", 20, 287),
            note("Assembly: all intentional footprints are on F.Cu/top side; B.Cu is reserved for return plane/routing.", 20, 293),
            note("Input: external 12V DC adapter, up to 5A available.", 294, 205, 1.0),
            note("AP63205WU-7 and AP63203WU-7 are fixed-output 2A switching bucks.", 294, 209, 1.0),
            note("3V3 is generated directly from 12V_PROTECTED, not from 5V.", 294, 213, 1.0),
    ]
    schematic_label_items = [
            # U1 ESP32-S3 module pins currently used by this revision.
            label("EN", 56.76, 52.14),
            label("BOOT", 56.76, 57.22),
            label("GPIO1", 56.76, 59.76),
            label("GPIO2", 56.76, 62.3),
            label("GPIO3", 56.76, 64.84),
            label("GPIO4", 56.76, 67.38),
            label("SD_MISO", 56.76, 69.92),
            label("SD_MOSI", 56.76, 72.46),
            label("SD_SCLK", 56.76, 75.0),
            label("GPIO8", 56.76, 77.54),
            label("ETH_CS", 56.76, 80.08),
            label("ETH_SCLK", 56.76, 82.62),
            label("ETH_MISO", 56.76, 85.16),
            label("ETH_MOSI", 56.76, 87.7),
            label("ETH_INT", 56.76, 90.24),
            label("ETH_RST", 56.76, 92.78),
            label("GPIO15", 56.76, 95.32),
            label("GPIO16", 56.76, 97.86),
            label("3V3", 72.0, 47.06),
            label("GND", 72.0, 102.94),
            label("U0_TXD", 87.24, 52.14),
            label("U0_RXD", 87.24, 54.68),
            label("GPIO17", 87.24, 57.22),
            label("GPIO18", 87.24, 59.76),
            label("USB_D_N", 87.24, 62.3),
            label("USB_D_P", 87.24, 64.84),
            label("GPIO21", 87.24, 67.38),
            label("GPIO35", 87.24, 69.92),
            label("GPIO36", 87.24, 72.46),
            label("GPIO37", 87.24, 75.0),
            label("GPIO38", 87.24, 77.54),
            label("GPIO39", 87.24, 80.08),
            label("GPIO40", 87.24, 82.62),
            label("GPIO41", 87.24, 85.16),
            label("SD_CS", 87.24, 87.7),
            label("GPIO45", 87.24, 90.24),
            label("GPIO46", 87.24, 92.78),
            # J3/J4 side headers. Shared signals keep their functional names.
            label("3V3", 144.92, 227.14),
            label("GPIO4", 144.92, 229.68),
            label("SD_MISO", 144.92, 232.22),
            label("SD_MOSI", 144.92, 234.76),
            label("SD_SCLK", 144.92, 237.3),
            label("GPIO15", 144.92, 239.84),
            label("GPIO16", 144.92, 242.38),
            label("GPIO17", 144.92, 244.92),
            label("GPIO18", 144.92, 247.46),
            label("GPIO8", 144.92, 250.0),
            label("USB_D_N", 144.92, 252.54),
            label("USB_D_P", 144.92, 255.08),
            label("GPIO3", 144.92, 257.62),
            label("GND", 144.92, 260.16),
            label("3V3", 144.92, 262.7),
            label("ETH_MISO", 144.92, 265.24),
            label("ETH_MOSI", 144.92, 267.78),
            label("ETH_SCLK", 144.92, 270.32),
            label("ETH_CS", 144.92, 272.86),
            label("ETH_INT", 144.92, 275.4),
            label("5V", 199.92, 227.14),
            label("GND", 199.92, 229.68),
            label("U0_TXD", 199.92, 232.22),
            label("U0_RXD", 199.92, 234.76),
            label("EN", 199.92, 237.3),
            label("BOOT", 199.92, 239.84),
            label("GPIO1", 199.92, 242.38),
            label("GPIO2", 199.92, 244.92),
            label("GPIO41", 199.92, 247.46),
            label("GPIO40", 199.92, 250.0),
            label("GPIO39", 199.92, 252.54),
            label("GPIO38", 199.92, 255.08),
            label("GPIO21", 199.92, 257.62),
            label("GPIO46", 199.92, 260.16),
            label("GND", 199.92, 262.7),
            label("5V", 199.92, 265.24),
            label("GPIO35", 199.92, 267.78),
            label("GPIO36", 199.92, 270.32),
            label("GPIO37", 199.92, 272.86),
            label("GPIO45", 199.92, 275.4),
            # J1 USB-C 16P pins.
            label("GND", 48.0, 187.86),
            label("GND", 40.38, 187.86),
            label("5V", 63.24, 149.76),
            label("CC1", 63.24, 154.84),
            label("CC2", 63.24, 157.38),
            label("USB_D_N", 63.24, 162.46),
            label("USB_D_N", 63.24, 165.0),
            label("USB_D_P", 63.24, 167.54),
            label("USB_D_P", 63.24, 170.08),
            # U3 3V3 regulator pins.
            label("5V", 90.38, 162.46),
            label("5V", 90.38, 165.0),
            label("3V3", 105.62, 162.46),
            label("GND", 98.0, 172.62),
            # TF1 microSD SPI pins.
            label("SD_CS", 127.14, 159.92),
            label("SD_MOSI", 127.14, 162.46),
            label("3V3", 127.14, 165.0),
            label("SD_SCLK", 127.14, 167.54),
            label("GND", 127.14, 170.08),
            label("SD_MISO", 127.14, 172.62),
            label("GND", 170.32, 180.24),
            # Reset, boot and USB-C support passives.
            label("EN", 104, 234.19),
            label("3V3", 104, 241.81),
            label("BOOT", 126, 234.19),
            label("3V3", 126, 241.81),
            label("5V", 48, 194.19),
            label("GND", 48, 201.81),
            label("3V3", 98, 194.19),
            label("GND", 98, 201.81),
            label("CC1", 66, 161.19),
            label("GND", 66, 168.81),
            label("CC2", 74, 161.19),
            label("GND", 74, 168.81),
            label("EN", 42.92, 238),
            label("GND", 53.08, 238),
            label("BOOT", 72.92, 238),
            label("GND", 83.08, 238),
            # ETHERNET INTERFACE. Keep only cross-sheet/cross-block labels
            # plus a few named internal rails/nodes. Local passives use wires.
            label("ETH_CS", 168.0, 56.6),
            label("ETH_SCLK", 168.0, 59.14),
            label("ETH_MISO", 168.0, 61.68),
            label("ETH_MOSI", 168.0, 64.22),
            label("ETH_INT", 168.0, 66.76),
            label("ETH_RST", 168.0, 69.3),
            label("PMODE0", 168.0, 74.38),
            label("PMODE1", 168.0, 76.92),
            label("PMODE2", 168.0, 79.46),
            label("XTAL1", 168.0, 84.54),
            label("XTAL2", 168.0, 87.08),
            label("3V3", 187.46, 51.52),
            label("3V3A", 192.54, 51.52),
            label("GND", 187.46, 112.48),
            label("GND", 192.54, 112.48),
            label("LINKLED", 212.0, 89.62),
            label("ACTLED", 212.0, 94.7),
            label("W5500_EXRES", 212.0, 99.78),
            label("W5500_VBG", 212.0, 102.32),
            label("W5500_TOCAP", 212.0, 104.86),
            label("W5500_1V2O", 212.0, 107.4),
            label("RJ_TD_P", 178.0, 162.38),
            label("RJ_TCT", 178.0, 164.92),
            label("RJ_TD_N", 178.0, 167.46),
            label("RJ_RD_P", 178.0, 170.0),
            label("RJ_RCT", 178.0, 172.54),
            label("RJ_RD_N", 178.0, 175.08),
            label("GNDPWR", 215.16, 180.16),
            label("GND", 220.24, 180.16),
            label("RJ_LED_VCC", 234.0, 162.38),
            label("LINKLED", 234.0, 164.92),
            label("RJ_LED_VCC", 234.0, 172.54),
            label("ACTLED", 234.0, 175.08),
            label("3V3", 160, 34.19),
            label("3V3A", 160, 41.81),
            label("GND", 145, 53.0),
            label("W5500_1V2O", 225, 42.0),
            label("XTAL1", 156.19, 110),
            label("XTAL2", 163.81, 110),
            label("RJ_TD_N", 225, 71.81),
            label("RJ_TD_P", 225, 78.81),
            label("RJ_RD_N", 225, 85.81),
            label("RJ_RD_P", 225, 92.81),
            label("ETH_RST", 170, 100.19),
            label("3V3", 170, 107.81),
            label("ETH_INT", 170, 107.19),
            label("3V3", 170, 114.81),
            label("GND", 246, 79.81),
            label("RJ_TD_P", 246, 79.19),
            label("3V3A", 246, 86.81),
            label("RJ_TD_N", 246, 86.19),
            label("3V3A", 246, 93.81),
            label("RJ_RD_P", 246, 93.19),
            label("3V3A", 246, 100.81),
            label("RJ_RD_N", 246, 100.19),
            label("3V3A", 246, 107.81),
            label("RJ_TCT", 246, 107.19),
            label("3V3A", 246, 114.81),
            label("GND", 264, 79.81),
            label("RJ_TCT", 264, 79.19),
            label("RJ_RCT", 264, 86.81),
            label("RJ_TD_P", 264, 86.19),
            label("RJ_TD_N", 264, 93.81),
            label("RJ_RD_P", 264, 93.19),
            label("RJ_RD_N", 264, 100.81),
            label("GNDPWR", 264, 100.19),
            label("GND", 264, 107.81),
            label("3V3A", 170, 81.81),
            label("3V3A", 170, 88.81),
            label("3V3A", 170, 95.81),
            label("RJ_LED_VCC", 260, 174.19),
            label("ACTLED", 260, 181.81),
            label("RJ_LED_VCC", 260, 158.19),
            label("LINKLED", 260, 165.81),
            # 12V POWER SUPPLY block. Outputs intentionally map into the
            # existing project rail names: 5V and 3V3.
            label("VIN_12V", 294.92, 48.0),
            label("GND", 294.92, 50.54),
            label("VIN_12V", 318.0, 41.19),
            label("VIN_FUSED", 318.0, 48.81),
            label("GATE", 330.92, 45.0),
            label("VIN_FUSED", 338.54, 39.92),
            label("12V_PROTECTED", 338.54, 50.08),
            label("GATE", 331.0, 60.19),
            label("GND", 331.0, 67.81),
            label("VIN_FUSED", 340.19, 64.0),
            label("GATE", 347.81, 64.0),
            label("12V_PROTECTED", 354.19, 64.0),
            label("GND", 361.81, 64.0),
            label("12V_PROTECTED", 372.0, 60.19),
            label("GND", 372.0, 67.81),
            label("VIN_12V", 304.0, 76.0),
            label("12V_PROTECTED", 372.0, 76.0),
            label("GND", 402.0, 76.0),
            label("12V_PROTECTED", 321.84, 109.46),
            label("EN_5V", 321.84, 114.54),
            label("GND", 332.0, 119.62),
            label("SW_5V", 342.16, 109.46),
            label("BST_5V", 342.16, 112.0),
            label("5V_RAW", 342.16, 114.54),
            label("12V_PROTECTED", 304.0, 98.19),
            label("GND", 304.0, 105.81),
            label("12V_PROTECTED", 312.0, 98.19),
            label("GND", 312.0, 105.81),
            label("BST_5V", 355.0, 108.19),
            label("SW_5V", 355.0, 115.81),
            label("SW_5V", 365.0, 98.19),
            label("5V_RAW", 365.0, 105.81),
            label("5V_RAW", 382.0, 104.19),
            label("GND", 382.0, 111.81),
            label("5V_RAW", 390.0, 104.19),
            label("GND", 390.0, 111.81),
            label("12V_PROTECTED", 308.0, 118.19),
            label("EN_5V", 308.0, 125.81),
            label("5V_RAW", 402.0, 98.19),
            label("5V", 402.0, 105.81),
            label("5V", 402.0, 118.19),
            label("5V_LED", 402.0, 125.81),
            label("5V_LED", 408.19, 122.0),
            label("GND", 415.81, 122.0),
            label("5V", 412.0, 102.0),
            label("12V_PROTECTED", 321.84, 169.46),
            label("EN_3V3", 321.84, 174.54),
            label("GND", 332.0, 179.62),
            label("SW_3V3", 342.16, 169.46),
            label("BST_3V3", 342.16, 172.0),
            label("3V3_RAW", 342.16, 174.54),
            label("12V_PROTECTED", 304.0, 158.19),
            label("GND", 304.0, 165.81),
            label("12V_PROTECTED", 312.0, 158.19),
            label("GND", 312.0, 165.81),
            label("BST_3V3", 355.0, 168.19),
            label("SW_3V3", 355.0, 175.81),
            label("SW_3V3", 365.0, 158.19),
            label("3V3_RAW", 365.0, 165.81),
            label("3V3_RAW", 382.0, 164.19),
            label("GND", 382.0, 171.81),
            label("3V3_RAW", 390.0, 164.19),
            label("GND", 390.0, 171.81),
            label("12V_PROTECTED", 308.0, 178.19),
            label("EN_3V3", 308.0, 185.81),
            label("3V3_RAW", 402.0, 158.19),
            label("3V3", 402.0, 165.81),
            label("3V3", 402.0, 178.19),
            label("3V3_LED", 402.0, 185.81),
            label("3V3_LED", 408.19, 182.0),
            label("GND", 415.81, 182.0),
            label("3V3", 412.0, 162.0),
    ]
    schematic_wire_items = [
            # W5500/J5 pin stubs on the cleaned Ethernet sheet grid.
            *(wire(174.76, y, 168.0, y) for y in [56.6, 59.14, 61.68, 64.22, 66.76, 69.3, 74.38, 76.92, 79.46, 84.54, 87.08]),
            *(wire(205.24, y, 212.0, y) for y in [56.6, 59.14, 64.22, 66.76, 89.62, 94.7, 99.78, 102.32, 104.86, 107.4]),
            *(wire(184.68, y, 178.0, y) for y in [162.38, 164.92, 167.46, 170.0, 172.54, 175.08]),
            *(wire(227.86, y, 234.0, y) for y in [162.38, 164.92, 172.54, 175.08]),
            # TYPE-C / POWER local wiring: VBUS to regulator/cap, regulator to 3V3 cap, CC pulldowns.
            wire(63.24, 149.76, 82.0, 149.76),
            wire(82.0, 149.76, 82.0, 165.0),
            wire(82.0, 162.46, 90.38, 162.46),
            wire(82.0, 165.0, 90.38, 165.0),
            wire(82.0, 194.19, 48.0, 194.19),
            wire(82.0, 165.0, 82.0, 194.19),
            wire(105.62, 162.46, 108.0, 162.46),
            wire(108.0, 162.46, 108.0, 194.19),
            wire(108.0, 194.19, 98.0, 194.19),
            wire(98.0, 172.62, 94.0, 172.62),
            wire(94.0, 172.62, 94.0, 201.81),
            wire(94.0, 201.81, 98.0, 201.81),
            wire(94.0, 201.81, 48.0, 201.81),
            wire(63.24, 154.84, 66.0, 154.84),
            wire(66.0, 154.84, 66.0, 161.19),
            wire(63.24, 157.38, 74.0, 157.38),
            wire(74.0, 157.38, 74.0, 161.19),
            # RESET / BOOT local wiring: buttons to pullups and local ground.
            wire(42.92, 238.0, 42.92, 234.0),
            wire(42.92, 234.0, 104.0, 234.0),
            wire(104.0, 234.0, 104.0, 234.19),
            wire(72.92, 238.0, 72.92, 242.0),
            wire(72.92, 242.0, 126.0, 242.0),
            wire(126.0, 242.0, 126.0, 234.19),
            # MICRO SD is a connector-only block; SPI/power leave by labels.
            # RJ45 / MAGNETICS local LED resistor wiring.
            wire(227.86, 162.38, 256.0, 162.38),
            wire(256.0, 162.38, 256.0, 158.19),
            wire(256.0, 158.19, 260.0, 158.19),
            wire(227.86, 164.92, 256.0, 164.92),
            wire(256.0, 164.92, 256.0, 165.81),
            wire(256.0, 165.81, 260.0, 165.81),
            wire(227.86, 172.54, 256.0, 172.54),
            wire(256.0, 172.54, 256.0, 174.19),
            wire(256.0, 174.19, 260.0, 174.19),
            wire(227.86, 175.08, 256.0, 175.08),
            wire(256.0, 175.08, 256.0, 181.81),
            wire(256.0, 181.81, 260.0, 181.81),
            # Visible Ethernet signal paths: W5500 pins -> 33R series parts.
            wire(205.24, 56.6, 218.0, 56.6),
            wire(218.0, 56.6, 218.0, 64.19),
            wire(218.0, 64.19, 225.0, 64.19),
            wire(205.24, 59.14, 220.0, 59.14),
            wire(220.0, 59.14, 220.0, 71.19),
            wire(220.0, 71.19, 225.0, 71.19),
            wire(205.24, 64.22, 222.0, 64.22),
            wire(222.0, 64.22, 222.0, 78.19),
            wire(222.0, 78.19, 225.0, 78.19),
            wire(205.24, 66.76, 224.0, 66.76),
            wire(224.0, 66.76, 224.0, 85.19),
            wire(224.0, 85.19, 225.0, 85.19),
            # Block-to-block Ethernet/RJ45 signals use labels, not long wires.
            # Visible W5500 local power filtering and decoupling.
            wire(145.0, 44.19, 145.0, 40.0),
            wire(153.0, 44.19, 153.0, 40.0),
            wire(145.0, 40.0, 160.0, 40.0),
            wire(160.0, 40.0, 160.0, 34.19),
            wire(160.0, 41.81, 160.0, 46.0),
            wire(160.0, 46.0, 213.0, 46.0),
            *(wire(x, 44.19, x, 46.0) for x in [165.0, 173.0, 181.0, 189.0, 197.0, 205.0, 213.0]),
            wire(187.46, 51.52, 187.46, 46.0),
            wire(192.54, 51.52, 192.54, 46.0),
            wire(145.0, 51.81, 145.0, 53.0),
            wire(145.0, 53.0, 213.0, 53.0),
            *(wire(x, 51.81, x, 53.0) for x in [153.0, 165.0, 173.0, 181.0, 189.0, 197.0, 205.0, 213.0]),
            wire(187.46, 112.48, 187.46, 114.0),
            wire(192.54, 112.48, 192.54, 114.0),
            wire(187.46, 114.0, 192.54, 114.0),
            wire(225.0, 44.19, 225.0, 42.0),
            wire(233.0, 44.19, 233.0, 42.0),
            wire(225.0, 42.0, 233.0, 42.0),
            wire(205.24, 107.4, 205.24, 42.0),
            wire(205.24, 42.0, 225.0, 42.0),
            wire(225.0, 51.81, 225.0, 53.0),
            wire(233.0, 51.81, 233.0, 53.0),
            wire(225.0, 53.0, 233.0, 53.0),
            # Crystal and bias resistor around XI/XO.
            wire(174.76, 84.54, 156.19, 84.54),
            wire(156.19, 84.54, 156.19, 106.19),
            wire(156.19, 106.19, 156.19, 110.0),
            wire(152.0, 106.19, 156.19, 106.19),
            wire(174.76, 87.08, 163.81, 87.08),
            wire(163.81, 87.08, 163.81, 113.81),
            wire(163.81, 113.81, 163.81, 110.0),
            wire(152.0, 113.81, 163.81, 113.81),
            # PMODE and control pullups stay connected through labels for now.
            # Drawing them directly here would cross the 3V3A rail and merge nets.
            # EXRES, center-tap bias, common-mode caps and Bob Smith termination.
            wire(205.24, 99.78, 246.0, 72.19),
            wire(246.0, 79.81, 246.0, 80.5),
            wire(246.0, 79.19, 264.0, 86.19),
            wire(246.0, 86.19, 264.0, 93.81),
            wire(246.0, 93.19, 264.0, 93.19),
            wire(246.0, 100.19, 264.0, 100.81),
            wire(246.0, 107.19, 264.0, 79.19),
            wire(246.0, 114.81, 246.0, 107.81),
            wire(264.0, 72.19, 205.24, 104.86),
            wire(264.0, 79.81, 264.0, 80.5),
            # 12V POWER SUPPLY local wiring. Labels keep block-to-block nets
            # readable, while these wires make the protection and buck circuits
            # visually traceable inside the block.
            wire(294.92, 48.0, 306.0, 48.0),
            wire(306.0, 48.0, 306.0, 41.19),
            wire(306.0, 41.19, 318.0, 41.19),
            wire(318.0, 48.81, 330.0, 48.81),
            wire(330.0, 48.81, 330.0, 39.92),
            wire(330.0, 39.92, 338.54, 39.92),
            wire(338.54, 50.08, 354.0, 50.08),
            wire(354.0, 50.08, 354.0, 64.0),
            wire(330.92, 45.0, 331.0, 60.19),
            wire(331.0, 67.81, 331.0, 82.0),
            wire(331.0, 82.0, 347.81, 82.0),
            wire(347.81, 82.0, 361.81, 82.0),
            wire(361.81, 82.0, 376.0, 82.0),
            wire(376.0, 82.0, 402.0, 82.0),
            wire(361.81, 64.0, 361.81, 82.0),
            wire(372.0, 67.81, 376.0, 67.81),
            wire(376.0, 67.81, 376.0, 82.0),
            wire(402.0, 76.0, 402.0, 82.0),
            wire(304.0, 76.0, 304.0, 48.0),
            # 5V buck local wiring.
            wire(304.0, 98.19, 312.0, 98.19),
            wire(312.0, 98.19, 321.84, 98.19),
            wire(321.84, 98.19, 321.84, 109.46),
            wire(304.0, 105.81, 304.0, 134.0),
            wire(304.0, 134.0, 332.0, 134.0),
            wire(312.0, 105.81, 312.0, 134.0),
            wire(332.0, 119.62, 332.0, 134.0),
            wire(308.0, 118.19, 308.0, 109.46),
            wire(308.0, 109.46, 321.84, 109.46),
            wire(308.0, 125.81, 314.0, 125.81),
            wire(314.0, 125.81, 314.0, 114.54),
            wire(314.0, 114.54, 321.84, 114.54),
            wire(342.16, 109.46, 360.0, 109.46),
            wire(360.0, 109.46, 360.0, 98.19),
            wire(360.0, 98.19, 365.0, 98.19),
            wire(365.0, 105.81, 370.0, 105.81),
            wire(370.0, 105.81, 382.0, 105.81),
            wire(382.0, 105.81, 390.0, 105.81),
            wire(390.0, 105.81, 396.0, 105.81),
            wire(396.0, 105.81, 396.0, 98.19),
            wire(396.0, 98.19, 402.0, 98.19),
            wire(342.16, 114.54, 370.0, 114.54),
            wire(370.0, 114.54, 370.0, 105.81),
            wire(342.16, 112.0, 350.0, 112.0),
            wire(350.0, 112.0, 350.0, 108.19),
            wire(350.0, 108.19, 355.0, 108.19),
            wire(355.0, 115.81, 360.0, 115.81),
            wire(360.0, 115.81, 360.0, 109.46),
            wire(382.0, 104.19, 382.0, 105.81),
            wire(390.0, 104.19, 390.0, 105.81),
            wire(382.0, 111.81, 382.0, 134.0),
            wire(390.0, 111.81, 390.0, 134.0),
            wire(332.0, 134.0, 382.0, 134.0),
            wire(382.0, 134.0, 390.0, 134.0),
            wire(390.0, 134.0, 415.81, 134.0),
            wire(402.0, 105.81, 412.0, 105.81),
            wire(412.0, 105.81, 412.0, 102.0),
            wire(402.0, 105.81, 402.0, 118.19),
            wire(402.0, 125.81, 408.19, 125.81),
            wire(408.19, 125.81, 408.19, 122.0),
            wire(415.81, 122.0, 415.81, 134.0),
            # 3V3 buck local wiring.
            wire(304.0, 158.19, 312.0, 158.19),
            wire(312.0, 158.19, 321.84, 158.19),
            wire(321.84, 158.19, 321.84, 169.46),
            wire(304.0, 165.81, 304.0, 194.0),
            wire(304.0, 194.0, 332.0, 194.0),
            wire(312.0, 165.81, 312.0, 194.0),
            wire(332.0, 179.62, 332.0, 194.0),
            wire(308.0, 178.19, 308.0, 169.46),
            wire(308.0, 169.46, 321.84, 169.46),
            wire(308.0, 185.81, 314.0, 185.81),
            wire(314.0, 185.81, 314.0, 174.54),
            wire(314.0, 174.54, 321.84, 174.54),
            wire(342.16, 169.46, 360.0, 169.46),
            wire(360.0, 169.46, 360.0, 158.19),
            wire(360.0, 158.19, 365.0, 158.19),
            wire(365.0, 165.81, 370.0, 165.81),
            wire(370.0, 165.81, 382.0, 165.81),
            wire(382.0, 165.81, 390.0, 165.81),
            wire(390.0, 165.81, 396.0, 165.81),
            wire(396.0, 165.81, 396.0, 158.19),
            wire(396.0, 158.19, 402.0, 158.19),
            wire(342.16, 174.54, 370.0, 174.54),
            wire(370.0, 174.54, 370.0, 165.81),
            wire(342.16, 172.0, 350.0, 172.0),
            wire(350.0, 172.0, 350.0, 168.19),
            wire(350.0, 168.19, 355.0, 168.19),
            wire(355.0, 175.81, 360.0, 175.81),
            wire(360.0, 175.81, 360.0, 169.46),
            wire(382.0, 164.19, 382.0, 165.81),
            wire(390.0, 164.19, 390.0, 165.81),
            wire(382.0, 171.81, 382.0, 194.0),
            wire(390.0, 171.81, 390.0, 194.0),
            wire(332.0, 194.0, 382.0, 194.0),
            wire(382.0, 194.0, 390.0, 194.0),
            wire(390.0, 194.0, 415.81, 194.0),
            wire(402.0, 165.81, 412.0, 165.81),
            wire(412.0, 165.81, 412.0, 162.0),
            wire(402.0, 165.81, 402.0, 178.19),
            wire(402.0, 185.81, 408.19, 185.81),
            wire(408.19, 185.81, 408.19, 182.0),
            wire(415.81, 182.0, 415.81, 194.0),
    ]
    sheet_defs = [
        {
            "key": "mcu",
            "title": "MAIN MCU",
            "file": "mcu.kicad_sch",
            "page": "2",
            "root": (20, 25, 92, 40),
            "box": (20, 25, 125, 125),
            "refs": {"U1"},
        },
        {
            "key": "ethernet",
            "title": "ETHERNET INTERFACE",
            "file": "ethernet-interface.kicad_sch",
            "page": "3",
            "root": (120, 25, 92, 40),
            "boxes": [(140, 25, 280, 135), (140, 145, 280, 215)],
            "refs": {
                "U4",
                "J5",
                "Q2",
                "L1",
                "C9",
                "C10",
                "C11",
                "C12",
                "C13",
                "C14",
                "C15",
                "C16",
                "C17",
                "C18",
                "C19",
                "R11",
                "R12",
                "R13",
                "R14",
                "R19",
                "R20",
                "R21",
                "R22",
                "R23",
                "R24",
                "R25",
                "R26",
                "R27",
                "R28",
                "R29",
                "R30",
                "R31",
                "R32",
                "C20",
                "C21",
                "C22",
                "C23",
                "C24",
            },
        },
        {
            "key": "usb_power",
            "title": "TYPE-C / LEGACY POWER",
            "file": "type-c-legacy-power.kicad_sch",
            "page": "4",
            "root": (20, 80, 92, 40),
            "box": (20, 135, 120, 215),
            "refs": {"J1", "U3", "C1", "C2", "R33", "R34"},
        },
        {
            "key": "micro_sd",
            "title": "MICRO SD",
            "file": "micro-sd.kicad_sch",
            "page": "5",
            "root": (120, 80, 92, 40),
            "box": (130, 135, 190, 215),
            "refs": {"TF1"},
        },
        {
            "key": "reset_boot",
            "title": "RESET / BOOT",
            "file": "reset-boot.kicad_sch",
            "page": "6",
            "root": (220, 80, 92, 40),
            "box": (20, 225, 135, 275),
            "refs": {"SW1", "SW2", "R1", "R2"},
        },
        {
            "key": "headers",
            "title": "GPIO HEADERS / PICO",
            "file": "gpio-headers.kicad_sch",
            "page": "7",
            "root": (20, 135, 92, 40),
            "box": (145, 225, 280, 280),
            "refs": {"J3", "J4"},
        },
        {
            "key": "power_12v",
            "title": "12V POWER SUPPLY",
            "file": "power-supply.kicad_sch",
            "page": "8",
            "root": (120, 135, 92, 40),
            "box": (290, 25, 418, 215),
            "refs": {
                "J10",
                "F2",
                "Q3",
                "R40",
                "D10",
                "D11",
                "C40",
                "TP10",
                "TP11",
                "TP14",
                "U10",
                "C41",
                "C42",
                "C43",
                "L10",
                "C44",
                "C45",
                "R41",
                "R42",
                "R43",
                "D12",
                "TP12",
                "U11",
                "C46",
                "C47",
                "C48",
                "L11",
                "C49",
                "C50",
                "R44",
                "R45",
                "R46",
                "D13",
                "TP13",
            },
        },
    ]

    def instance_ref(inst: str) -> str:
        match = re.search(r'\(property "Reference" "([^"]+)"', inst)
        return match.group(1) if match else ""

    root_sheet_symbols = []
    sheet_instance_rows = ['    (path "/" (page "1"))']
    for sheet in sheet_defs:
        sheet["uuid"] = uid()
        x, y, w, h = sheet["root"]
        root_sheet_symbols.append(sheet_symbol(sheet["title"], sheet["file"], x, y, w, h, [], sheet["uuid"], sheet["page"]))
        sheet_instance_rows.append(f'    (path "/{sheet["uuid"]}" (page "{sheet["page"]}"))')

    root_notes = "\n".join(
        [
            note(f"{PROJECT_TITLE} schematic index", 20, 15, 2.2),
            note("All functional circuits live in sibling sheets. Shared rails and signals use global labels.", 20, 195, 1.2),
        ]
    )

    def sheet_content(sheet: dict, extra_labels: str = "") -> tuple[str, str, str, str]:
        refs = sheet["refs"]
        boxes = sheet["boxes"] if "boxes" in sheet else [sheet["box"]]
        child_notes = "\n".join(item for item in note_items if any(in_box(item, box) for box in boxes))
        child_labels = "\n".join(item for item in schematic_label_items if any(in_box(item, box) for box in boxes))
        child_wires = "\n".join(item for item in schematic_wire_items if any(in_box(item, box) for box in boxes))
        child_instances = "".join(inst for inst in instances if instance_ref(inst) in refs)
        if extra_labels:
            child_labels = f"{extra_labels}\n{child_labels}"
        return child_notes, child_labels, child_wires, child_instances

    SCHEMATIC.write_text(
        f'''(kicad_sch (version 20250114) (generator "OpenClaw-Codex")
  (uuid "{uid()}")
  (paper "A3")
  (lib_symbols
{defs}
  )
{root_notes}
{''.join(root_sheet_symbols)}
  (sheet_instances
{chr(10).join(sheet_instance_rows)}
  )
)
'''
    )
    for sheet in sheet_defs:
        child_notes, child_labels, child_wires, child_instances = sheet_content(sheet)
        (ROOT / sheet["file"]).write_text(
            f'''(kicad_sch (version 20250114) (generator "OpenClaw-Codex")
  (uuid "{uid()}")
  (paper "A3")
  (lib_symbols
{defs}
  )
{child_notes}
{child_labels}
{child_wires}
{child_instances}
  (sheet_instances
    (path "/{sheet["uuid"]}" (page "{sheet["page"]}"))
  )
)
'''
        )


def add_net(board: pcbnew.BOARD, name: str):
    net = pcbnew.NETINFO_ITEM(board, name)
    board.Add(net)
    return net


def load_fp(
    lib: str,
    name: str,
    ref: str,
    val: str,
    x: float,
    y: float,
    rot: float = 0,
    model: str | None = None,
    model_offset: tuple[float, float, float] = (0, 0, 0),
):
    fp = pcbnew.FootprintLoad(str(FP / f"{lib}.pretty"), name)
    if fp is None:
        raise RuntimeError(f"Missing footprint {lib}:{name}")
    fp.SetReference(ref)
    fp.SetValue(val)
    fp.SetPosition(vec(x, y))
    fp.SetOrientationDegrees(rot)
    if model:
        models = fp.Models()
        models.clear()
        fp_model = pcbnew.FP_3DMODEL()
        fp_model.m_Filename = model
        fp_model.m_Show = True
        fp_model.m_Opacity = 1.0
        fp_model.m_Offset.x = model_offset[0]
        fp_model.m_Offset.y = model_offset[1]
        fp_model.m_Offset.z = model_offset[2]
        fp_model.m_Scale.x = 1
        fp_model.m_Scale.y = 1
        fp_model.m_Scale.z = 1
        models.push_back(fp_model)
    return fp


def add_edge(board, a, b):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetStart(vec(*a))
    s.SetEnd(vec(*b))
    s.SetWidth(mm(0.1))
    board.Add(s)


def text(board, value: str, x: float, y: float, size: float = 1.2):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(value)
    t.SetLayer(pcbnew.F_SilkS)
    t.SetPosition(vec(x, y))
    t.SetTextSize(vec(size, size))
    t.SetTextThickness(mm(0.15))
    board.Add(t)


def track(board, net, a, b, width=0.22, layer=pcbnew.F_Cu):
    t = pcbnew.PCB_TRACK(board)
    t.SetLayer(layer)
    t.SetNet(net)
    t.SetStart(vec(*a))
    t.SetEnd(vec(*b))
    t.SetWidth(mm(width))
    board.Add(t)


def via(board, net, pos, drill=0.3, diameter=0.65):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(vec(*pos))
    v.SetDrill(mm(drill))
    v.SetWidth(mm(diameter))
    v.SetNet(net)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    board.Add(v)
    return v


def route(board, net, pts, width=0.22, layer=pcbnew.F_Cu):
    for a, b in zip(pts, pts[1:]):
        if a != b:
            track(board, net, a, b, width, layer)


def route_with_vias(board, net, start, via_a, via_b, end, width=0.18):
    route(board, net, [start, via_a], width, pcbnew.F_Cu)
    via(board, net, via_a)
    route(board, net, [via_a, via_b], width, pcbnew.B_Cu)
    via(board, net, via_b)
    route(board, net, [via_b, end], width, pcbnew.F_Cu)


def pad_xy(fp: pcbnew.FOOTPRINT, number: str) -> tuple[float, float]:
    pad = fp.FindPadByNumber(number)
    if pad is None:
        raise RuntimeError(f"Missing pad {number} on {fp.GetReference()}")
    center = pad.GetCenter()
    return pcbnew.ToMM(center.x), pcbnew.ToMM(center.y)


def assign(fp: pcbnew.FOOTPRINT, pad_numbers: list[str], net):
    wanted = set(pad_numbers)
    for pad in fp.Pads():
        if pad.GetNumber() in wanted:
            pad.SetNet(net)


def assign_pair(fp: pcbnew.FOOTPRINT, pad_a: str, net_a, pad_b: str, net_b):
    assign(fp, [pad_a], net_a)
    assign(fp, [pad_b], net_b)


def zone(board, net, pts, layer=pcbnew.B_Cu):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    outline = z.Outline()
    outline.NewOutline()
    for x, y in pts:
        outline.Append(mm(x), mm(y))
    board.Add(z)


def fill_zones(board):
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())


def board():
    b = pcbnew.BOARD()
    b.SetFileName(str(BOARD))
    net_names = [
        "GND", "3V3", "3V3A", "5V", "USB_D_N", "USB_D_P", "CC1", "CC2", "EN", "BOOT",
        "GPIO1", "GPIO2", "GPIO3", "GPIO4", "GPIO8", "GPIO15", "GPIO16", "GPIO17", "GPIO18",
        "GPIO21", "GPIO35", "GPIO36", "GPIO37", "GPIO38", "GPIO39", "GPIO40", "GPIO41",
        "GPIO45", "GPIO46", "U0_TXD", "U0_RXD",
        "ETH_SCLK", "ETH_MISO", "ETH_MOSI", "ETH_CS", "ETH_INT", "ETH_RST",
        "W5500_TXP_IC", "W5500_TXN_IC", "W5500_RXP_IC", "W5500_RXN_IC",
        "RJ_TD_P", "RJ_TD_N", "RJ_RD_P", "RJ_RD_N", "RJ_TCT", "RJ_RCT",
        "W5500_EXRES", "W5500_VBG", "W5500_TOCAP", "W5500_1V2O",
        "GNDPWR", "RJ_LED_VCC", "PMODE0", "PMODE1", "PMODE2", "XTAL1", "XTAL2",
        "SD_MISO", "SD_MOSI", "SD_SCLK", "SD_CS", "LINKLED", "ACTLED",
    ]
    nets = {name: add_net(b, name) for name in net_names}

    fps = [
        load_fp("RF_Module", "ESP32-S3-WROOM-1", "U1", "ESP32-S3-WROOM-1", 27, 20, 0),
        load_fp("Package_QFP", "LQFP-48_7x7mm_P0.5mm", "U4", "W5500", 27, 56, 0),
        load_fp(
            "Connector_RJ",
            "RJ45_Hanrun_HR911105A_Horizontal",
            "J5",
            "HR911105A",
            27,
            83,
            180,
            "${KIPRJMOD}/lib/easyeda2kicad/hr911105a.3dshapes/RJ45-TH_HR911105A.step",
            (4.445, -6.445, 0),
        ),
        load_fp("Connector_USB", "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", "J1", "USB-C USB2", 6.5, 88, -90),
        load_fp("Package_TO_SOT_SMD", "SOT-23-5", "U3", "3V3 LDO", 13, 61, 90),
        load_fp("Crystal", "Crystal_SMD_3225-4Pin_3.2x2.5mm", "Q2", "25MHz", 37, 51, 0),
        load_fp("Connector_Card", "microSD_HC_Hirose_DM3D-SF", "TF1", "microSD Hirose", 27, 43, 180),
        load_fp("Connector_PinHeader_2.54mm", "PinHeader_1x20_P2.54mm_Vertical_SMD_Pin1Left", "J3", "GPIO-L", 3.5, 55, 0),
        load_fp("Connector_PinHeader_2.54mm", "PinHeader_1x20_P2.54mm_Vertical_SMD_Pin1Right", "J4", "GPIO-R", 50.5, 55, 0),
        load_fp("Button_Switch_SMD", "SW_SPST_PTS645Sx43SMTR92", "SW1", "RST", 8.0, 79.0, 0),
        load_fp("Button_Switch_SMD", "SW_SPST_PTS645Sx43SMTR92", "SW2", "BOOT", 45.5, 84, 0),
        load_fp("MountingHole", "MountingHole_2.5mm", "H1", "M2.5", 5, 26, 0),
        load_fp("MountingHole", "MountingHole_2.5mm", "H2", "M2.5", 49, 26, 0),
        load_fp("MountingHole", "MountingHole_2.5mm", "H3", "M2.5", 5, 95, 0),
        load_fp("MountingHole", "MountingHole_2.5mm", "H4", "M2.5", 49, 95, 0),
    ]
    # Early generic power/control parts for blocks that still need a future
    # pin-by-pin cleanup. Keep them away from the W5500 termination network.
    fps.append(load_fp("Capacitor_SMD", "C_0603_1608Metric", "C1", "10u 5V", 8, 44, 0))
    fps.append(load_fp("Capacitor_SMD", "C_0603_1608Metric", "C2", "10u 3V3", 12, 44, 0))
    fps.append(load_fp("Resistor_SMD", "R_0603_1608Metric", "R1", "10k EN pull-up", 8, 48, 0))
    fps.append(load_fp("Resistor_SMD", "R_0603_1608Metric", "R2", "10k BOOT pull-up", 12, 48, 0))
    fps.append(load_fp("Resistor_SMD", "R_0603_1608Metric", "R33", "5k1 CC1", 14.0, 92.5, 0))
    fps.append(load_fp("Resistor_SMD", "R_0603_1608Metric", "R34", "5k1 CC2", 17.0, 92.5, 0))
    fps.append(load_fp("Inductor_SMD", "L_0603_1608Metric", "L1", "15uH/1A 3V3A", 34, 61, 0))
    w5500_caps = [
        ("C9", "10u VDD", 8.5, 67),
        ("C10", "100n VDD", 11.5, 67),
        ("C11", "1u 3V3A", 14.5, 67),
        ("C12", "1u 3V3A", 17.5, 67),
        ("C13", "1u 3V3A", 20.5, 67),
        ("C14", "1u 3V3A", 23.5, 67),
        ("C15", "1u 3V3A", 8.5, 70),
        ("C16", "1u 3V3A", 11.5, 70),
        ("C17", "100n 3V3A", 14.5, 70),
        ("C18", "10n 1V2O", 17.5, 70),
        ("C19", "4u7 1V2O", 20.5, 70),
        ("C20", "10n EXRES", 23.5, 70),
        ("C21", "22n CT", 31.0, 69),
        ("C22", "6n8 TD", 35.0, 69),
        ("C23", "6n8 RD", 39.0, 69),
        ("C24", "1n GNDPWR", 43.0, 69),
    ]
    for ref, value, x, y in w5500_caps:
        fps.append(load_fp("Capacitor_SMD", "C_0603_1608Metric", ref, value, x, y, 0))
    w5500_resistors = [
        ("R14", "1M XTAL", 34, 53),
        ("R19", "10k RST", 37, 55),
        ("R20", "10k INT", 40, 55),
        ("R21", "33 TXN", 18, 55),
        ("R22", "33 TXP", 18, 57),
        ("R23", "33 RXN", 18, 59),
        ("R24", "33 RXP", 18, 61),
        ("R25", "12.4 1%", 24, 65),
        ("R26", "50", 27.5, 65),
        ("R27", "50", 31, 65),
        ("R28", "50", 34.5, 65),
        ("R29", "50", 38, 65),
        ("R30", "1k", 41.5, 65),
        ("R11", "10k PMODE0", 43.5, 48),
        ("R12", "10k PMODE1", 43.5, 51),
        ("R13", "10k PMODE2", 43.5, 54),
        ("R31", "2k2 ACTLED", 42, 72),
        ("R32", "2k2 LINKLED", 42, 75),
    ]
    for ref, value, x, y in w5500_resistors:
        fps.append(load_fp("Resistor_SMD", "R_0603_1608Metric", ref, value, x, y, 0))
    for fp in fps:
        b.Add(fp)
    by_ref = {fp.GetReference(): fp for fp in fps}

    # Net assignment for the first connected placement pass.
    u1, u4, j1, j5, tf1 = by_ref["U1"], by_ref["U4"], by_ref["J1"], by_ref["J5"], by_ref["TF1"]
    u3, q2 = by_ref["U3"], by_ref["Q2"]
    assign(u1, ["1", "40", "41"], nets["GND"])
    assign(u1, ["2"], nets["3V3"])
    assign(u1, ["3"], nets["EN"])
    assign(u1, ["4"], nets["GPIO4"])
    assign(u1, ["27"], nets["BOOT"])
    assign(u1, ["13"], nets["USB_D_N"])
    assign(u1, ["14"], nets["USB_D_P"])
    assign(u1, ["8"], nets["GPIO15"])
    assign(u1, ["9"], nets["GPIO16"])
    assign(u1, ["10"], nets["GPIO17"])
    assign(u1, ["11"], nets["GPIO18"])
    assign(u1, ["12"], nets["GPIO8"])
    assign(u1, ["15"], nets["GPIO3"])
    assign(u1, ["16"], nets["GPIO46"])
    assign(u1, ["17"], nets["ETH_CS"])
    assign(u1, ["18"], nets["ETH_SCLK"])
    assign(u1, ["19"], nets["ETH_MISO"])
    assign(u1, ["20"], nets["ETH_MOSI"])
    assign(u1, ["21"], nets["ETH_INT"])
    assign(u1, ["22"], nets["ETH_RST"])
    assign(u1, ["23"], nets["GPIO21"])
    assign(u1, ["26"], nets["GPIO45"])
    assign(u1, ["5"], nets["SD_MISO"])
    assign(u1, ["6"], nets["SD_MOSI"])
    assign(u1, ["7"], nets["SD_SCLK"])
    assign(u1, ["28"], nets["GPIO35"])
    assign(u1, ["29"], nets["GPIO36"])
    assign(u1, ["30"], nets["GPIO37"])
    assign(u1, ["31"], nets["GPIO38"])
    assign(u1, ["32"], nets["GPIO39"])
    assign(u1, ["33"], nets["GPIO40"])
    assign(u1, ["34"], nets["GPIO41"])
    assign(u1, ["35"], nets["SD_CS"])
    assign(u1, ["36"], nets["U0_RXD"])
    assign(u1, ["37"], nets["U0_TXD"])
    assign(u1, ["38"], nets["GPIO2"])
    assign(u1, ["39"], nets["GPIO1"])

    assign(u4, ["3", "9", "14", "16", "19", "29", "48"], nets["GND"])
    assign(u4, ["28"], nets["3V3"])
    assign(u4, ["4", "8", "11", "15", "17", "21"], nets["3V3A"])
    assign(u4, ["22"], nets["W5500_1V2O"])
    assign(u4, ["10"], nets["W5500_EXRES"])
    assign(u4, ["18"], nets["W5500_VBG"])
    assign(u4, ["20"], nets["W5500_TOCAP"])
    assign(u4, ["43"], nets["PMODE2"])
    assign(u4, ["44"], nets["PMODE1"])
    assign(u4, ["45"], nets["PMODE0"])
    assign(u4, ["32"], nets["ETH_CS"])
    assign(u4, ["33"], nets["ETH_SCLK"])
    assign(u4, ["34"], nets["ETH_MISO"])
    assign(u4, ["35"], nets["ETH_MOSI"])
    assign(u4, ["36"], nets["ETH_INT"])
    assign(u4, ["37"], nets["ETH_RST"])
    assign(u4, ["1"], nets["W5500_TXN_IC"])
    assign(u4, ["2"], nets["W5500_TXP_IC"])
    assign(u4, ["5"], nets["W5500_RXN_IC"])
    assign(u4, ["6"], nets["W5500_RXP_IC"])
    assign(u4, ["30"], nets["XTAL1"])
    assign(u4, ["31"], nets["XTAL2"])
    assign(u4, ["25"], nets["LINKLED"])
    assign(u4, ["27"], nets["ACTLED"])

    assign(j5, ["1"], nets["RJ_TD_P"])
    assign(j5, ["2"], nets["RJ_TD_N"])
    assign(j5, ["3"], nets["RJ_RD_P"])
    assign(j5, ["6"], nets["RJ_RD_N"])
    assign(j5, ["4"], nets["RJ_TCT"])
    assign(j5, ["5"], nets["RJ_RCT"])
    assign(j5, ["8"], nets["GNDPWR"])
    assign(j5, ["SH"], nets["GND"])
    assign(j5, ["9", "12"], nets["RJ_LED_VCC"])
    assign(j5, ["10"], nets["ACTLED"])
    assign(j5, ["11"], nets["LINKLED"])

    assign(j1, ["A4", "A9", "B4", "B9"], nets["5V"])
    assign(j1, ["A1", "A12", "B1", "B12", "S1"], nets["GND"])
    assign(j1, ["A5"], nets["CC1"])
    assign(j1, ["B5"], nets["CC2"])
    assign(j1, ["A7", "B7"], nets["USB_D_N"])
    assign(j1, ["A6", "B6"], nets["USB_D_P"])
    assign(u3, ["1"], nets["5V"])
    assign(u3, ["2"], nets["GND"])
    assign(u3, ["3"], nets["5V"])
    assign(u3, ["5"], nets["3V3"])
    assign(q2, ["1"], nets["XTAL1"])
    assign(q2, ["3"], nets["XTAL2"])
    assign(q2, ["2", "4"], nets["GND"])
    assign(tf1, ["2"], nets["SD_CS"])
    assign(tf1, ["3"], nets["SD_MOSI"])
    assign(tf1, ["4"], nets["3V3"])
    assign(tf1, ["5"], nets["SD_SCLK"])
    assign(tf1, ["6", "11"], nets["GND"])
    assign(tf1, ["7"], nets["SD_MISO"])
    assign(by_ref["SW1"], ["1"], nets["EN"])
    assign(by_ref["SW1"], ["2"], nets["GND"])
    assign(by_ref["SW2"], ["1"], nets["BOOT"])
    assign(by_ref["SW2"], ["2"], nets["GND"])
    for pad, net_name in {
        "1": "3V3",
        "2": "GPIO4",
        "3": "SD_MISO",
        "4": "SD_MOSI",
        "5": "SD_SCLK",
        "6": "GPIO15",
        "7": "GPIO16",
        "8": "GPIO17",
        "9": "GPIO18",
        "10": "GPIO8",
        "11": "USB_D_N",
        "12": "USB_D_P",
        "13": "GPIO3",
        "14": "GND",
        "15": "3V3",
        "16": "ETH_MISO",
        "17": "ETH_MOSI",
        "18": "ETH_SCLK",
        "19": "ETH_CS",
        "20": "ETH_INT",
    }.items():
        assign(by_ref["J3"], [pad], nets[net_name])
    for pad, net_name in {
        "1": "5V",
        "2": "GND",
        "3": "U0_TXD",
        "4": "U0_RXD",
        "5": "EN",
        "6": "BOOT",
        "7": "GPIO1",
        "8": "GPIO2",
        "9": "GPIO41",
        "10": "GPIO40",
        "11": "GPIO39",
        "12": "GPIO38",
        "13": "GPIO21",
        "14": "GPIO46",
        "15": "GND",
        "16": "5V",
        "17": "GPIO35",
        "18": "GPIO36",
        "19": "GPIO37",
        "20": "GPIO45",
    }.items():
        assign(by_ref["J4"], [pad], nets[net_name])

    # Local decoupling and pull parts. These footprints are included so each
    # functional block has nearby real pads to connect during later refinement.
    assign_pair(by_ref["C1"], "1", nets["5V"], "2", nets["GND"])
    assign_pair(by_ref["C2"], "1", nets["3V3"], "2", nets["GND"])
    assign_pair(by_ref["L1"], "1", nets["3V3"], "2", nets["3V3A"])
    for ref in ["C9", "C10"]:
        assign_pair(by_ref[ref], "1", nets["3V3"], "2", nets["GND"])
    for ref in ["C11", "C12", "C13", "C14", "C15", "C16", "C17"]:
        assign_pair(by_ref[ref], "1", nets["3V3A"], "2", nets["GND"])
    for ref in ["C18", "C19"]:
        assign_pair(by_ref[ref], "1", nets["W5500_1V2O"], "2", nets["GND"])
    assign_pair(by_ref["C20"], "1", nets["W5500_TOCAP"], "2", nets["GND"])
    assign_pair(by_ref["C21"], "1", nets["RJ_TCT"], "2", nets["RJ_RCT"])
    assign_pair(by_ref["C22"], "1", nets["RJ_TD_P"], "2", nets["RJ_TD_N"])
    assign_pair(by_ref["C23"], "1", nets["RJ_RD_P"], "2", nets["RJ_RD_N"])
    assign_pair(by_ref["C24"], "1", nets["GNDPWR"], "2", nets["GND"])
    assign_pair(by_ref["R1"], "1", nets["EN"], "2", nets["3V3"])
    assign_pair(by_ref["R2"], "1", nets["BOOT"], "2", nets["3V3"])
    assign_pair(by_ref["R33"], "1", nets["CC1"], "2", nets["GND"])
    assign_pair(by_ref["R34"], "1", nets["CC2"], "2", nets["GND"])
    assign_pair(by_ref["R14"], "1", nets["XTAL1"], "2", nets["XTAL2"])
    assign_pair(by_ref["R19"], "1", nets["ETH_RST"], "2", nets["3V3"])
    assign_pair(by_ref["R20"], "1", nets["ETH_INT"], "2", nets["3V3"])
    assign_pair(by_ref["R21"], "1", nets["W5500_TXN_IC"], "2", nets["RJ_TD_N"])
    assign_pair(by_ref["R22"], "1", nets["W5500_TXP_IC"], "2", nets["RJ_TD_P"])
    assign_pair(by_ref["R23"], "1", nets["W5500_RXN_IC"], "2", nets["RJ_RD_N"])
    assign_pair(by_ref["R24"], "1", nets["W5500_RXP_IC"], "2", nets["RJ_RD_P"])
    assign_pair(by_ref["R25"], "1", nets["W5500_EXRES"], "2", nets["GND"])
    assign_pair(by_ref["R26"], "1", nets["RJ_TD_P"], "2", nets["3V3A"])
    assign_pair(by_ref["R27"], "1", nets["RJ_TD_N"], "2", nets["3V3A"])
    assign_pair(by_ref["R28"], "1", nets["RJ_RD_P"], "2", nets["3V3A"])
    assign_pair(by_ref["R29"], "1", nets["RJ_RD_N"], "2", nets["3V3A"])
    assign_pair(by_ref["R30"], "1", nets["RJ_TCT"], "2", nets["3V3A"])
    assign_pair(by_ref["R11"], "1", nets["PMODE0"], "2", nets["3V3A"])
    assign_pair(by_ref["R12"], "1", nets["PMODE1"], "2", nets["3V3A"])
    assign_pair(by_ref["R13"], "1", nets["PMODE2"], "2", nets["3V3A"])
    assign_pair(by_ref["R31"], "1", nets["ACTLED"], "2", nets["RJ_LED_VCC"])
    assign_pair(by_ref["R32"], "1", nets["LINKLED"], "2", nets["RJ_LED_VCC"])

    # Board outline: tall module, ESP32 and Ethernet at opposite ends.
    for a, c in [((0, 0), (54, 0)), ((54, 0), (54, 100)), ((54, 100), (0, 100)), ((0, 100), (0, 0))]:
        add_edge(b, a, c)
    # Placement guide lines only. Real routing should be done after footprint pin
    # mapping is reviewed against the chosen W5500/RJ45 parts.
    zone(b, nets["GND"], [(1, 1), (53, 1), (53, 99), (1, 99)])

    # Pads are assigned to nets so KiCad shows the real block-to-block ratsnest.
    # Physical copper routing is intentionally left for a finer interactive or
    # constraint-driven pass: a simple scripted route in this compact placement
    # crosses the ESP32, microSD and W5500 fine-pitch escape areas.

    text(b, "ESP32-S3-WROOM", 13, 4, 1.2)
    text(b, "ANTENNA KEEP-OUT", 13, 9, 1.0)
    text(b, "TF CARD", 20, 34, 1.0)
    text(b, "W5500", 20, 49, 1.0)
    text(b, "RJ45 edge", 18, 72, 1.0)
    text(b, "TOP SIDE ONLY", 17, 97, 1.0)

    pcbnew.SaveBoard(str(BOARD), b)


def project():
    PROJECT.write_text(
        '{\n'
        '  "board": { "design_settings": { "defaults": {} } },\n'
        '  "boards": [],\n'
        '  "cvpcb": {},\n'
        '  "erc": {},\n'
        '  "libraries": { "pinned_footprint_libs": [], "pinned_symbol_libs": [] },\n'
        f'  "meta": {{ "filename": "{PROJECT_NAME}.kicad_pro", "version": 1 }},\n'
        '  "net_settings": { "classes": [] },\n'
        '  "pcbnew": {},\n'
        '  "schematic": {}\n'
        '}\n'
    )


def status():
    STATUS.write_text(
        "# PCB Layout Status\n\n"
        f"Project: {PROJECT_TITLE}\n\n"
        "## Board Specifications\n"
        "- Size: 54 x 100 mm\n"
        "- Layers: 2 copper layers\n"
        "- Assembly: all intentional footprints on F.Cu/top side\n\n"
        "## Placement Intent\n"
        "- ESP32-S3-WROOM-1 at the top end with antenna toward the board edge.\n"
        "- RJ45 at the bottom end, opposite the ESP32 module.\n"
        "- microSD connector placed above the W5500 area, matching the T-ETH-Lite functional grouping.\n"
        "- W5500, 25 MHz crystal, straps and decoupling centered between ESP32 and RJ45.\n"
        "- USB-C/LDO on left-middle, close to power entry.\n"
        "- Reset and boot buttons near the lower left/right edges, like the reference board.\n"
        "- SMD GPIO headers on left/right edges to keep assembly top-side only.\n\n"
        "## Net Mapping\n"
        "- ETH_SCLK: GPIO10 -> W5500 SCLK\n"
        "- ETH_MISO: GPIO11 -> W5500 MISO\n"
        "- ETH_MOSI: GPIO12 -> W5500 MOSI\n"
        "- ETH_CS: GPIO9 -> W5500 SCSn\n"
        "- ETH_INT: GPIO13 -> W5500 INTn\n"
        "- ETH_RST: GPIO14 -> W5500 RSTn\n\n"
        "- SD_MISO: GPIO5 -> microSD DAT0\n"
        "- SD_MOSI: GPIO6 -> microSD CMD\n"
        "- SD_SCLK: GPIO7 -> microSD CLK\n"
        "- SD_CS: GPIO42 -> microSD DAT3/CD\n\n"
        "## Notes\n"
        "- This is a first-pass KiCad prototype, not a production-ready Ethernet layout.\n"
        "- The schematic is grouped into readable functional blocks: MAIN MCU, ETHERNET IC + XTAL, TYPE-C / POWER, MICRO SD, RJ45 / MAGNETICS, RESET / BOOT, and GPIO HEADERS / PICO.\n"
        "- Schematic readability rule: block-to-block connectivity should use net labels to avoid long cross-sheet wires; local circuitry inside each blue block should use visible wires where practical, with labels used only when they improve clarity or avoid accidental net merges.\n"
        "- PCB pads are assigned to block-to-block nets so KiCad displays the intended ratsnest for routing.\n"
        "- The SPI-to-Ethernet block now follows the provided W5500 module schematic reference: 3V3 to 3V3A bead/filter, W5500 local bulk/decoupling capacitors, PMODE pullups, 1V2O capacitors, 25 MHz crystal, 33 ohm TX/RX series resistors, and HR911105A MagJack LED nets.\n"
        "- The schematic uses labels for block-to-block connectivity, while keeping visible local wiring inside blocks such as TYPE-C / POWER, RESET / BOOT, RJ45 / MAGNETICS, and W5500 local passives.\n"
        "- USB-C now uses KiCad's 16-pin GCT USB4105 footprint so VBUS, CC1, CC2, D+, and D- are all represented on the PCB; R33/R34 provide the 5.1k Rd pulldowns for USB-C device mode.\n"
        "- ESP32 reset/boot, USB native pins, and microSD SPI nets are now named and matched between schematic and board: EN, BOOT, USB_D_N, USB_D_P, SD_MISO, SD_MOSI, SD_SCLK, and SD_CS.\n"
        "- GPIO side headers J3/J4 now expose named ESP32-S3 nets. Shared/internal functions keep their functional names, while spare pins are labeled GPIOxx or U0_TXD/U0_RXD.\n"
        "- Symbols and footprints are pulled from the installed official KiCad 9 libraries under /snap/kicad/22/usr/share/kicad.\n"
        "- ESP32-S3-WROOM-1, W5500, USB-C, microSD, RJ45 Hanrun, passives, crystal, buttons, mounting holes, headers and SOT-23-5 footprints use existing KiCad library assets.\n"
        "- AP2112K-3.3 is represented with KiCad's official AP2204K SOT-23-5 pin graphic and AP2112K value/footprint, because the AP2112K library symbol is inherited and did not load reliably when embedded by the generator.\n"
        "- microSD uses KiCad's Hirose DM3D-SF footprint because its local STEP model exists; the prior Molex 104031-0811 footprint referenced a missing STEP in this KiCad snap install.\n"
        "- RJ45/magnetics keeps KiCad's Hanrun HR911105A footprint for electrical/mechanical intent, but uses the project-local EasyEDA/LCSC C12074 HR911105A STEP model because the exact STEP referenced by KiCad is missing in this snap install.\n"
        "- HR911105A is intentionally preferred over a separate H1102NL transformer for this revision because it integrates RJ45, magnetics, and LEDs, reducing BOM count, PCB area, and Ethernet pair routing complexity.\n"
        "- H1102NL would only be added if the design changes to a plain RJ45 connector without integrated magnetics.\n"
        "- Differential Ethernet and USB routing should be impedance-reviewed before fabrication.\n"
        "\n## Latest Validation\n"
        "- Netlist export: passes with `kicad-cli sch export netlist`.\n"
        "- W5500/RJ45 block: schematic and PCB now use matching references and nets for U4 W5500, J5 HR911105A, Q2 25 MHz crystal, L1 3V3A bead, C9-C24, R11-R14, and R19-R32.\n"
        "- HR911105A integrated LINK/ACT LEDs are used; external D1/D2 LED placeholders and duplicate R5/R6 LED pullups were removed from this block.\n"
        "- ESP32/USB/power/microSD/reset/boot block: schematic and PCB now use matching references and nets for U1, J1, U3, TF1, SW1, SW2, C1, C2, R1, R2, R33, and R34.\n"
        "- GPIO/header block: J3/J4 are now synchronized with ESP32 pad nets, including 3V3/5V/GND rails, reset/boot, UART0, SD, USB, Ethernet SPI/control signals, and spare GPIO breakouts.\n"
        "- ERC: 242 current violations remain after adding local wiring inside the TYPE-C / POWER, RESET / BOOT, and RJ45 / MAGNETICS blocks; most items are endpoint-off-grid warnings plus remaining cleanup items, and no multiple-net-name merge is currently reported.\n"
        "- DRC: 54 current PCB violations and 185 unconnected items remain; no shorting-items or copper clearance errors are currently reported.\n"
        "- PCB state: pads are assigned to nets and KiCad displays the ratsnest, but copper traces are not routed yet.\n"
        "- Remaining work: add copper routing by block, then reduce intentional placeholder ERC/DRC warnings toward a fabrication-oriented review.\n"
        "- Physical copper routing is intentionally deferred to the next pass to avoid scripted shorts in the compact ESP32/microSD/W5500 escape area.\n"
    )


if __name__ == "__main__":
    project()
    schematic()
    board()
    status()
    print(f"Wrote {PROJECT}")
    print(f"Wrote {SCHEMATIC}")
    print(f"Wrote {BOARD}")
