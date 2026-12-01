"""
DeepCrop sensor node, bench wiring: parametric 3D model (build123d).

The node exactly as it was wired and tested on 2026-12-02 (see esp32/docs/parts/README.md),
laid out on a desk. No plant or pot; just the electronics, every jumper wire and cable.

  ESP32-S3 DevKit clone (N16R8)  pins point down, so the board rests on its jumper housings
  MB102 breadboard               only the front + / - rails are used (power distribution)
  DHT22 module                   + red -> + rail, - black -> - rail, OUT green -> IO4
  LM393 moisture board + fork    VCC grey -> + rail, GND black -> - rail, AO yellow -> IO1
  Crowtail pH board + probe      Crowtail cable to a taped plug; black -> - rail (M-M),
                                 red -> orange -> 5V, yellow -> blue -> IO2 (no divider)
  USB-A to USB-C cable           into the UART port (CH340, COM3)

Outputs (millimetres, Z up, desk surface at z = 0, breadboard centred on the origin):
  out/wiring_bench_assembly.step    coloured assembly for Fusion 360 / FreeCAD / Onshape
  out/wiring/*.stl + parts.json     per-part meshes for the web viewer (wiring_viewer.html)

Run:  python cad/wiring_bench.py   then   python cad/pack_viewer.py --set wiring
Part sizes are nominal; the pin assignments are exact.
"""

import json
from pathlib import Path

from build123d import (
    Align, Box, Circle, Color, Compound, Cylinder, Plane, Pos, Rot, Spline, Text,
    export_step, export_stl, extrude, sweep,
)

OUT = Path(__file__).parent / "out"
MIN = (Align.CENTER, Align.CENTER, Align.MIN)
P = 2.54                      # 0.1" header / breadboard pitch
WIRE_R = 0.8                  # jumper wire radius (drawn slightly thick so it reads on screen)

# ---------------------------------------------------------------- breadboard (MB102)
BB_L, BB_W, BB_H = 165.1, 54.6, 8.5
ROWS = {r: -3.81 - P * i for i, r in enumerate("edcba")} | {r: 3.81 + P * i for i, r in enumerate("fghij")}
RAIL_Y = {"+": -22.86, "-": -20.32, "+b": 22.86, "-b": 20.32}    # front pair is the one used
RAIL_COLS = [2 + g * 6 + j for g in range(10) for j in range(5)]    # groups of 5, gap between groups


def col_x(c):
    return (c - 31) * P


def rail(r, c):
    assert c in RAIL_COLS, f"column {c} has no rail hole"
    return (col_x(c), RAIL_Y[r])


# ---------------------------------------------------------------- ESP32-S3 DevKit clone
ESP_CX, ESP_CY = -35.0, -62.0
ESP_L, ESP_W, PCB_T = 70.0, 28.0, 1.6
ESP_TOP_X = ESP_CX + ESP_L / 2          # antenna end (+X); USB end is -X
HOUSING_BOTTOM = 6.0                   # female housings on the pins hold the board up
HOUSING_L = 14.0
SPACER_Z0 = HOUSING_BOTTOM + HOUSING_L  # bottom of the header's plastic spacer
PCB_Z0 = SPACER_Z0 + 2.5
PCB_Z1 = PCB_Z0 + PCB_T

# Labels as printed on the board, antenna end first (board photographed 2026-12-02)
LEFT = ["3V3", "3V3", "RST", "4", "5", "6", "7", "15", "16", "17", "18", "8", "3", "46", "9", "10",
        "11", "12", "13", "14", "5V", "G"]                      # +Y side, nearest the breadboard
RIGHT = ["G", "TX", "RX", "1", "2", "42", "41", "40", "39", "38", "37", "36", "35", "0", "45", "48",
         "47", "21", "20", "19", "G", "G"]                       # -Y side


def esp_pin(side, k):
    y = ESP_CY + (12.7 if side == "L" else -12.7)
    return (ESP_TOP_X - 5.0 - k * P, y)


PIN = {"3V3": esp_pin("L", 0), "IO4": esp_pin("L", 3), "5V": esp_pin("L", 20),
       "G": esp_pin("R", 0), "IO1": esp_pin("R", 3), "IO2": esp_pin("R", 4)}
UART_Y, PROG_Y = ESP_CY - 6.5, ESP_CY + 6.5

# ---------------------------------------------------------------- sensor modules (lying flat on the desk)
DHT_CX, DHT_CY, DHT_L, DHT_W = 62.0, -62.0, 39.0, 23.0          # 3 pins on its -X edge
LM_CX, LM_CY, LM_L, LM_W = 110.0, -35.0, 32.0, 15.0             # 4 pins on -X, 2 pins on +X
FORK_X0, FORK_Y = 175.0, -35.0                                   # fork head's pin edge
PH_CX, PH_CY, PH_L, PH_W = 40.0, 62.0, 58.8, 20.0                # Crowtail socket -X, BNC +X
PLUG_X0, PLUG_Y = -60.0, -36.0                                   # taped free Crowtail plug
CT = 2.0                                                         # Crowtail pitch
PROBE_Y, PROBE_X0, PROBE_X1 = 100.0, 150.0, 262.0

MOD_Z = 1.6                     # module PCB thickness; pins sit at mid-height of the header
PIN_Z = MOD_Z + 1.25


# ================================================================ helpers
def wire(points, t0=None, t1=None, r=WIRE_R, lead=3.0):
    """Swept jumper wire. t0 / t1 are the directions the wire leaves its two connectors.

    Instead of spline end tangents (whose magnitude makes the curve overshoot by tens of mm),
    a short straight lead point is added just outside each connector."""
    pts = [tuple(p) for p in points]
    if t0:
        pts.insert(1, tuple(a + lead * d for a, d in zip(pts[0], t0)))
    if t1:
        # t1 is the direction the wire travels as it enters the last connector
        pts.insert(-1, tuple(a - lead * d for a, d in zip(pts[-1], t1)))
    path = Spline(*pts)
    profile = Plane(origin=path @ 0, z_dir=path % 0) * Circle(r)
    return sweep(profile, path=path)


def label(txt, x, y, z, size=1.6, rot=0.0):
    return Pos(x, y, z) * extrude(Text(txt, font_size=size, rotation=rot), amount=0.08)


def h_header(x_edge, ys, direction, z=PIN_Z):
    """Right-angle style module header: plastic spacer + male pins pointing along +/-X."""
    sp, pins = [], []
    for y in ys:
        sp.append(Pos(x_edge + direction * 1.25, y, z) * Box(2.5, 2.5, 2.5))
        pins.append(Pos(x_edge + direction * (2.5 + 3.0), y, z) * Box(6.0, 0.64, 0.64))
    return sp, pins


def h_female(x_edge, y, direction, z=PIN_Z, w=2.5):
    """Female jumper housing pushed onto a horizontal module pin; returns (housing, wire start)."""
    x0 = x_edge + direction * 2.5
    hx = x0 + direction * HOUSING_L / 2
    return Pos(hx, y, z) * Box(HOUSING_L, w, w), (x0 + direction * HOUSING_L, y, z)


def v_male_in_rail(x, y):
    """Male jumper end pushed into a breadboard hole; returns (housing, pin, wire start)."""
    housing = Pos(x, y, BB_H) * Box(2.5, 2.5, 12.0, align=MIN)
    pin = Pos(x, y, BB_H - 5.5) * Box(0.64, 0.64, 5.5, align=MIN)
    return housing, pin, (x, y, BB_H + 12.0)


def esp_female(name):
    """Female jumper housing on an ESP32 header pin (pins point down); returns (housing, wire start)."""
    x, y = PIN[name]
    return Pos(x, y, HOUSING_BOTTOM) * Box(2.5, 2.5, HOUSING_L, align=MIN), (x, y, HOUSING_BOTTOM)


UP, DOWN, PX, NX = (0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0)


# ================================================================ parts
def build_breadboard():
    body = Pos(0, 0, 0) * Box(BB_L, BB_W, BB_H, align=MIN)
    holes = []
    for r, y in ROWS.items():
        for c in range(1, 64):
            holes.append(Pos(col_x(c), y, BB_H) * Box(1.0, 1.0, 0.12, align=MIN))
    for ry in RAIL_Y.values():
        for c in RAIL_COLS:
            holes.append(Pos(col_x(c), ry, BB_H) * Box(1.0, 1.0, 0.12, align=MIN))
    gap = Pos(0, 0, BB_H) * Box(BB_L - 6, 2.6, 0.12, align=MIN)          # centre channel
    red = [Pos(0, s * 25.0, BB_H) * Box(BB_L - 10, 0.5, 0.13, align=MIN) for s in (-1, 1)]
    blue = [Pos(0, s * 18.2, BB_H) * Box(BB_L - 10, 0.5, 0.13, align=MIN) for s in (-1, 1)]
    marks = [label("+", -BB_L / 2 + 3, -22.86, BB_H, 2.2), label("-", -BB_L / 2 + 3, -20.32, BB_H, 2.2)]
    return body, Compound(children=holes + [gap]), Compound(children=red), Compound(children=blue), Compound(children=marks)


def build_esp32():
    pcb = Pos(ESP_CX, ESP_CY, PCB_Z0) * Box(ESP_L, ESP_W, PCB_T, align=MIN)
    # WROOM-1 module: metal can + antenna tail overhanging the antenna end
    can = Pos(ESP_TOP_X - 16.5, ESP_CY, PCB_Z1) * Box(17.6, 18.0, 3.1, align=MIN)
    module_pcb = Pos(ESP_TOP_X - 12.75, ESP_CY, PCB_Z1) * Box(25.5, 18.0, 0.8, align=MIN)
    antenna = Pos(ESP_TOP_X - 2.6, ESP_CY, PCB_Z1 + 0.8) * Box(5.0, 16.0, 0.05, align=MIN)
    usb = [Pos(ESP_CX - ESP_L / 2 + 3.6, y, PCB_Z1) * Box(7.3, 9.0, 3.2, align=MIN) for y in (UART_Y, PROG_Y)]
    ch340 = Pos(ESP_CX - 20, ESP_CY - 6.0, PCB_Z1) * Box(10.0, 4.0, 1.6, align=MIN)
    ldo = Pos(ESP_CX + 2, ESP_CY + 4.0, PCB_Z1) * Box(6.5, 3.5, 1.6, align=MIN)
    buttons = [Pos(ESP_CX - 10, y, PCB_Z1) * Box(4.5, 4.5, 1.8, align=MIN) for y in (ESP_CY + 6, ESP_CY - 0.5)]
    caps = [Pos(ESP_CX - 10 + i * 2.2, ESP_CY - 9.5, PCB_Z1) * Box(1.0, 0.5, 0.5, align=MIN) for i in range(6)]
    leds = [Pos(ESP_CX + 6, ESP_CY - 3 + i * 2.2, PCB_Z1) * Box(1.6, 0.8, 0.5, align=MIN) for i in range(4)]
    rgb = Pos(ESP_CX + 6, ESP_CY + 7.5, PCB_Z1) * Box(5.0, 5.0, 1.5, align=MIN)

    spacers, pins, labels = [], [], []
    for side, names in (("L", LEFT), ("R", RIGHT)):
        for k, name in enumerate(names):
            x, y = esp_pin(side, k)
            spacers.append(Pos(x, y, SPACER_Z0) * Box(2.5, 2.5, 2.5, align=MIN))
            pins.append(Pos(x, y, SPACER_Z0 - 8.5) * Box(0.64, 0.64, 8.5 + 2.5 + PCB_T + 1.0, align=MIN))
            ly = y - 3.0 if side == "L" else y + 3.0
            labels.append(label(name, x, ly, PCB_Z1, 1.15, rot=90))
    labels += [label("UART", ESP_CX - ESP_L / 2 + 10.5, UART_Y, PCB_Z1, 1.4, rot=90),
               label("PROG", ESP_CX - ESP_L / 2 + 10.5, PROG_Y, PCB_Z1, 1.4, rot=90),
               label("ESP32-S3 N16R8", ESP_CX + 9, ESP_CY, PCB_Z1 + 3.1, 1.8)]
    silver = Compound(children=[can] + usb)
    chips = Compound(children=[module_pcb, ch340, ldo, rgb] + buttons + caps)
    return pcb, silver, chips, antenna, Compound(children=leds), Compound(children=spacers), Compound(children=pins), Compound(children=labels)


def build_dht22():
    x0 = DHT_CX - DHT_L / 2
    pcb = Pos(DHT_CX, DHT_CY, 0) * Box(DHT_L, DHT_W, MOD_Z, align=MIN)
    body = Pos(DHT_CX + 4, DHT_CY, MOD_Z) * Box(25.0, 15.1, 7.7, align=MIN)
    slots = [Pos(DHT_CX + 4 - 9 + i * 3.0, DHT_CY, MOD_Z + 7.7) * Box(1.2, 11, 0.4, align=MIN) for i in range(7)]
    ys = [DHT_CY + P, DHT_CY, DHT_CY - P]                         # +, OUT, -
    sp, pins = h_header(x0, ys, -1)
    labels = [label(t, x0 + 3.2, y, MOD_Z, 1.3) for t, y in zip(["+", "OUT", "-"], ys)]
    return pcb, Compound(children=[body]), Compound(children=slots), sp, pins, labels, dict(zip(["+", "OUT", "-"], ys))


def build_lm393():
    x0, x1 = LM_CX - LM_L / 2, LM_CX + LM_L / 2
    pcb = Pos(LM_CX, LM_CY, 0) * Box(LM_L, LM_W, MOD_Z, align=MIN)
    pot = Pos(LM_CX + 4, LM_CY + 2.5, MOD_Z) * Box(6.5, 6.5, 4.5, align=MIN)
    knob = Pos(LM_CX + 4, LM_CY + 2.5, MOD_Z + 4.5) * Cylinder(1.6, 1.0, align=MIN)
    chip = Pos(LM_CX - 4, LM_CY - 2.5, MOD_Z) * Box(5.0, 4.0, 1.6, align=MIN)
    leds = [Pos(LM_CX + 11, LM_CY + s * 4.5, MOD_Z) * Box(1.6, 0.8, 0.6, align=MIN) for s in (-1, 1)]
    ys4 = [LM_CY + 1.5 * P, LM_CY + 0.5 * P, LM_CY - 0.5 * P, LM_CY - 1.5 * P]   # VCC GND DO AO
    ys2 = [LM_CY + 0.5 * P, LM_CY - 0.5 * P]
    sp4, pins4 = h_header(x0, ys4, -1)
    sp2, pins2 = h_header(x1, ys2, +1)
    labels = [label(t, x0 + 3.4, y, MOD_Z, 1.1) for t, y in zip(["VCC", "GND", "DO", "AO"], ys4)]
    return (pcb, Compound(children=[pot, chip]), knob, Compound(children=leds), sp4 + sp2, pins4 + pins2, labels,
            dict(zip(["VCC", "GND", "DO", "AO"], ys4)), ys2)


def build_fork():
    head = Pos(FORK_X0 + 9, FORK_Y, 0) * Box(18.0, 20.0, MOD_Z, align=MIN)
    prongs = [Pos(FORK_X0 + 18 + 22.5, FORK_Y + s * 6.0, 0) * Box(45.0, 4.0, MOD_Z, align=MIN) for s in (-1, 1)]
    traces = [Pos(FORK_X0 + 18 + 22.5, FORK_Y + s * 6.0, MOD_Z) * Box(43.0, 2.6, 0.06, align=MIN) for s in (-1, 1)]
    ys = [FORK_Y + 0.5 * P, FORK_Y - 0.5 * P]
    sp, pins = h_header(FORK_X0, ys, -1)
    return Compound(children=[head] + prongs), Compound(children=traces), sp, pins, ys


def build_ph_board():
    x0, x1 = PH_CX - PH_L / 2, PH_CX + PH_L / 2
    pcb = Pos(PH_CX, PH_CY, 0) * Box(PH_L, PH_W, MOD_Z, align=MIN)
    socket = Pos(x0 + 4.5, PH_CY, MOD_Z) * Box(6.0, 10.0, 6.0, align=MIN)          # white Crowtail socket
    bnc_base = Pos(x1 - 6, PH_CY, MOD_Z) * Box(12.0, 11.0, 11.0, align=MIN)
    bnc_barrel = Pos(x1, PH_CY, MOD_Z + 5.5) * Rot(0, 90, 0) * Cylinder(4.8, 12.0, align=MIN)
    bnc_nut = Pos(x1 + 1, PH_CY, MOD_Z + 5.5) * Rot(0, 90, 0) * Cylinder(6.5, 2.0, align=MIN)
    chips = [Pos(PH_CX - 8 + i * 6.5, PH_CY + (2 if i % 2 else -2), MOD_Z) * Box(3.0, 1.8, 1.1, align=MIN) for i in range(3)]
    caps = [Pos(PH_CX - 10 + i * 4, PH_CY - 6.5, MOD_Z) * Box(2.0, 1.2, 1.2, align=MIN) for i in range(4)]
    labels = [label(t, x0 + 9.5, PH_CY + 3 - i * CT, MOD_Z, 1.0) for i, t in enumerate(["GND", "VCC", "NC", "SIG"])]
    return (pcb, socket, Compound(children=[bnc_base, bnc_barrel, bnc_nut]),
            Compound(children=chips + caps), labels, (x0 + 4.5 - 3.0, PH_CY), (x1 + 12.0, PH_CY, MOD_Z + 5.5))


def build_ph_probe(bnc_tip):
    bx, by, bz = bnc_tip
    plug = Pos(bx, by, bz) * Rot(0, 90, 0) * Cylinder(5.5, 18.0, align=MIN)
    boot = Pos(bx + 18, by, bz) * Rot(0, 90, 0) * Cylinder(3.5, 10.0, align=MIN)
    cable_ = wire([(bx + 28, by, bz), (bx + 44, by + 6, 5), (PROBE_X0 - 18, PROBE_Y - 10, 6), (PROBE_X0 - 6, PROBE_Y, 6)],
                  t0=PX, t1=PX, r=2.0)
    body = Pos(PROBE_X0, PROBE_Y, 6) * Rot(0, 90, 0) * Cylinder(6.0, PROBE_X1 - PROBE_X0 - 30, align=MIN)
    top = Pos(PROBE_X0 - 6, PROBE_Y, 6) * Rot(0, 90, 0) * Cylinder(7.0, 8.0, align=MIN)
    cap = Pos(PROBE_X1 - 34, PROBE_Y, 6) * Rot(0, 90, 0) * Cylinder(8.0, 34.0, align=MIN)   # storage cap, KCl
    bulb = Pos(PROBE_X1 - 22, PROBE_Y, 6) * Rot(0, 90, 0) * Cylinder(4.2, 12.0, align=MIN)
    return Compound(children=[plug, boot]), cable_, Compound(children=[body, top]), cap, bulb


# ================================================================ wiring
def build_wiring(dht_y, lm_y, lm2_y, fork_y, ph_socket):
    # Connector housings and pins are kept per wire, so hovering a plug can highlight its wire
    ends, end_pins, wires, tape, cur = {}, {}, {}, [], [None]

    def rail_end(r, c):
        x, y = rail(r, c)
        h, p, start = v_male_in_rail(x, y)
        ends.setdefault(cur[0], []).append(h)
        end_pins.setdefault(cur[0], []).append(p)
        return start

    def esp_end(name):
        h, start = esp_female(name)
        ends.setdefault(cur[0], []).append(h)
        return start

    def mod_end(x_edge, y, direction, w=2.5):
        h, start = h_female(x_edge, y, direction, w=w)
        ends.setdefault(cur[0], []).append(h)
        return start

    # ESP32 power into the front rails
    cur[0] = "wire_esp_3v3"
    a, b = esp_end("3V3"), rail_end("+", 29)
    wires["wire_esp_3v3"] = wire([a, (a[0], a[1] + 1.5, 2.5), (a[0], -42, 3), (-5, -30, 13), b], t0=DOWN, t1=DOWN)
    cur[0] = "wire_esp_gnd"
    a, b = esp_end("G"), rail_end("-", 30)
    wires["wire_esp_gnd"] = wire([a, (a[0], a[1] - 2, 2.5), (4, -84, 4), (9, -62, 7), (6, -40, 18), b], t0=DOWN, t1=DOWN)

    # DHT22: pins on its -X edge
    x0 = DHT_CX - DHT_L / 2
    cur[0] = "wire_dht_vcc"
    a, b = mod_end(x0, dht_y["+"], -1), rail_end("+", 38)
    wires["wire_dht_vcc"] = wire([a, (a[0] - 6, a[1] + 4, 4), (20, -38, 14), b], t0=NX, t1=DOWN)
    cur[0] = "wire_dht_gnd"
    a, b = mod_end(x0, dht_y["-"], -1), rail_end("-", 39)
    wires["wire_dht_gnd"] = wire([a, (a[0] - 4, a[1] + 1, 3), (25, -40, 16), b], t0=NX, t1=DOWN)
    cur[0] = "wire_dht_out"
    a, b = mod_end(x0, dht_y["OUT"], -1), esp_end("IO4")
    wires["wire_dht_out"] = wire([a, (14, -52, 3), (0, -44.5, 2.5), (b[0] + 2, -45, 2.5), (b[0], b[1] + 1.5, 2.5), b],
                                 t0=NX, t1=UP)

    # LM393 moisture board: 4 pins on its -X edge
    x0 = LM_CX - LM_L / 2
    cur[0] = "wire_moist_vcc"
    a, b = mod_end(x0, lm_y["VCC"], -1), rail_end("+", 56)
    wires["wire_moist_vcc"] = wire([a, (a[0] - 5, a[1], 5), (66, -28, 16), b], t0=NX, t1=DOWN)
    cur[0] = "wire_moist_gnd"
    a, b = mod_end(x0, lm_y["GND"], -1), rail_end("-", 57)
    wires["wire_moist_gnd"] = wire([a, (a[0] - 4, a[1] + 2, 6), (68, -26, 18), b], t0=NX, t1=DOWN)
    cur[0] = "wire_moist_ao"
    a, b = mod_end(x0, lm_y["AO"], -1), esp_end("IO1")
    wires["wire_moist_ao"] = wire([a, (a[0] - 4, -44, 3), (88, -78, 3), (40, -92, 3), (-6, -90, 3),
                                   (b[0], b[1] - 3, 2.5), b], t0=NX, t1=UP)

    # Fork <-> LM393 2-wire lead
    x1 = LM_CX + LM_L / 2
    for i, (ly, fy) in enumerate(zip(lm2_y, fork_y)):
        cur[0] = f"lead_fork_{i}"
        a, b = mod_end(x1, ly, +1), mod_end(FORK_X0, fy, -1)
        wires[f"lead_fork_{i}"] = wire([a, ((a[0] + b[0]) / 2, (ly + fy) / 2, PIN_Z + 3), b],
                                       t0=PX, t1=PX, r=0.7)

    # Crowtail cable: pH board socket -> free plug (taped), 4 conductors
    sx, sy = ph_socket
    plug_x1 = PLUG_X0 + 10.0
    order = ["GND", "VCC", "NC", "SIG"]                                     # socket order on the board
    ct_y = {n: PLUG_Y - 3.0 + i * CT for i, n in enumerate(order)}
    plugs = [Pos(sx - 5, sy, MOD_Z) * Box(10.0, 9.0, 5.0, align=MIN),
             Pos(PLUG_X0 + 5.0, PLUG_Y, 0) * Box(10.0, 9.0, 5.0, align=MIN)]
    for i, n in enumerate(order):
        y_s = sy + 3.0 - i * CT
        wires[f"crowtail_{n.lower()}"] = wire(
            [(sx - 10, y_s, MOD_Z + 2.5), (sx - 40, y_s - 8, 2.5), (-94 + i * CT, 30, 2.5), (-96 + i * CT, -20, 2.5),
             (PLUG_X0 - 14, ct_y[n], 2.5), (PLUG_X0, ct_y[n], 2.5)], t0=NX, t1=PX, r=0.55)
    tape.append(Pos(PLUG_X0 + 9.0, PLUG_Y, -0.2) * Box(16.0, 11.0, 6.4, align=MIN))

    # Jumpers pushed into the free plug's mating face (+X): male end in the plug, housing outside
    def plug_end(n):
        y = ct_y[n]
        ends.setdefault(cur[0], []).append(Pos(plug_x1 + 6.0, y, 2.5) * Box(12.0, 1.9, 1.9))
        end_pins.setdefault(cur[0], []).append(Pos(plug_x1 - 2.5, y, 2.5) * Box(5.0, 0.64, 0.64))
        return (plug_x1 + 12.0, y, 2.5)

    cur[0] = "wire_ph_gnd"
    a, b = plug_end("GND"), rail_end("-", 8)
    wires["wire_ph_gnd"] = wire([a, (a[0] + 6, a[1] + 2, 4), (-56, -27, 14), b], t0=PX, t1=DOWN)
    cur[0] = "wire_ph_vcc"
    a, b = plug_end("VCC"), esp_end("5V")
    wires["wire_ph_vcc"] = wire([a, (a[0] + 5, a[1] - 2, 3), (-50, -45, 2.5), (b[0], b[1] + 2, 2.5), b], t0=PX, t1=UP)
    cur[0] = "wire_ph_sig"
    a, b = plug_end("SIG"), esp_end("IO2")
    wires["wire_ph_sig"] = wire([a, (a[0] + 6, a[1] + 1, 8), (-22, -42, 34), (-17, -62, 40), (-15, -84, 18),
                                 (b[0], b[1] - 3, 2.5), b], t0=PX, t1=UP)
    return ends, end_pins, wires, Compound(children=plugs), tape


def build_usb():
    x_port = ESP_CX - ESP_L / 2
    z = PCB_Z1 + 1.6
    shell = Pos(x_port - 1.0, UART_Y, z) * Box(7.0, 8.3, 2.6)
    mold = Pos(x_port - 4.5 - 9.0, UART_Y, z) * Box(18.0, 11.0, 6.0)
    cable_ = wire([(x_port - 22.5, UART_Y, z), (x_port - 40, UART_Y - 4, z - 6), (x_port - 70, UART_Y - 14, 2.5),
                   (x_port - 110, UART_Y - 30, 2.5), (x_port - 128, UART_Y - 32, 4.0)], t0=NX, t1=NX, r=2.0)
    a_mold = Pos(x_port - 128 - 13, UART_Y - 32, 4.0) * Box(26.0, 16.0, 8.0)
    a_shell = Pos(x_port - 128 - 26 - 6, UART_Y - 32, 4.0) * Box(12.0, 12.0, 4.5)
    return shell, Compound(children=[mold, a_mold]), cable_, a_shell


# name, shape, colour, group, description
def build_parts():
    bb, bb_holes, bb_red, bb_blue, bb_marks = build_breadboard()
    pcb, silver, chips, antenna, leds, spacers, hpins, silk = build_esp32()
    dht_pcb, dht_body, dht_slots, dht_sp, dht_pins, dht_labels, dht_y = build_dht22()
    lm_pcb, lm_parts, lm_knob, lm_leds, lm_sp, lm_pins, lm_labels, lm_y, lm2_y = build_lm393()
    fork, fork_traces, fork_sp, fork_pins, fork_y = build_fork()
    ph_pcb, ph_socket, ph_bnc, ph_chips, ph_labels, ph_socket_xy, bnc_tip = build_ph_board()
    probe_plug, probe_cable, probe_body, probe_cap, probe_bulb = build_ph_probe(bnc_tip)
    ends, end_pins, wires, ct_plugs, tape = build_wiring(dht_y, lm_y, lm2_y, fork_y, ph_socket_xy)
    usb_shell, usb_molds, usb_cable, usb_a = build_usb()


    parts = [
        ("breadboard", bb, "#F3F1EA", "Breadboard", "MB102 830-point breadboard, 165 x 55 mm. Only the front + / - rails are used, as a 3.3 V and GND strip."),
        ("breadboard_holes", bb_holes, "#5B5F5A", "Breadboard", "Contact holes on a 2.54 mm grid: 63 x 10 terminal holes and 4 rails of 50"),
        ("rail_plus_stripe", bb_red, "#D23B3B", "Breadboard", "Red stripe: + rail (3.3 V from the ESP32's 3V3 pin)"),
        ("rail_minus_stripe", bb_blue, "#2F6FD0", "Breadboard", "Blue stripe: - rail (GND from the ESP32's G pin)"),
        ("rail_marks", bb_marks, "#1B1B1B", "Breadboard", "Rail polarity marks"),

        ("esp32_pcb", pcb, "#1E1E1E", "ESP32-S3", "ESP32-S3 DevKit clone (WROOM-1 N16R8), ~70 x 28 mm. Pins point down, so the board rests on its jumper housings."),
        ("esp32_metal", silver, "#C3C7CC", "ESP32-S3", "WROOM-1 module shield and the two USB-C sockets (UART = CH340 serial, PROG = native USB)"),
        ("esp32_parts", chips, "#2A2A2A", "ESP32-S3", "Module PCB, CH340 USB-serial chip, 3.3 V regulator, BOOT / RESET buttons, RGB LED"),
        ("esp32_antenna", antenna, "#C9A227", "ESP32-S3", "PCB antenna trace"),
        ("esp32_leds", leds, "#E8E8E8", "ESP32-S3", "Power and TX/RX LEDs"),
        ("esp32_silkscreen", silk, "#F5F5F5", "ESP32-S3", "Pin labels as printed on the board: 3V3, 3V3, RST, 4 ... 5V, G (left); G, TX, RX, 1, 2 ... G (right)"),
        ("header_spacers", spacers, "#141414", "ESP32-S3", "2 x 22 pin header spacers"),
        ("header_pins", hpins, "#D4AF37", "ESP32-S3", "Header pins (gold), 2.54 mm pitch"),

        ("dht22_pcb", dht_pcb, "#B3261E", "DHT22", "DHT22 module board with on-board pull-up. Pins: + / OUT / -"),
        ("dht22_sensor", dht_body, "#FAFAF7", "DHT22", "DHT22 / AM2302 temperature and humidity sensor"),
        ("dht22_grille", dht_slots, "#9A9A95", "DHT22", "Sensor grille"),

        ("lm393_pcb", lm_pcb, "#1E4E9C", "Soil moisture", "LM393 moisture board. Pins: VCC / GND / DO / AO (DO unused)"),
        ("lm393_parts", lm_parts, "#2F63B8", "Soil moisture", "Threshold trimmer and LM393 comparator"),
        ("lm393_knob", lm_knob, "#F0E6C8", "Soil moisture", "Trimmer screw (sets DO only; AO is what the firmware reads)"),
        ("lm393_leds", lm_leds, "#E05050", "Soil moisture", "Power and DO LEDs"),
        ("moisture_fork", fork, "#2E7D4F", "Soil moisture", "Resistive fork probe. Only the fork goes in soil or water."),
        ("moisture_fork_traces", fork_traces, "#C9B27A", "Soil moisture", "Exposed probe traces"),

        ("dht22_header", Compound(children=dht_sp), "#141414", "DHT22", "DHT22 header spacer"),
        ("dht22_pins", Compound(children=dht_pins), "#D4AF37", "DHT22", "DHT22 pins: + / OUT / -"),
        ("dht22_labels", Compound(children=dht_labels), "#F5F5F5", "DHT22", "DHT22 pin labels"),
        ("lm393_header", Compound(children=lm_sp), "#141414", "Soil moisture", "Moisture board header spacers"),
        ("lm393_pins", Compound(children=lm_pins), "#D4AF37", "Soil moisture", "Moisture board pins"),
        ("lm393_labels", Compound(children=lm_labels), "#F5F5F5", "Soil moisture", "Moisture board pin labels"),
        ("fork_header", Compound(children=fork_sp), "#141414", "Soil moisture", "Fork header spacer"),
        ("fork_pins", Compound(children=fork_pins), "#D4AF37", "Soil moisture", "Fork pins"),
        ("ph_labels", Compound(children=ph_labels), "#F5F5F5", "pH", "pH board socket labels: GND / VCC / NC / SIG"),

        ("ph_pcb", ph_pcb, "#D93A2B", "pH", "ELECROW Crowtail pH board (5 V). On-board 3.3 V LDO and OPA333 keep SIG under 3.3 V, so no divider is used."),
        ("ph_socket", ph_socket, "#F2F0E6", "pH", "Crowtail socket. Pins: GND / VCC / NC / SIG"),
        ("ph_bnc", ph_bnc, "#B8BCC2", "pH", "BNC socket for the probe"),
        ("ph_components", ph_chips, "#2A2A2A", "pH", "XC6206 3.3 V and 1.8 V regulators, OPA333 op-amp"),
        ("ph_probe_plug", probe_plug, "#A9ADB3", "pH", "BNC plug, twisted to lock"),
        ("ph_probe_cable", probe_cable, "#1C1C1C", "pH", "Probe coax cable"),
        ("ph_probe_body", probe_body, "#2B2B2B", "pH", "Combination pH electrode (glass + Ag/AgCl reference)"),
        ("ph_probe_cap", probe_cap, "#BFE3F2", "pH", "Storage cap with KCl solution. Keep it on between measurements."),
        ("ph_probe_bulb", probe_bulb, "#E6F4FA", "pH", "Glass bulb (fragile)"),
        ("crowtail_plugs", ct_plugs, "#F2F0E6", "pH", "Crowtail cable plugs. The free one has jumpers pushed into it."),
        ("plug_tape", tape[0], "#C8A86B", "pH", "Tape holding the three jumpers in the free Crowtail plug"),


        ("usb_c_plug", usb_shell, "#C3C7CC", "Power", "USB-C plug in the UART port"),
        ("usb_overmolds", usb_molds, "#202020", "Power", "USB-A to USB-C cable ends. Needs A-to-C: this board gets no power from C-to-C."),
        ("usb_cable", usb_cable, "#262626", "Power", "USB cable to the PC (power + serial, COM3)"),
        ("usb_a_plug", usb_a, "#C3C7CC", "Power", "USB-A plug, to the PC"),
    ]

    wire_info = {
        "wire_esp_3v3": ("#D32F2F", "Red M-F: ESP32 3V3 -> + rail"),
        "wire_esp_gnd": ("#151515", "Black M-F: ESP32 G (right header, top) -> - rail"),
        "wire_dht_vcc": ("#D32F2F", "Red M-F: DHT22 + -> + rail"),
        "wire_dht_gnd": ("#151515", "Black M-F: DHT22 - -> - rail"),
        "wire_dht_out": ("#2E9E4F", "Green F-F: DHT22 OUT -> ESP32 IO4"),
        "wire_moist_vcc": ("#9E9E9E", "Grey M-F: moisture VCC -> + rail (red would not grip that pin)"),
        "wire_moist_gnd": ("#151515", "Black M-F: moisture GND -> - rail"),
        "wire_moist_ao": ("#F2C318", "Yellow F-F: moisture AO -> ESP32 IO1"),
        "lead_fork_0": ("#C62828", "Fork lead, conductor 1 (either way round)"),
        "lead_fork_1": ("#3A3A3A", "Fork lead, conductor 2"),
        "crowtail_gnd": ("#151515", "Crowtail cable, black = GND"),
        "crowtail_vcc": ("#D32F2F", "Crowtail cable, red = VCC (5 V here)"),
        "crowtail_nc": ("#F5F5F5", "Crowtail cable, white = NC (not connected at the plug)"),
        "crowtail_sig": ("#F2C318", "Crowtail cable, yellow = SIG"),
        "wire_ph_gnd": ("#151515", "Black M-M: Crowtail GND -> - rail"),
        "wire_ph_vcc": ("#F57C00", "Orange M-F: Crowtail VCC -> ESP32 5V (the only 5 V wire)"),
        "wire_ph_sig": ("#1E63D6", "Blue M-F: Crowtail SIG -> ESP32 IO2, direct, no divider"),
    }
    for name, shape in wires.items():
        color, desc = wire_info[name]
        group = "pH" if name.startswith("crowtail") else ("Soil moisture" if name.startswith("lead") else "Wires")
        parts.append((name, shape, color, group, desc))
        if name in ends:
            parts.append((f"ends_{name}", Compound(children=ends[name]), "#111111", group, f"Connectors of: {desc}"))
        if name in end_pins:
            parts.append((f"endpins_{name}", Compound(children=end_pins[name]), "#D4AF37", group, f"Male pins of: {desc}"))
    return parts


# ================================================================ hover info (dashboard Hardware tab)
# kind: "3v3" | "5v" | "gnd" | "signal" | "none". Wires also carry from / to.
ITEMS = {
    "esp32": dict(title="ESP32-S3", info="The brain of the node. It reads all three sensors, joins Wi-Fi and sends a reading to the backend every 5 seconds. Every wire ends here or on the breadboard rails it powers.", kind="none"),
    "breadboard": dict(title="Breadboard (MB102)", info="Used only as a power strip. The front + rail carries 3.3 V and the − rail is ground, so each sensor plugs its power wires in here.", kind="none"),
    "rail_plus": dict(title="+ rail (3.3 V)", info="Fed by the ESP32's 3V3 pin. The DHT22 and the moisture board take their power from this strip.", kind="3v3"),
    "rail_minus": dict(title="− rail (ground)", info="Fed by the ESP32's G pin. Every sensor's ground wire ends on this strip.", kind="gnd"),
    "dht22": dict(title="DHT22", info="Measures air temperature and humidity, and sends them as a digital signal to IO4.", kind="none", live="air"),
    "moisture_board": dict(title="Soil moisture board (LM393)", info="Turns the fork's resistance into a voltage, high when dry and low when wet, on its AO pin to IO1. The blue knob only sets the unused DO output.", kind="none", live="moisture"),
    "moisture_fork": dict(title="Soil moisture probe", info="The fork that goes into the soil. Wet soil conducts better, which lowers the board's output voltage.", kind="none", live="moisture"),
    "fork_lead": dict(title="Probe lead", info="Two wires between the fork and the moisture board. Either way round works.", kind="none"),
    "ph_board": dict(title="pH sensor board (Crowtail)", info="Amplifies the probe's tiny voltage into a signal the ESP32 reads on IO2. It runs on 5 V, but its own 3.3 V regulator keeps the signal safe, so no resistors are needed.", kind="none", live="ph"),
    "ph_probe": dict(title="pH probe", info="Glass electrode whose voltage changes with acidity (about 59 mV per pH unit). It's uncalibrated, so readings are relative. Keep the storage cap on between uses.", kind="none", live="ph"),
    "crowtail_plug": dict(title="Crowtail plug (taped)", info="Far end of the pH board's cable. Three jumpers are pushed into it and taped so they can't slip out; the white NC hole is empty.", kind="none"),
    "usb": dict(title="USB-A to USB-C cable", info="Powers the board and carries serial data to the PC (COM3) through the UART port. It must be A-to-C: this board gets no power from a C-to-C cable.", kind="5v"),
    "wire_esp_3v3": dict(title="Red wire · 3.3 V", info="Gives the breadboard's + rail its power.", frm="ESP32 3V3", to="+ rail", kind="3v3"),
    "wire_esp_gnd": dict(title="Black wire · ground", info="Connects the breadboard's − rail to the ESP32's ground.", frm="ESP32 G", to="− rail", kind="gnd"),
    "wire_dht_vcc": dict(title="Red wire · 3.3 V", info="Powers the DHT22.", frm="+ rail", to="DHT22 +", kind="3v3"),
    "wire_dht_gnd": dict(title="Black wire · ground", info="DHT22 ground.", frm="DHT22 −", to="− rail", kind="gnd"),
    "wire_dht_out": dict(title="Green wire · DHT22 data", info="Digital temperature and humidity readings.", frm="DHT22 OUT", to="ESP32 IO4", kind="signal", live="air"),
    "wire_moist_vcc": dict(title="Grey wire · 3.3 V", info="Powers the moisture board. Grey instead of red because the red jumper wouldn't grip this pin.", frm="+ rail", to="Moisture VCC", kind="3v3"),
    "wire_moist_gnd": dict(title="Black wire · ground", info="Moisture board ground.", frm="Moisture GND", to="− rail", kind="gnd"),
    "wire_moist_ao": dict(title="Yellow wire · moisture signal", info="Analog voltage: about 3.15 V dry down to 1.7 V in water.", frm="Moisture AO", to="ESP32 IO1 (ADC)", kind="signal", live="moisture"),
    "wire_ph_gnd": dict(title="Black wire · ground", info="pH board ground, through the Crowtail cable's black wire.", frm="Crowtail GND (black)", to="− rail", kind="gnd"),
    "wire_ph_vcc": dict(title="Orange wire · 5 V", info="The only 5 V wire. Powers the pH board, through the Crowtail cable's red wire.", frm="Crowtail VCC (red)", to="ESP32 5V", kind="5v"),
    "wire_ph_sig": dict(title="Blue wire · pH signal", info="Analog voltage of about 1.4–2.2 V (about 1.74 V near neutral), wired directly with no divider.", frm="Crowtail SIG (yellow)", to="ESP32 IO2 (ADC)", kind="signal", live="ph"),
    "crowtail_gnd": dict(title="Crowtail black · ground", info="pH board ground inside the Crowtail cable.", frm="pH board GND", to="taped plug → black jumper", kind="gnd"),
    "crowtail_vcc": dict(title="Crowtail red · 5 V", info="pH board power inside the Crowtail cable.", frm="pH board VCC", to="taped plug → orange jumper", kind="5v"),
    "crowtail_nc": dict(title="Crowtail white · not connected", info="Unused. Its hole in the plug is left empty.", frm="pH board NC", to="nothing", kind="none"),
    "crowtail_sig": dict(title="Crowtail yellow · pH signal", info="The pH board's output inside the Crowtail cable.", frm="pH board SIG", to="taped plug → blue jumper", kind="signal", live="ph"),
}


def item_of(name):
    for prefix in ("endpins_", "ends_"):
        if name.startswith(prefix):
            return item_of(name[len(prefix):])
    if name in ITEMS:
        return name
    table = [("lead_fork", "fork_lead"), ("rail_plus", "rail_plus"), ("rail_minus", "rail_minus"), ("breadboard", "breadboard"),
             ("rail_marks", "breadboard"), ("esp32", "esp32"), ("header_", "esp32"), ("dht22", "dht22"), ("lm393", "moisture_board"),
             ("moisture_fork", "moisture_fork"), ("fork_", "moisture_fork"), ("ph_probe", "ph_probe"), ("ph_", "ph_board"),
             ("crowtail_plugs", "crowtail_plug"), ("plug_tape", "crowtail_plug"), ("usb", "usb")]
    for prefix, item in table:
        if name.startswith(prefix):
            return item
    raise KeyError(f"no hover item for part {name!r}")


def main(out_set="wiring"):
    viewer = OUT / out_set
    viewer.mkdir(parents=True, exist_ok=True)
    parts = build_parts()
    children, manifest = [], []
    for name, shape, color, group, desc in parts:
        shape.label = name
        shape.color = Color(color)
        children.append(shape)
        # Swept wires and text tessellate into huge meshes at fine tolerance; they read fine coarser
        coarse = name.startswith(("wire_", "crowtail_", "lead_")) or name.endswith(("cable", "silkscreen"))
        export_stl(shape, str(viewer / f"{name}.stl"), tolerance=0.25 if coarse else 0.08,
                   angular_tolerance=0.6 if coarse else 0.3)
        item = item_of(name)
        hover = {k: v for k, v in ITEMS[item].items()}
        manifest.append({"name": name, "file": f"{name}.stl", "color": color, "group": group, "description": desc,
                         "item": item, **{("from" if k == "frm" else k): v for k, v in hover.items()}})
        print(f"  built {name}")
    assembly = Compound(label="deepcrop_wiring_bench", children=children)
    export_step(assembly, str(OUT / "wiring_bench_assembly.step"))
    (viewer / "parts.json").write_text(json.dumps(manifest, indent=2))
    bb = assembly.bounding_box()
    print(f"Assembly size: {bb.size.X:.0f} x {bb.size.Y:.0f} x {bb.size.Z:.0f} mm, {len(parts)} parts")


if __name__ == "__main__":
    main()
