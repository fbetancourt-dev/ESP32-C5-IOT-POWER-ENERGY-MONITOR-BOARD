#!/usr/bin/env python3
"""Generate the ATM90E36 energy-meter schematic sheet.

The source Eagle breakout is used as a topology/reference-design guide, but the
generated sheet is native KiCad and uses the project EasyEDA-imported
ATM90E36A-AU-R symbol/footprint.
"""

from __future__ import annotations

from pathlib import Path
import sys
from uuid import uuid4

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from tools.kicad_automation.hierarchy import ensure_sheet, update_sheet_instances
from tools.kicad_automation.schematic import (
    component_stub_with_label,
    extract_symbol_expr,
    global_label,
    no_connect,
    parse_symbol_pins,
    placed_symbol_pin_endpoint,
    schematic_block,
    symbol_instance,
    text_item,
    wire_segment,
)


PROJECT = REPO_ROOT / "hardware/ESP32-C5-IOT-POWER-ENERGY-MONITOR-BOARD"
ROOT = PROJECT / "ESP32-C5-IOT-POWER-ENERGY-MONITOR-BOARD.kicad_sch"
SHEET = PROJECT / "atm90e36-energy-meter.kicad_sch"
KICAD_SYMBOL_DIR = Path("/snap/kicad/22/usr/share/kicad/symbols")
ATM_SYMBOL_FILE = PROJECT / "lib/atm90e36/ATM90E36.kicad_sym"


ATM_SYMBOL_EXPR = extract_symbol_expr(ATM_SYMBOL_FILE.read_text(), "ATM90E36A-AU-R")
ATM_PINS = parse_symbol_pins(ATM_SYMBOL_EXPR)
CONNECTOR_SYMBOLS = (KICAD_SYMBOL_DIR / "Connector_Generic.kicad_sym").read_text()
CONN_01X02_PINS = parse_symbol_pins(extract_symbol_expr(CONNECTOR_SYMBOLS, "Conn_01x02"))
CONN_01X06_PINS = parse_symbol_pins(extract_symbol_expr(CONNECTOR_SYMBOLS, "Conn_01x06"))
GLOBAL_NETS = {
    "3V3",
    "+3V3",
    "GND",
    "ATM_MOSI",
    "ATM_MISO",
    "ATM_SCLK",
    "ATM_CS",
    "ATM_RESET",
    "ATM_IRQ0",
    "ATM_IRQ1",
    "ATM_WARN",
    "ATM_DMA",
    "ATM_PM0",
    "ATM_PM1",
    "ATM_CF1",
    "ATM_CF2",
    "ATM_CF3",
    "ATM_CF4",
    "ATM_ZX0",
    "ATM_ZX1",
    "ATM_ZX2",
    "UN_IN",
}


def uid() -> str:
    return str(uuid4())


def _balanced_expr(text: str, start: int) -> str:
    depth = 0
    for index in range(start, len(text)):
        if text[index] == "(":
            depth += 1
        elif text[index] == ")":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    raise ValueError("Unbalanced KiCad symbol library expression")


def embedded_symbol(lib_file: Path, lib_name: str, symbol_name: str) -> str:
    """Extract one library symbol and rename it for schematic embedding."""
    text = lib_file.read_text()
    marker = f'(symbol "{symbol_name}"'
    start = text.find(marker)
    if start < 0:
        raise ValueError(f"Missing symbol {symbol_name!r} in {lib_file}")
    expr = _balanced_expr(text, start)
    return expr.replace(f'(symbol "{symbol_name}"', f'(symbol "{lib_name}:{symbol_name}"', 1)


def embedded_lib_symbols() -> str:
    atm_symbol = ATM_SYMBOL_EXPR.replace(
        '(symbol "ATM90E36A-AU-R"',
        '(symbol "ATM90E36:ATM90E36A-AU-R"',
        1,
    )
    symbols = [
        atm_symbol,
        embedded_symbol(KICAD_SYMBOL_DIR / "Device.kicad_sym", "Device", "R"),
        embedded_symbol(KICAD_SYMBOL_DIR / "Device.kicad_sym", "Device", "C"),
        embedded_symbol(KICAD_SYMBOL_DIR / "Device.kicad_sym", "Device", "Crystal"),
        embedded_symbol(KICAD_SYMBOL_DIR / "Connector_Generic.kicad_sym", "Connector_Generic", "Conn_01x02"),
        embedded_symbol(KICAD_SYMBOL_DIR / "Connector_Generic.kicad_sym", "Connector_Generic", "Conn_01x06"),
    ]
    return "\n".join("    " + line if line else line for symbol_text in symbols for line in symbol_text.splitlines())


def symbol(
    lib_id: str,
    ref: str,
    value: str,
    x: float,
    y: float,
    *,
    footprint: str = "",
    datasheet: str = "~",
    pins: int | list[str] = 2,
    rotation: int = 0,
    ref_offset: tuple[float, float] = (-2.54, -5.08),
    val_offset: tuple[float, float] = (2.54, 5.08),
) -> str:
    pin_numbers = [str(i) for i in range(1, pins + 1)] if isinstance(pins, int) else pins
    return symbol_instance(
        lib_id,
        ref,
        value,
        (x, y),
        rotation=rotation,
        footprint=footprint,
        datasheet=datasheet,
        pin_numbers=pin_numbers,
        reference_offset=ref_offset,
        value_offset=val_offset,
    )


def label_kind(net_name: str) -> str:
    return "global" if net_name in GLOBAL_NETS else "local"


def stub_label(
    point: tuple[float, float],
    net_name: str,
    *,
    direction: str,
    shape: str = "input",
    length_mm: float = 3.81,
) -> list[str]:
    return component_stub_with_label(
        point,
        net_name,
        direction=direction,
        label_shape=shape,
        label_kind=label_kind(net_name),
        length_mm=length_mm,
    )


def cap(ref: str, value: str, x: float, y: float, top_net: str, bottom_net: str = "GND") -> list[str]:
    return [
        symbol("Device:C", ref, value, x, y, footprint="Capacitor_SMD:C_0603_1608Metric"),
        *stub_label((x, y - 3.81), top_net, direction="right"),
        *stub_label((x, y + 3.81), bottom_net, direction="right"),
    ]


def resistor(ref: str, value: str, x: float, y: float, top_net: str, bottom_net: str) -> list[str]:
    return [
        symbol("Device:R", ref, value, x, y, footprint="Resistor_SMD:R_0603_1608Metric"),
        *stub_label((x, y - 3.81), top_net, direction="right"),
        *stub_label((x, y + 3.81), bottom_net, direction="right"),
    ]


def two_pin_connector(ref: str, value: str, x: float, y: float, pin1: str, pin2: str) -> list[str]:
    at = (x, y)
    pin1_point = placed_symbol_pin_endpoint(at, CONN_01X02_PINS["1"])
    pin2_point = placed_symbol_pin_endpoint(at, CONN_01X02_PINS["2"])
    return [
        symbol(
            "Connector_Generic:Conn_01x02",
            ref,
            value,
            x,
            y,
            footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
        ),
        *stub_label(pin1_point, pin1, direction="left"),
        *stub_label(pin2_point, pin2, direction="left"),
    ]


def six_pin_connector(ref: str, value: str, x: float, y: float, nets: list[str]) -> list[str]:
    at = (x, y)
    items = [
        symbol(
            "Connector_Generic:Conn_01x06",
            ref,
            value,
            x,
            y,
            footprint="Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical",
            pins=6,
        )
    ]
    for index, net in enumerate(nets):
        pin_number = str(index + 1)
        items.extend(stub_label(placed_symbol_pin_endpoint(at, CONN_01X06_PINS[pin_number]), net, direction="left"))
    return items


def atm_pin_endpoint(pin_number: int, at: tuple[float, float] = (150.0, 90.0)) -> tuple[float, float]:
    """Return the imported EasyEDA symbol external endpoint for a pin."""
    return placed_symbol_pin_endpoint(at, ATM_PINS[str(pin_number)])


def generate_sheet() -> str:
    items: list[str] = []
    items.extend(
        schematic_block(
            "ATM90E36 ENERGY METER",
            (12, 12),
            (280, 190),
            notes=[
                "ATM90E36A-AU-R imported from EasyEDA/LCSC C481363; verify analog front-end values against final sensor ranges.",
                "SPI/control labels connect to the MCU sheet. Analog inputs use local labels to keep the sheet readable.",
            ],
        )
    )
    items.extend(schematic_block("METER IC / CLOCK / DECOUPLING", (95, 25), (215, 168)))
    items.extend(schematic_block("CURRENT TRANSFORMER INPUTS", (20, 25), (90, 150)))
    items.extend(schematic_block("VOLTAGE SENSE INPUTS", (220, 25), (270, 115)))
    items.extend(schematic_block("SPI / CONTROL HEADERS", (220, 120), (270, 180)))

    # Main energy-meter IC.
    items.append(
        symbol(
            "ATM90E36:ATM90E36A-AU-R",
            "U300",
            "ATM90E36A-AU-R",
            150,
            90,
            footprint="ATM90E36:TQFP-48_L7.0-W7.0-P0.50-LS9.0-BL",
            datasheet="https://www.lcsc.com/product-detail/PMIC-Current-Regulation_Microchip-Tech-ATM90E36A-AU-R_C481363.html",
            pins=[str(i) for i in range(1, 49)],
            ref_offset=(-4, -37),
            val_offset=(-12, 37),
        )
    )

    pin_nets = {
        1: "3V3A", 2: "GND", 3: "ATM_I1P", 4: "ATM_I1N", 5: "ATM_I2P", 6: "ATM_I2N",
        7: "ATM_I3P", 8: "ATM_I3N", 9: "ATM_I4P", 10: "ATM_I4N", 11: "ATM_VREF",
        12: "GND", 13: "ATM_V1P", 14: "ATM_V1N", 15: "ATM_V2P", 16: "ATM_V2N",
        17: "ATM_V3P", 18: "ATM_V3N", 19: "GND", 20: "ATM_OSCI", 21: "ATM_OSCO",
        22: "ATM_ZX0", 23: "ATM_ZX1", 24: "ATM_ZX2", 25: "ATM_CF1", 26: "ATM_CF2",
        27: "ATM_CF3", 28: "ATM_CF4", 29: "ATM_WARN", 30: "ATM_IRQ0", 31: "ATM_IRQ1",
        32: "GND", 33: "ATM_PM0", 34: "ATM_PM1", 36: "ATM_DMA", 37: "ATM_CS",
        38: "ATM_SCLK", 39: "ATM_MISO", 40: "ATM_MOSI", 41: "ATM_RESET",
        42: "ATM_VDD18", 43: "ATM_VDD18", 44: "GND", 47: "GND", 48: "3V3",
    }
    for pin_number, net in pin_nets.items():
        direction = "left" if pin_number <= 24 else "right"
        shape = "output" if net in {"ATM_MISO", "ATM_IRQ0", "ATM_IRQ1", "ATM_WARN", "ATM_CF1", "ATM_CF2", "ATM_CF3", "ATM_CF4"} else "input"
        items.extend(stub_label(atm_pin_endpoint(pin_number), net, direction=direction, shape=shape))
    for nc_pin in (35, 45, 46):
        items.append(no_connect(atm_pin_endpoint(nc_pin)))

    # Local power filtering and decoupling.
    items.extend(resistor("L300", "15uH/1A ferrite bead", 112, 34, "3V3", "3V3A"))
    for idx, (ref, value, net, x) in enumerate(
        [
            ("C300", "10u", "3V3", 104),
            ("C301", "100n", "3V3", 112),
            ("C302", "1u", "3V3A", 120),
            ("C303", "1u", "3V3A", 128),
            ("C304", "1u", "3V3A", 136),
            ("C305", "1u", "3V3A", 144),
            ("C306", "1u", "3V3A", 152),
            ("C307", "100n", "3V3A", 160),
            ("C308", "10n", "ATM_VDD18", 176),
            ("C309", "4.7u", "ATM_VDD18", 184),
        ]
    ):
        items.extend(cap(ref, value, x, 38, net))
    items.extend(cap("C310", "100n", 182, 108, "ATM_VREF"))
    items.extend(cap("C311", "10u", 190, 108, "ATM_VREF"))

    # Crystal network.
    items.append(symbol("Device:Crystal", "Y300", "25MHz", 124, 142, footprint="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm"))
    items.extend(stub_label((120.19, 142), "ATM_OSCI", direction="left"))
    items.extend(stub_label((127.81, 142), "ATM_OSCO", direction="right"))
    items.extend(cap("C312", "18pF", 116, 150, "ATM_OSCI"))
    items.extend(cap("C313", "18pF", 132, 150, "ATM_OSCO"))
    items.extend(resistor("R300", "1M", 124, 132, "ATM_OSCI", "ATM_OSCO"))

    # Current transformer connectors and burden/filter references.
    current_channels = [
        ("A", "J300", "ATM_I1P", "ATM_I1N", 42),
        ("B", "J301", "ATM_I2P", "ATM_I2N", 66),
        ("C", "J302", "ATM_I3P", "ATM_I3N", 90),
        ("N", "J303", "ATM_I4P", "ATM_I4N", 114),
    ]
    for index, (name, ref, p_net, n_net, y) in enumerate(current_channels):
        items.extend(two_pin_connector(ref, f"CT_{name}", 38, y, f"CT_{name}_P", f"CT_{name}_N"))
        items.extend(resistor(f"R{301 + index * 4}", "2.4R", 58, y - 2, f"CT_{name}_P", p_net))
        items.extend(resistor(f"R{302 + index * 4}", "2.4R", 66, y - 2, f"CT_{name}_N", n_net))
        items.extend(resistor(f"R{303 + index * 4}", "1K", 74, y - 2, p_net, "GND"))
        items.extend(cap(f"C{314 + index}", "18n", 82, y - 2, p_net, n_net))

    # Voltage sense terminals and divider/filter placeholders.
    items.extend(two_pin_connector("J304", "UA_UB", 236, 46, "UA_IN", "UB_IN"))
    items.extend(two_pin_connector("J305", "UC_UN", 236, 72, "UC_IN", "UN_IN"))
    voltage_channels = [
        ("A", "UA_IN", "ATM_V1P", "ATM_V1N", 246, "R317", "R318", "C318"),
        ("B", "UB_IN", "ATM_V2P", "ATM_V2N", 256, "R319", "R320", "C319"),
        ("C", "UC_IN", "ATM_V3P", "ATM_V3N", 266, "R321", "R322", "C320"),
    ]
    for _, source_net, p_net, n_net, x, r_hi, r_lo, c_ref in voltage_channels:
        items.extend(resistor(r_hi, "100K", x, 54, source_net, p_net))
        items.extend(resistor(r_lo, "1K", x, 74, p_net, "GND"))
        items.extend(cap(c_ref, "18n", x, 92, p_net, n_net))
    for ref, n_net, x in [("R323", "ATM_V1N", 246), ("R324", "ATM_V2N", 256), ("R325", "ATM_V3N", 266)]:
        items.extend(resistor(ref, "1K", x, 104, n_net, "GND"))

    # SPI/control/status headers and LED/debug output placeholders.
    items.extend(six_pin_connector("J306", "ATM90E36_SPI", 240, 138, ["3V3", "ATM_MOSI", "ATM_MISO", "ATM_SCLK", "ATM_CS", "GND"]))
    items.extend(six_pin_connector("J307", "ATM90E36_CTRL", 262, 138, ["ATM_DMA", "ATM_PM1", "ATM_PM0", "ATM_IRQ1", "ATM_IRQ0", "ATM_WARN"]))
    items.extend(resistor("R326", "10K", 230, 164, "3V3", "ATM_RESET"))
    items.extend(cap("C321", "100n", 240, 164, "ATM_RESET"))
    body = "\n".join(items)
    return f'''(kicad_sch
  (version 20250114)
  (generator "codex")
  (generator_version "9.0")
  (uuid "{uid()}")
  (paper "A3")
  (lib_symbols
{embedded_lib_symbols()}
  )
{body}
  (sheet_instances
    (path "/"
      (page "1")
    )
  )
  (embedded_fonts no)
)
'''


def main() -> None:
    SHEET.write_text(generate_sheet())
    ensure_sheet(
        ROOT,
        "ATM90E36 ENERGY METER",
        SHEET.name,
        at=(20, 80),
        size=(92, 40),
        update_instances=True,
    )
    update_sheet_instances(ROOT)


if __name__ == "__main__":
    main()
