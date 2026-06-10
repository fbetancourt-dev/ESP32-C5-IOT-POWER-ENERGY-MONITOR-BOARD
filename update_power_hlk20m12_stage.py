#!/usr/bin/env python3
"""Add an HLK-20M12 AC/DC input stage to the project power sheet and PCB."""

from __future__ import annotations

from pathlib import Path
import re
import sys

PROJECT = "ESP32-C5-IOT-POWER-ENERGY-MONITOR-BOARD"
ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
SCH = ROOT / "power-supply.kicad_sch"
PCB = ROOT / f"{PROJECT}.kicad_pcb"
SYM_TABLE = ROOT / "sym-lib-table"
FP_TABLE = ROOT / "fp-lib-table"
EXPORT = ROOT / "export"
POWER_BUDGET = ROOT / "power-budget.md"

sys.path.insert(0, str(REPO))
from tools.kicad_automation.schematic import (  # noqa: E402
    extract_symbol_expr,
    global_label,
    orthogonal_wires,
    parse_symbol_pins,
    placed_symbol_pin_endpoint,
    symbol_instance,
    text_item,
    uid,
    wire_segment,
)

GRID = 1.27


def add_table_entry(path: Path, name: str, entry: str) -> bool:
    text = path.read_text()
    if f'(name "{name}")' in text:
        return False
    insert_at = text.rfind("\n)")
    if insert_at < 0:
        raise RuntimeError(f"Could not update {path}")
    prefix = "" if text[:insert_at].endswith("\n") else "\n"
    path.write_text(text[:insert_at] + f"{prefix}  {entry}\n" + text[insert_at:])
    return True


def first_instance_path(schematic_text: str) -> str:
    match = re.search(r'\(path "([^"]+)"\s*\n\s*\(reference "', schematic_text)
    return match.group(1) if match else "/"


def pin_points(symbol_name: str, at: tuple[float, float], rotation: int = 0) -> dict[str, tuple[float, float]]:
    if symbol_name == "HLK-PM01":
        library = Path("/snap/kicad/22/usr/share/kicad/symbols/Converter_ACDC.kicad_sym")
    elif symbol_name in {"Fuse", "Varistor"}:
        library = Path("/snap/kicad/22/usr/share/kicad/symbols/Device.kicad_sym")
    elif symbol_name == "Conn_01x02":
        library = Path("/snap/kicad/22/usr/share/kicad/symbols/Connector_Generic.kicad_sym")
    else:
        raise ValueError(symbol_name)
    pins = parse_symbol_pins(extract_symbol_expr(library.read_text(), symbol_name))
    return {
        number: placed_symbol_pin_endpoint(at, pin, symbol_rotation=rotation, grid=GRID)
        for number, pin in pins.items()
    }


def gnd_symbol(at: tuple[float, float], reference: str, instance_path: str) -> str:
    x, y = at
    return f'''  (symbol (lib_id "power:GND") (at {x:.2f} {y:.2f} 0) (unit 1)
    (exclude_from_sim no)
    (in_bom no) (on_board no) (dnp no)
    (uuid "{uid()}")
    (property "Reference" "{reference}" (at {x:.2f} {y + 6.35:.2f} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (property "Value" "GND" (at {x:.2f} {y + 3.81:.2f} 0)
      (effects (font (size 1.27 1.27)))
    )
    (property "Footprint" "" (at {x:.2f} {y:.2f} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (property "Datasheet" "" (at {x:.2f} {y:.2f} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (pin "1" (uuid "{uid()}"))
    (instances
      (project "{PROJECT}"
        (path "{instance_path}"
          (reference "{reference}")
          (unit 1)
        )
      )
    )
  )
'''


def add_hlk_schematic_stage() -> bool:
    text = SCH.read_text()
    if "HLK-20M12" in text or '(property "Reference" "PS1"' in text:
        return False

    path = first_instance_path(text)
    j_at = (45.72, 35.56)
    f_at = (66.04, 35.56)
    rv_at = (91.44, 38.10)
    ps_at = (139.70, 38.10)
    gnd_at = (160.02, 45.72)

    j = pin_points("Conn_01x02", j_at)
    f = pin_points("Fuse", f_at, rotation=90)
    rv = pin_points("Varistor", rv_at)
    ps = pin_points("HLK-PM01", ps_at)

    items: list[str] = []
    items.append(text_item("AC MAINS INPUT / HLK-20M12", (35.56, 25.40), text_size_mils=60, bold=True))
    items.append(text_item("AC input feeds HLK-20M12, then the existing VIN_12V protection path.", (35.56, 50.80), text_size_mils=35))
    items.append(text_item("Do not use AC input and external VIN_12V input at the same time unless ORing is added.", (35.56, 54.61), text_size_mils=35))
    items.append(text_item("Maintain reinforced isolation clearance/creepage between AC primary and SELV/DC nets.", (35.56, 58.42), text_size_mils=35))

    items.append(
        symbol_instance(
            "Connector_Generic:Conn_01x02",
            "J2",
            "AC_IN_L_N",
            j_at,
            footprint="TerminalBlock_CUI:TerminalBlock_CUI_TB007-508-02_1x02_P5.08mm_Horizontal",
            datasheet="~",
            description="AC mains input connector, L/N",
            pin_numbers=["1", "2"],
            instance_path=path,
            project_name=PROJECT,
        )
    )
    items.append(
        symbol_instance(
            "Device:Fuse",
            "F2",
            "T500mA 250VAC",
            f_at,
            rotation=90,
            footprint="Fuse:Fuseholder_Clip-5x20mm_Littelfuse_111_Inline_P20.00x5.00mm_D1.05mm_Horizontal",
            datasheet="~",
            description="Line fuse for HLK-20M12 AC input. Verify rating for local mains and enclosure.",
            pin_numbers=["1", "2"],
            reference_offset=(-2.54, -5.08),
            value_offset=(-3.81, 5.08),
            instance_path=path,
            project_name=PROJECT,
        )
    )
    items.append(
        symbol_instance(
            "Device:Varistor",
            "RV1",
            "MOV 275VAC",
            rv_at,
            footprint="Varistor:RV_Disc_D15.5mm_W5mm_P7.5mm",
            datasheet="~",
            description="MOV across fused AC line and neutral. Verify MOV energy rating before manufacture.",
            pin_numbers=["1", "2"],
            reference_offset=(-2.54, -6.35),
            value_offset=(2.54, 6.35),
            instance_path=path,
            project_name=PROJECT,
        )
    )
    items.append(
        symbol_instance(
            "Converter_ACDC:HLK-PM01",
            "PS1",
            "HLK-20M12",
            ps_at,
            footprint="Converter_ACDC:Converter_ACDC_Hi-Link_HLK-20Mxx",
            datasheet="https://h.hlktech.com/download/ACDC%E7%94%B5%E6%BA%90%E6%A8%A1%E5%9D%9720W%E7%B3%BB%E5%88%97/1/%E6%B5%B7%E5%87%8C%E7%A7%9120W%E7%B3%BB%E5%88%97%E7%94%B5%E6%BA%90%E6%A8%A1%E5%9D%97%E8%A7%84%E6%A0%BC%E4%B9%A6V1.6.pdf",
            description="Hi-Link compact AC/DC board mount power module, 20W 12V",
            pin_numbers=["1", "2", "3", "4"],
            reference_offset=(-2.54, -8.89),
            value_offset=(-3.81, 8.89),
            instance_path=path,
            project_name=PROJECT,
        )
    )
    items.append(gnd_symbol(gnd_at, "#PWR0100", path))

    # Input connector and AC protection wiring.
    items.append(wire_segment(j["1"], f["1"], GRID))
    items.append(wire_segment(f["2"], ps["1"], GRID))
    items.extend(orthogonal_wires(j["2"], ps["2"], mode="horizontal-first", grid=GRID))
    items.extend(orthogonal_wires(rv["1"], (rv["1"][0], ps["1"][1]), mode="vertical-first", grid=GRID))
    items.extend(orthogonal_wires(rv["2"], (rv["2"][0], ps["2"][1]), mode="vertical-first", grid=GRID))
    items.append(wire_segment(ps["4"], (157.48, ps["4"][1]), GRID))
    items.append(wire_segment(ps["3"], (157.48, ps["3"][1]), GRID))
    items.extend(orthogonal_wires((157.48, ps["3"][1]), gnd_at, mode="horizontal-first", grid=GRID))

    # Labels keep the AC stage readable and tie the HLK output into the existing DC input path.
    items.append(global_label("AC_L", (36.83, j["1"][1]), rotation=180, shape="input", h_align="right"))
    items.append(wire_segment((36.83, j["1"][1]), j["1"], GRID))
    items.append(global_label("AC_N", (36.83, j["2"][1]), rotation=180, shape="input", h_align="right"))
    items.append(wire_segment((36.83, j["2"][1]), j["2"], GRID))
    items.append(global_label("AC_L_FUSED", (91.44, ps["1"][1] - 2.54), rotation=0, shape="output"))
    items.extend(orthogonal_wires((91.44, ps["1"][1] - 2.54), (91.44, ps["1"][1]), mode="vertical-first", grid=GRID))
    items.append(global_label("VIN_12V", (157.48, ps["4"][1]), rotation=0, shape="output"))

    insert_at = text.rfind("\n)")
    if insert_at < 0:
        raise RuntimeError("Could not append HLK schematic stage")
    SCH.write_text(text[:insert_at] + "\n" + "".join(items) + text[insert_at:])
    return True


def add_library_entries() -> None:
    add_table_entry(
        SYM_TABLE,
        "Converter_ACDC",
        '(lib (name "Converter_ACDC")(type "KiCad")(uri "${KICAD9_SYMBOL_DIR}/Converter_ACDC.kicad_sym")(options "")(descr "KiCad official AC/DC converter symbols used by HLK-20M12"))',
    )
    for name, uri, descr in [
        ("Converter_ACDC", "${KICAD9_FOOTPRINT_DIR}/Converter_ACDC.pretty", "KiCad official AC/DC converter footprints used by HLK-20M12"),
        ("TerminalBlock_CUI", "${KICAD9_FOOTPRINT_DIR}/TerminalBlock_CUI.pretty", "KiCad official CUI terminal block footprints used by AC input"),
        ("Fuse", "${KICAD9_FOOTPRINT_DIR}/Fuse.pretty", "KiCad official fuse footprints used by AC input protection"),
        ("Varistor", "${KICAD9_FOOTPRINT_DIR}/Varistor.pretty", "KiCad official MOV/varistor footprints used by AC input protection"),
    ]:
        add_table_entry(
            FP_TABLE,
            name,
            f'(lib (name "{name}")(type "KiCad")(uri "{uri}")(options "")(descr "{descr}"))',
        )


def write_power_budget() -> None:
    POWER_BUDGET.write_text(
        """# Power Budget

## AC/DC Input

- AC/DC module: Hi-Link HLK-20M12.
- Rated output: 12 VDC, 20 W maximum.
- Ideal maximum 12 V output current: 20 W / 12 V = 1.67 A.
- Recommended preliminary design budget before thermal validation: 70-80% of rating, about 14-16 W.

## Downstream Rails

- 5 V rail: AP63205WU-7 fixed 5 V synchronous buck, 2 A maximum.
- 3.3 V rail: AP63203WU-7 fixed 3.3 V synchronous buck, 2 A maximum.
- Worst-case buck output load if both rails are fully loaded: 5 V * 2 A + 3.3 V * 2 A = 16.6 W.
- At about 90% buck efficiency this draws roughly 18.4 W from the 12 V rail, which is inside the 20 W HLK rating but leaves little thermal and accessory margin.

## Notes Before Manufacturing

- Verify AC fuse type/rating for the target mains voltage, expected fault conditions, and enclosure.
- Verify MOV voltage and energy rating for the target mains region.
- Maintain reinforced-isolation clearance/creepage between AC primary and SELV/DC circuitry.
- Do not use the AC input and the external VIN_12V input at the same time unless an ORing/interlock stage is added.
"""
    )


def add_hlk_pcb_stage() -> None:
    try:
        import pcbnew
    except ImportError:
        print("pcbnew not available; schematic updated but PCB placement skipped", file=sys.stderr)
        return

    board = pcbnew.LoadBoard(str(PCB))

    def net(name: str):
        existing = board.FindNet(name)
        if existing:
            return existing
        item = pcbnew.NETINFO_ITEM(board, name)
        board.Add(item)
        return item

    nets = {
        "AC_L": net("AC_L"),
        "AC_N": net("AC_N"),
        "AC_L_FUSED": net("AC_L_FUSED"),
        "VIN_12V": net("VIN_12V"),
        "GND": net("GND"),
    }

    def load_fp(lib: str, footprint: str, ref: str, value: str, pos: tuple[float, float], orientation: float = 0.0):
        existing = board.FindFootprintByReference(ref)
        if existing:
            fp = existing
        else:
            fp = pcbnew.FootprintLoad(lib, footprint)
            if fp is None:
                raise RuntimeError(f"Missing footprint {lib}:{footprint}")
            fp.SetReference(ref)
            board.Add(fp)
        fp.SetValue(value)
        fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(pos[0]), pcbnew.FromMM(pos[1])))
        fp.SetOrientationDegrees(orientation)
        fp.SetLayer(pcbnew.F_Cu)
        return fp

    j2 = load_fp(
        "/snap/kicad/22/usr/share/kicad/footprints/TerminalBlock_CUI.pretty",
        "TerminalBlock_CUI_TB007-508-02_1x02_P5.08mm_Horizontal",
        "J2",
        "AC_IN_L_N",
        (18.0, 28.0),
        0,
    )
    f2 = load_fp(
        "/snap/kicad/22/usr/share/kicad/footprints/Fuse.pretty",
        "Fuseholder_Clip-5x20mm_Littelfuse_111_Inline_P20.00x5.00mm_D1.05mm_Horizontal",
        "F2",
        "T500mA 250VAC",
        (48.0, 28.0),
        0,
    )
    rv1 = load_fp(
        "/snap/kicad/22/usr/share/kicad/footprints/Varistor.pretty",
        "RV_Disc_D15.5mm_W5mm_P7.5mm",
        "RV1",
        "MOV 275VAC",
        (74.0, 35.0),
        0,
    )
    ps1 = load_fp(
        "/snap/kicad/22/usr/share/kicad/footprints/Converter_ACDC.pretty",
        "Converter_ACDC_Hi-Link_HLK-20Mxx",
        "PS1",
        "HLK-20M12",
        (96.0, 28.0),
        0,
    )

    assignments = {
        "J2": {"1": "AC_L", "2": "AC_N"},
        "F2": {"1": "AC_L", "2": "AC_L_FUSED"},
        "RV1": {"1": "AC_L_FUSED", "2": "AC_N"},
        "PS1": {"1": "AC_L_FUSED", "2": "AC_N", "3": "GND", "4": "VIN_12V"},
    }
    for fp in [j2, f2, rv1, ps1]:
        for pad in fp.Pads():
            name = pad.GetNumber()
            net_name = assignments[fp.GetReference()].get(name)
            if net_name:
                pad.SetNet(nets[net_name])

    # Visual isolation guide on silkscreen and user drawings. This is not a
    # substitute for a final regulatory clearance/creepage review.
    if "HLK20M12_AC_SELV_BOUNDARY" not in PCB.read_text():
        layer = pcbnew.User_1
        shape = pcbnew.PCB_SHAPE(board)
        shape.SetLayer(layer)
        shape.SetShape(pcbnew.SHAPE_T_SEGMENT)
        shape.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(0), pcbnew.FromMM(82)))
        shape.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(220), pcbnew.FromMM(82)))
        shape.SetWidth(pcbnew.FromMM(0.25))
        board.Add(shape)

        text = pcbnew.PCB_TEXT(board)
        text.SetText("HLK20M12_AC_SELV_BOUNDARY - VERIFY CLEARANCE/CREEPAGE")
        text.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(6), pcbnew.FromMM(79)))
        text.SetLayer(pcbnew.F_SilkS)
        text.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.2), pcbnew.FromMM(1.2)))
        board.Add(text)

    pcbnew.SaveBoard(str(PCB), board)


def main() -> None:
    EXPORT.mkdir(exist_ok=True)
    add_library_entries()
    changed = add_hlk_schematic_stage()
    write_power_budget()
    add_hlk_pcb_stage()
    print("HLK-20M12 AC input stage added" if changed else "HLK-20M12 AC input stage already present")


if __name__ == "__main__":
    main()
