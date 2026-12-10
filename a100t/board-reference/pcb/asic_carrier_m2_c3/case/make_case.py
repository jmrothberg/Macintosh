#!/usr/bin/env python3
"""3D-printable case for the C3 ASIC carrier (166 x 114 x 1.6 mm).

Writes three binary STL files next to this script:
  c3_case_base.stl          bottom shell, standoffs, connector openings
  c3_case_lid.stl           top, LED holes, power-switch slot, reset hole
  c3_case_reset_button.stl  loose plunger so the reset button can be pressed

Board coordinates below are millimetres from the USB/VGA corner (the short
edge that has USB-C, the keyboard jack, VGA and the micro-USB console).
X runs toward the micro-USB end. Y runs toward the microSD / audio edge.

The STL files beside this script are already built. Rebuilding needs the
manifold3d Python package, then: python3 make_case.py

Print the base and the lid with the outside flat on the bed, openings upward.
No supports. 0.2 mm layers, 4 perimeters, 15% infill. PLA or PETG.
The reset plunger prints cap-down.

Hardware:
  4x M3x6 screws and 4x M3 nuts  hold the board on the standoffs
  4x M3x8 screws and 4x M3 nuts  hold the lid on the corner posts
"""

import math
import struct
from pathlib import Path

import manifold3d as m3d

m3d.set_circular_segments(64)

# --- board, from the KiCad PCB, origin at the USB/VGA corner ---
BOARD_X = 166.0
BOARD_Y = 114.0
PCB_T = 1.6
# M3 holes, 4 mm in from each corner
MOUNT = ((4.0, 4.0), (162.0, 4.0), (4.0, 110.0), (162.0, 110.0))

# Courtyard centers on that same origin.
USB_C = (17.0, 0.0)       # J1, shell sits on the board edge
USB_A = (44.0, 0.0)       # J2 keyboard, body is 7.73 mm tall
VGA = (92.0, 0.0)         # J3, metal shell sticks about 6 mm past the edge
MICRO_USB = (132.0, 0.0)  # J4 console
AUDIO = (67.9, 108.8)     # J9, plug axis
SD = (102.0, 114.0)       # J5, card inserts from this edge
# Lid features
SWITCH = (10.5, 38.6)     # SW2 slide knob
LEDS = (
    (29.0, 5.0),    # POWER
    (29.0, 10.0),   # RAILS OK
    (29.0, 15.0),   # RESET lamp
    (33.0, 95.0),   # RUN
    (42.0, 95.0),   # HALT
    (51.0, 107.0),  # TRAP
)
RESET = (40.3, 106.3)     # SW1 button center

# --- case ---
WALL = 2.2
FLOOR = 2.8
STANDOFF_H = 5.0          # clears the through-hole leads under the board
ABOVE = 16.0              # room over the board for the VGA shell and modules
LID_T = 2.4
BAY = 10.5                # empty strip each side of the board for the lid posts
GAP_X = 0.5
FRONT_GAP = 0.4           # USB faces sit just inside the front wall
BACK_GAP = 0.5
CORNER_R = 4.0
POST_R = 4.2
NUT_AF = 5.9              # M3 nut is 5.5 mm across flats; this lets it drop in
NUT_H = 2.5

BOARD_TOP = FLOOR + STANDOFF_H + PCB_T
WALL_TOP = BOARD_TOP + ABOVE

BOARD_X0 = WALL + BAY
BOARD_Y0 = WALL + FRONT_GAP
OUTER_X = BOARD_X0 + BOARD_X + GAP_X + BAY + WALL
OUTER_Y = BOARD_Y0 + BOARD_Y + BACK_GAP + WALL


def rounded_box(w, d, h, radius):
    """Solid rounded rectangle in the +X +Y quadrant, base on z=0."""
    profile = m3d.CrossSection.square((w - 2 * radius, d - 2 * radius), True)
    profile = profile.offset(radius, m3d.JoinType.Round, 2.0, 24)
    return m3d.Manifold.extrude(profile, h).translate((w / 2, d / 2, 0))


def cyl(h, r, segs=48):
    return m3d.Manifold.cylinder(h, r, r, segs)


def hex_prism(across_flats, h):
    radius = across_flats / math.sqrt(3.0)
    pts = [
        (radius * math.cos(math.radians(60 * i + 30)),
         radius * math.sin(math.radians(60 * i + 30)))
        for i in range(6)
    ]
    return m3d.Manifold.extrude(m3d.CrossSection([pts]), h)


def along_y(length, radius):
    """Cylinder centered on the origin, axis parallel to Y."""
    return cyl(length, radius).translate((0, 0, -length / 2)).rotate((90, 0, 0))


def box_at(cx, cy, z0, sx, sy, sz):
    return m3d.Manifold.cube((sx, sy, sz)).translate((cx - sx / 2, cy - sy / 2, z0))


def board_xy(bx, by):
    return (BOARD_X0 + bx, BOARD_Y0 + by)


def corner_posts():
    """Four posts bitten into the side walls. Lid screws land here."""
    ys = (WALL + POST_R - 0.4, OUTER_Y - WALL - POST_R + 0.4)
    xs = (WALL + POST_R - 0.4, OUTER_X - WALL - POST_R + 0.4)
    posts = []
    for x in xs:
        for y in ys:
            post = cyl(WALL_TOP - FLOOR + 0.2, POST_R).translate((x, y, FLOOR - 0.1))
            pocket = hex_prism(NUT_AF, NUT_H + 1.6).translate((x, y, WALL_TOP - NUT_H))
            relief = cyl(6.0, 1.7).translate((x, y, WALL_TOP - NUT_H - 5.5))
            posts.append(post - pocket - relief)
    return posts


def standoffs():
    """Board sits on these. An M3 nut drops in the top; an M3x6 comes from above."""
    parts = []
    for bx, by in MOUNT:
        x, y = board_xy(bx, by)
        stand = cyl(STANDOFF_H + 0.2, 3.6).translate((x, y, FLOOR - 0.1))
        pocket = hex_prism(NUT_AF, NUT_H + 0.4).translate(
            (x, y, FLOOR + STANDOFF_H - NUT_H))
        relief = cyl(STANDOFF_H, 1.7).translate((x, y, FLOOR))
        parts.append(stand - pocket - relief)
    return parts


def front_cutouts():
    """Openings in the USB/VGA wall. Cutters extend through the wall."""
    y = WALL / 2
    cuts = []
    # width, height, z above the board top, center x in board coordinates
    openings = (
        (13.0, 8.0, 0.2, USB_C[0]),       # USB-C plug
        (16.5, 10.0, 0.2, USB_A[0]),      # USB-A keyboard, shell is 7.7 mm tall
        (36.0, 15.0, -0.6, VGA[0]),       # VGA shell, ~6 mm past the board
        (12.0, 7.5, 0.2, MICRO_USB[0]),   # micro-USB console
    )
    for width, height, z0, bx in openings:
        x, _ = board_xy(bx, 0)
        cuts.append(box_at(x, y, BOARD_TOP + z0, width, WALL + 4, height))
    return cuts


def rear_cutouts():
    cuts = []
    # 3.5 mm plug. The jack axis is a few mm in from the edge; an 8 mm hole
    # still meets it through the wall.
    ax, ay = board_xy(*AUDIO)
    cuts.append(along_y(WALL + 8, 4.0).translate((ax, OUTER_Y - WALL / 2, BOARD_TOP + 3.6)))
    # microSD. Tall enough for a fingertip to push the card in.
    sx, _ = board_xy(SD[0], 0)
    cuts.append(box_at(sx, OUTER_Y - WALL / 2, BOARD_TOP - 0.2, 20.0, WALL + 4, 12.0))
    return cuts


def build_base():
    outer = rounded_box(OUTER_X, OUTER_Y, WALL_TOP, CORNER_R)
    inner_w = OUTER_X - 2 * WALL
    inner_d = OUTER_Y - 2 * WALL
    inner = rounded_box(inner_w, inner_d, WALL_TOP - FLOOR + 1, max(CORNER_R - WALL, 0.8))
    inner = inner.translate((WALL, WALL, FLOOR))
    base = outer - inner
    for part in corner_posts() + standoffs():
        base = base + part
    for cut in front_cutouts() + rear_cutouts():
        base = base - cut
    return base


def lid_slot(cx, cy, sx, sy, radius):
    """Rounded rectangular hole through the lid."""
    profile = m3d.CrossSection.square((sx - 2 * radius, sy - 2 * radius), True)
    profile = profile.offset(radius, m3d.JoinType.Round, 2.0, 16)
    solid = m3d.Manifold.extrude(profile, LID_T + 2).translate((cx, cy, -1))
    return solid


def build_lid():
    lid = rounded_box(OUTER_X, OUTER_Y, LID_T, CORNER_R)
    ys = (WALL + POST_R - 0.4, OUTER_Y - WALL - POST_R + 0.4)
    xs = (WALL + POST_R - 0.4, OUTER_X - WALL - POST_R + 0.4)
    for x in xs:
        for y in ys:
            lid = lid - cyl(LID_T + 2, 1.7).translate((x, y, -1))
    for bx, by in LEDS:
        x, y = board_xy(bx, by)
        lid = lid - cyl(LID_T + 2, 2.3).translate((x, y, -1))
    sx, sy = board_xy(*SWITCH)
    lid = lid - lid_slot(sx, sy, 18.0, 16.0, 3.0)
    rx, ry = board_xy(*RESET)
    lid = lid - cyl(LID_T + 2, 4.2).translate((rx, ry, -1))
    return lid


def build_plunger():
    """Cap stays above the lid. Shaft reaches the reset button."""
    cap = cyl(2.2, 7.0, 48)
    shaft = cyl(12.0, 3.6, 40).translate((0, 0, 2.2))
    return cap + shaft


def write_stl(path, solid):
    if solid.is_empty() or solid.status() != m3d.Error.NoError:
        raise SystemExit(f"{path.name}: mesh is empty or not valid ({solid.status()})")
    mesh = solid.to_mesh()
    verts = mesh.vert_properties
    tris = mesh.tri_verts
    header = f"JMR C3 case {path.name}".encode("ascii")[:80].ljust(80, b" ")
    with path.open("wb") as handle:
        handle.write(header)
        handle.write(struct.pack("<I", len(tris)))
        for a, b, c in tris:
            p = verts[int(a)][:3]
            q = verts[int(b)][:3]
            r = verts[int(c)][:3]
            ux, uy, uz = q[0] - p[0], q[1] - p[1], q[2] - p[2]
            vx, vy, vz = r[0] - p[0], r[1] - p[1], r[2] - p[2]
            nx = uy * vz - uz * vy
            ny = uz * vx - ux * vz
            nz = ux * vy - uy * vx
            length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            handle.write(struct.pack(
                "<12fH",
                nx / length, ny / length, nz / length,
                float(p[0]), float(p[1]), float(p[2]),
                float(q[0]), float(q[1]), float(q[2]),
                float(r[0]), float(r[1]), float(r[2]),
                0,
            ))
    box = solid.bounding_box()
    print(f"{path.name}: {len(tris)} triangles, "
          f"{box[3] - box[0]:.1f} x {box[4] - box[1]:.1f} x {box[5] - box[2]:.1f} mm")


def main():
    folder = Path(__file__).resolve().parent
    print(f"outer {OUTER_X:.1f} x {OUTER_Y:.1f} mm, wall top {WALL_TOP:.1f} mm")
    print(f"board origin in the case: ({BOARD_X0:.1f}, {BOARD_Y0:.1f})")
    write_stl(folder / "c3_case_base.stl", build_base())
    write_stl(folder / "c3_case_lid.stl", build_lid())
    write_stl(folder / "c3_case_reset_button.stl", build_plunger())


if __name__ == "__main__":
    main()
