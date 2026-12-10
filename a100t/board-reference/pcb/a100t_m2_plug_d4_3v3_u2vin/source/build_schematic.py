"""Schematic whose pins match the plug-card PCB nets.

KiCad ERC and the schematic-versus-PCB audit read this file. Pin numbers
are the footprint pad numbers. A local label carries the PCB net. Pads
with no net get a no-connect, which is how the open M.2 power fingers
stay open.
"""
import uuid
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "jmr_a100t_m2_plug.kicad_pcb"
SCH = ROOT / "jmr_a100t_m2_plug.kicad_sch"
PROJECT = "jmr_a100t_m2_plug"


def uid():
    return str(uuid.uuid4())


def q(text):
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"') + '"'


def effects(size=1.27):
    return f"(effects (font (size {size} {size})))"


FOOTPRINTS = {
    "C_0603_1608Metric": "Capacitor_SMD:C_0603_1608Metric",
    "C_0402_1005Metric": "Capacitor_SMD:C_0402_1005Metric",
    "R_0402_1005Metric": "Resistor_SMD:R_0402_1005Metric",
    "LED_0603_1608Metric": "LED_SMD:LED_0603_1608Metric",
    "SOT-23-5": "Package_TO_SOT_SMD:SOT-23-5",
    "PinHeader_1x02_P2.54mm_Vertical": "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
    "PinHeader_2x03_P1.27mm_Vertical": "Connector_PinHeader_1.27mm:PinHeader_2x03_P1.27mm_Vertical",
    "L_1008_2520Metric": "Inductor_SMD:L_1008_2520Metric",
    "Xilinx_CSG324": "Package_BGA:Xilinx_CSG324",
    "SOIC-8_3.9x4.9mm_P1.27mm": "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
    "MountingHole_2.2mm_M2": "MountingHole:MountingHole_2.2mm_M2",
    "M2_E_Card": "M2:M2_E_Card",
}


def footprint_id(fp):
    return fp.GetFPIDAsString()


def pin_at(index):
    """Connection point of pin `index` in symbol coordinates, millimetres."""
    col, row = divmod(index, 40)
    return -7.62 - col * 15.24, 2.54 * (19 - row)


def main():
    board = pcbnew.LoadBoard(str(BOARD))
    root = uid()
    libs = []
    symbols = []
    labels = []
    column = 0
    row = 0
    for fp in sorted(board.GetFootprints(), key=lambda item: item.GetReference()):
        ref = fp.GetReference()
        pads = [pad for pad in fp.Pads() if pad.GetNumber()]
        if not pads:
            continue
        # Explicit single-pad no-connect nets make KiCad parity unambiguous.
        for pad in pads:
            if not pad.GetNetname():
                name=f"unconnected-({ref}-Pad{pad.GetNumber()})"
                net=board.FindNet(name)
                if net is None:
                    net=pcbnew.NETINFO_ITEM(board,name);board.Add(net)
                pad.SetNet(net)
        pads.sort(key=lambda pad: (len(pad.GetNumber()), pad.GetNumber()))
        value = fp.GetValue()
        lib_id = f"PLUG:{ref}"
        body = []
        pin_body = []
        for index, pad in enumerate(pads):
            px, py = pin_at(index)
            number = pad.GetNumber()
            pin_body.append(
                f'(pin passive line (at {px} {py} 0) (length 2.54) '
                f'(name {q(number)} {effects(0.8)}) (number {q(number)} {effects(0.8)}))'
            )
        height = 2.54 * min(len(pads), 40) + 5
        body.append(
            f'(rectangle (start -5.08 {height/2:.2f}) (end 5.08 {-height/2:.2f}) '
            f'(stroke (width 0.254) (type default)) (fill (type background)))'
        )
        libs.append(
            f'(symbol {q(lib_id)} (pin_names (offset 0.508)) '
            f'(exclude_from_sim no) (in_bom yes) (on_board yes) '
            f'(property "Reference" {q(ref)} (at 0 {height/2+2:.2f} 0) {effects(1)}) '
            f'(property "Value" {q(value)} (at 0 {height/2+4:.2f} 0) {effects(1)}) '
            f'(symbol {q(ref + "_0_1")} {body[0]}) '
            f'(symbol {q(ref + "_1_1")} {" ".join(pin_body)}))'
        )
        # 2.54 mm grid. Symbol Y grows upward, so a pin's board
        # coordinate is the symbol position minus the pin's local Y.
        sx = 50.8 + column * 177.8
        sy = 50.8 + row * 127.0
        row += 1
        if row == 8:
            row = 0
            column += 1
        sym_uuid = uid()
        props = [
            f'(property "Reference" {q(ref)} (at {sx} {sy - 4} 0) {effects(1.27)})',
            f'(property "Value" {q(value)} (at {sx} {sy - 6} 0) {effects(1.27)})',
            f'(property "Footprint" {q(footprint_id(fp))} '
            f'(at {sx} {sy} 0) {effects(1.27)} (hide yes))',
        ]
        symbols.append(
            f'(symbol (lib_id {q(lib_id)}) (at {sx} {sy} 0) (unit 1) '
            f'(exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) '
            f'(uuid {q(sym_uuid)}) {" ".join(props)} '
            f'(instances (project {q(PROJECT)} (path {q("/" + root)} '
            f'(reference {q(ref)}) (unit 1)))))'
        )
        for index, pad in enumerate(pads):
            px, py = pin_at(index)
            wx, wy = sx + px, sy - py
            net = pad.GetNetname()
            if net and not net.startswith("unconnected-"):
                labels.append(
                    f'(global_label {q(net)} (shape passive) (at {wx} {wy} 0) '
                    f'{effects(1.0)} (uuid {q(uid())}))'
                )
            else:
                labels.append(f'(no_connect (at {wx} {wy}) (uuid {q(uid())}))')

    text = (
        f'(kicad_sch (version 20250114) (generator eeschema) (uuid {q(root)}) '
        f'(paper "A1") (title_block (title "JMR A100T M.2 plug-in") '
        f'(date "2026-10-20") (rev "D4-3V3-U2VIN") (comment 1 "U2 pin 4 is VIN on 3.3V, pin 5 is FB. D3 had those two nets swapped. Pin numbers match the PCB. '
        f'See review reports for verification results.")) '
        f'(lib_symbols {" ".join(libs)}) {" ".join(symbols)} {" ".join(labels)} '
        f'(sheet_instances (path "/" (page "1"))))\n'
    )
    SCH.write_text(text, encoding="utf-8")
    # The sheet embeds the symbols. The library table lets ERC resolve PLUG:.
    sym_names = []
    for block in libs:
        # (symbol "PLUG:C1" ...) -> name C1 inside the library file.
        sym_names.append(block.replace('(symbol "PLUG:', '(symbol "', 1))
    (ROOT / "plug.kicad_sym").write_text(
        "(kicad_symbol_lib (version 20241209) (generator \"plug\")\n"
        + "\n".join(sym_names) + "\n)\n",
        encoding="utf-8",
    )
    (ROOT / "sym-lib-table").write_text(
        '(sym_lib_table\n'
        '  (lib (name "PLUG")(type "KiCad")(uri "${KIPRJMOD}/plug.kicad_sym")'
        '(options "")(descr "Plug-card symbols"))\n)\n',
        encoding="utf-8",
    )
    (ROOT / "fp-lib-table").write_text(
        '(fp_lib_table\n'
        '  (lib (name "M2")(type "KiCad")(uri "${KIPRJMOD}/../Draft Boards/a100t_bram_daughtercard_d1/library/JMR.pretty")'
        '(options "")(descr "M.2 card edge"))\n)\n',
        encoding="utf-8",
    )
    table=ROOT / "fp-lib-table"
    text=table.read_text();text=text.rsplit(")",1)[0]+'  (lib (name "JMR_D2")(type "KiCad")(uri "${KIPRJMOD}/library/JMR_D2.pretty")(options "")(descr "D2 customized testpoints"))\n)\n';table.write_text(text)
    pcbnew.SaveBoard(str(BOARD),board)
    print("wrote", SCH)


if __name__ == "__main__":
    main()
