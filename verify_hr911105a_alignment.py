#!/usr/bin/env python3
"""Check visible HR911105A STEP pin/post centers against PCB drill centers."""

from __future__ import annotations

from pathlib import Path

import pcbnew


ROOT = Path(__file__).resolve().parent
BOARD = ROOT / "ESP32-C5-IOT-POWER-ENERGY-MONITOR-BOARD.kicad_pcb"
REFERENCE = "J10"

# Centers read from the visible through-hole tails/posts in the EasyEDA/LCSC
# C12074 STEP geometry. KiCad renders this STEP Y mirrored relative to PCB Y.
STEP_TAIL_CENTERS_MM = {
    "1": (-4.445, 6.555),
    "2": (-3.175, 9.095),
    "3": (-1.905, 6.555),
    "4": (-0.635, 9.095),
    "5": (0.635, 6.555),
    "6": (1.905, 9.095),
    "7": (3.175, 6.555),
    "8": (4.445, 9.095),
    "MECH1": (-5.715, 0.205),
    "MECH2": (5.715, 0.205),
}


def to_mm(value: int) -> float:
    return pcbnew.ToMM(value)


def keyed_pad_centers(fp: pcbnew.FOOTPRINT) -> dict[str, tuple[float, float]]:
    centers: dict[str, tuple[float, float]] = {}
    unnamed = []
    shields = []

    for pad in fp.Pads():
        rel = pad.GetFPRelativePosition()
        xy = (to_mm(rel.x), to_mm(rel.y))
        number = pad.GetNumber()
        if not number:
            unnamed.append(xy)
        elif number == "SH":
            shields.append(xy)
        elif number in {"SH1", "SH2"}:
            shields.append(xy)
        else:
            centers[number] = xy

    for prefix, items in (("MECH", unnamed), ("SH", shields)):
        for index, xy in enumerate(sorted(items), start=1):
            centers[f"{prefix}{index}"] = xy

    return centers


def main() -> int:
    board = pcbnew.LoadBoard(str(BOARD))
    fp = board.FindFootprintByReference(REFERENCE)
    if fp is None:
        raise SystemExit(f"{REFERENCE} not found")

    models = list(fp.Models())
    if not models:
        raise SystemExit(f"{REFERENCE} has no 3D model")
    model = models[0]
    offset = (model.m_Offset.x, model.m_Offset.y)

    board_centers = keyed_pad_centers(fp)

    worst = 0.0
    print(f"{REFERENCE} model offset: x={offset[0]:.3f} mm, y={offset[1]:.3f} mm")
    for key, source_xy in STEP_TAIL_CENTERS_MM.items():
        model_xy = (source_xy[0] + offset[0], -source_xy[1] + offset[1])
        pad_xy = board_centers[key]
        dx = model_xy[0] - pad_xy[0]
        dy = model_xy[1] - pad_xy[1]
        err = (dx * dx + dy * dy) ** 0.5
        worst = max(worst, err)
        print(
            f"{key:>6}: model=({model_xy[0]:7.3f},{model_xy[1]:7.3f}) "
            f"pad=({pad_xy[0]:7.3f},{pad_xy[1]:7.3f}) "
            f"delta=({dx:+.3f},{dy:+.3f}) err={err:.3f} mm"
        )

    print(f"worst_error={worst:.3f} mm")
    return 0 if worst <= 0.03 else 1


if __name__ == "__main__":
    raise SystemExit(main())
