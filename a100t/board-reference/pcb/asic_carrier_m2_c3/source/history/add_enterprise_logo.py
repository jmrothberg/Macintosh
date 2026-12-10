"""Add the user-supplied Enterprise artwork as a small front silkscreen footprint."""

from pathlib import Path
import hashlib

from PIL import Image
import pcbnew as p


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "sources" / "enterprise.webp"
LIBRARY = ROOT / "library" / "JMR.pretty"
FOOTPRINT = LIBRARY / "Logo_USS_Enterprise.kicad_mod"
BOARD = ROOT / "jmr_carrier_c2.kicad_pcb"

# Small front-side mark between the VGA and USB-console connectors.
TARGET_WIDTH_MM = 16.5
PIXEL_MM = 0.10
POSITION_MM = (135.0, 29.5)


image = Image.open(SOURCE).convert("L")
mask = image.point(lambda value: 255 if value < 128 else 0)
bounds = mask.getbbox()
if bounds is None:
    raise RuntimeError("Enterprise artwork contains no dark pixels")
mask = mask.crop(bounds)
width_px = round(TARGET_WIDTH_MM / PIXEL_MM)
height_px = max(1, round(width_px * mask.height / mask.width))
mask = mask.resize((width_px, height_px), Image.Resampling.LANCZOS)
mask = mask.point(lambda value: 255 if value >= 128 else 0)

lines = [
    '(footprint "Logo_USS_Enterprise"',
    '  (version 20241229)',
    '  (generator "add_enterprise_logo.py")',
    '  (layer "F.Cu")',
    '  (descr "User-supplied USS Enterprise NCC-1701 artwork; front silkscreen")',
    '  (attr board_only exclude_from_pos_files exclude_from_bom)',
    '  (fp_text reference "G***" (at 0 0) (layer "F.SilkS") hide',
    '    (effects (font (size 1 1) (thickness 0.15))))',
    '  (fp_text value "USS ENTERPRISE NCC-1701" (at 0 0) (layer "F.Fab") hide',
    '    (effects (font (size 1 1) (thickness 0.15))))',
]

x0 = -width_px * PIXEL_MM / 2
y0 = -height_px * PIXEL_MM / 2
pixels = mask.load()
rectangle_count = 0
for row in range(height_px):
    column = 0
    while column < width_px:
        while column < width_px and pixels[column, row] == 0:
            column += 1
        start = column
        while column < width_px and pixels[column, row] != 0:
            column += 1
        if start == column:
            continue
        left = x0 + start * PIXEL_MM
        right = x0 + column * PIXEL_MM
        top = y0 + row * PIXEL_MM
        bottom = top + PIXEL_MM
        lines.append(
            f'  (fp_rect (start {left:.3f} {top:.3f}) '
            f'(end {right:.3f} {bottom:.3f}) '
            '(stroke (width 0) (type solid)) (fill solid) (layer "F.SilkS"))'
        )
        rectangle_count += 1
lines.append('  (embedded_fonts no)')
lines.append(')')
FOOTPRINT.write_text("\n".join(lines) + "\n")

board = p.LoadBoard(str(BOARD))
for existing in list(board.GetFootprints()):
    if existing.GetReference() == "LOGO1":
        board.Remove(existing)

logo = p.FootprintLoad(str(LIBRARY), "Logo_USS_Enterprise")
if logo is None:
    raise RuntimeError("Generated Enterprise footprint could not be loaded")
logo.SetFPID(p.LIB_ID("JMR", "Logo_USS_Enterprise"))
logo.SetReference("LOGO1")
logo.SetValue("USS ENTERPRISE NCC-1701")
logo.SetPosition(
    p.VECTOR2I(p.FromMM(POSITION_MM[0]), p.FromMM(POSITION_MM[1]))
)
board.Add(logo)

project = BOARD.with_suffix(".kicad_pro")
project_bytes = project.read_bytes()
p.SaveBoard(str(BOARD), board)
project.write_bytes(project_bytes)

report = ROOT / "review" / "enterprise-logo-audit.txt"
report.write_text(
    "Enterprise front-silkscreen artwork\n"
    f"Source SHA-256: {hashlib.sha256(SOURCE.read_bytes()).hexdigest()}\n"
    f"Rendered width: {TARGET_WIDTH_MM:.2f} mm\n"
    f"Rendered height: {height_px * PIXEL_MM:.2f} mm\n"
    f"Minimum raster feature: {PIXEL_MM:.2f} mm\n"
    f"Placement center: X {POSITION_MM[0]:.2f} mm, Y {POSITION_MM[1]:.2f} mm\n"
    "Layer: F.Silkscreen\n"
    f"Filled rectangles: {rectangle_count}\n"
    "No pads, nets, copper, drills, or component positions are part of this footprint.\n"
)
print(
    f"Added LOGO1 to front silkscreen: {TARGET_WIDTH_MM:.2f} x "
    f"{height_px * PIXEL_MM:.2f} mm, {rectangle_count} filled runs"
)
