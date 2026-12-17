// OpenSpand Respin - two-part 3D-printed case
//
// The board stands upright behind the ZX81. Its bottom side (ZX81 edge socket,
// LEDs) faces the computer and the user. This model calls that side the FRONT
// shell; the component side is covered by the BACK shell.
//
// The board is clamped between the two shells by three M2 screws with washers
// through its three mounting holes (H1 and the two holes beside the edge
// socket). Screws go in from the back, through the back shell's posts and the
// board, into standoffs in the front shell.
//
// Positions come from board_data.scad, generated from the PCB by
// tools/case_data.py. Part heights and opening sizes are the parameters below.
//
//   openscad -D 'part="front"' -o front.stl openspand_respin_case.scad
//   part = front | back | assembly | exploded | parts | collide_front | collide_back | shells
//
// Licence: CC BY-SA 4.0, like the OpenSpand hardware it fits.

include <board_data.scad>

part = "assembly";
print_ready = true;     // front/back: lay flat for printing (no supports needed)

/* [Shell] */
wall    = 2.2;          // side wall
gap     = 0.9;          // board edge to wall
floor_t = 2.0;          // front face thickness
ceil_t  = 2.0;          // back face thickness
pcb     = 1.6;
b_clear = 4.0;          // board bottom face to inside of front face (as upstream)
f_clear = 18.0;         // board top face to inside of back face
lip_t   = 1.0;          // locating lip on the front shell
lip_h   = 2.0;
fit     = 0.15;         // clearance between the shells

/* [Screws: M2 x 8 (or x 10) + M2 washer] */
screw_d     = 2.4;      // clearance through the back posts
head_bore   = 5.8;      // for the washer (5 mm OD) and a pan or cheese head
post_d      = 8.6;
post_floor  = 3.0;      // plastic under the washer, clamping the board
standoff_d  = 7.0;
use_inserts = false;    // true: holes for M2 heat-set inserts instead of self-tapping
pilot_d     = 1.7;      // self-tapping M2 into PLA/PETG
insert_d    = 3.2;
hole_depth  = 5.4;      // below the board; leaves 0.6 mm skin on the front face
support     = [204.58, 64.45];   // rest post under the corner without a hole

/* [Openings] */
sw_z    = 3.6;          // switch actuator axis above the board (PTS645 right-angle)
sw_w    = 4.8;
hdr_h   = 6.5;          // J2 / J5 right-angle header openings
hdr_m   = 2.3;          // beyond the outer pins (a 2xN Dupont shell fits)
rca_z   = 6.0;          // RCA socket axis above the board
rca_d   = 11.5;
sd_bot  = 1.0;          // micro-SD module slot, above the board
sd_top  = 9.5;
sd_m    = 0.6;
led_d   = 5.3;          // 5 mm LED domes poke through
win     = [63.4, 11.6]; // ZX81 edge socket window (upstream: 62.4 x 11.0)

/* [Part models for checking and renders] */
sock_body = [62.4, 9.4, 9.0];   // 2x23 0.1" card edge socket: length, width, height
sd_pcb_z  = 2.5;                // module PCB above the board (straight header)
sd_h      = 5.0;                // module PCB + parts

$fn = 48;
eps = 0.01;

cx = (board[0] + board[2]) / 2;
cy = (board[1] + board[3]) / 2;
bw = board[2] - board[0];
bh = board[3] - board[1];
zF  = pcb;                       // board top face = the split between the shells
zFo = -(b_clear + floor_t);      // outside of the front face
zFi = -b_clear;
zBi = pcb + f_clear;             // inside of the back face
zBo = zBi + ceil_t;
r_in  = board_r + gap;
r_out = r_in + wall;

function P(p) = [p[0] - cx, cy - p[1]];          // board mm -> case XY, y up
module at(p, z = 0) translate([P(p)[0], P(p)[1], z]) children();

// board outline grown by d (2D)
module outline(d) offset(r = board_r + d) square([bw - 2 * board_r, bh - 2 * board_r], center = true);
module ring(d0, d1) difference() { outline(d1); outline(d0); }
module slab(z0, z1) translate([0, 0, z0]) linear_extrude(z1 - z0) children();

// U-shaped slot through a wall, open at the split: axis along X (side walls) or Y
module uslot(w, z_axis, along_x) {
    L = 30;
    rotate([0, 0, along_x ? 0 : 90])
    hull() {
        translate([-L / 2, -w / 2, zF - eps]) cube([L, w, eps]);
        translate([-L / 2, 0, zF + z_axis]) rotate([0, 90, 0]) cylinder(d = w, h = L);
    }
}

// openings in the walls (cut from both shells above the split)
module openings() {
    // Config / Reset actuators, top edge
    for (x = [sw0_x, sw1_x])
        at([x, board[1] - gap - wall / 2]) uslot(sw_w, sw_z, false);
    // J2 External SPI, left edge
    at([board[0] - gap - wall / 2, (j2_y[0] + j2_y[1]) / 2], zF - eps)
        translate([-15, -(j2_y[1] - j2_y[0] + 2 * hdr_m) / 2, 0])
            cube([30, j2_y[1] - j2_y[0] + 2 * hdr_m, hdr_h]);
    // J5 I2C + UART, right edge
    at([board[2] + gap + wall / 2, (j5_y[0] + j5_y[1]) / 2], zF - eps)
        translate([-15, -(j5_y[1] - j5_y[0] + 2 * hdr_m) / 2, 0])
            cube([30, j5_y[1] - j5_y[0] + 2 * hdr_m, hdr_h]);
    // RCA video socket, right edge
    at([board[2] + gap + wall / 2, rca_y]) uslot(rca_d, rca_z, true);
    // micro-SD module end and card slot, right edge
    at([board[2] + gap + wall / 2, (sdmod[1] + sdmod[3]) / 2], zF - eps)
        translate([-15, -(sdmod[3] - sdmod[1] + 2 * sd_m) / 2, 0])
            cube([30, sdmod[3] - sdmod[1] + 2 * sd_m, sd_top]);
}

// ---------------------------------------------------------------- front shell
module front_shell() {
    difference() {
        union() {
            difference() {
                slab(zFo, zF) outline(gap + wall);
                slab(zFi, zF + 1) outline(gap);
            }
            slab(zF - eps, zF + lip_h) ring(gap, gap + lip_t);          // locating lip
            for (h = holes) at(h, zFi - eps) cylinder(d = standoff_d, h = -zFi + eps);
            at(support, zFi - eps) cylinder(d = 5, h = -zFi + eps);
        }
        for (h = holes) at(h, -hole_depth) cylinder(d = use_inserts ? insert_d : pilot_d, h = hole_depth + 1);
        // ZX81 edge socket window
        at([(edge_pins[0] + edge_pins[1]) / 2, (edge_pins[2] + edge_pins[3]) / 2], zFo - 1)
            translate([-win[0] / 2, -win[1] / 2, 0]) cube([win[0], win[1], floor_t + 2]);
        // LEDs
        for (l = [d0, d1]) at(l, zFo - 1) cylinder(d = led_d, h = floor_t + 2);
        openings();
    }
}

// ----------------------------------------------------------------- back shell
module back_shell() {
    difference() {
        union() {
            slab(zBi, zBo) outline(gap + wall);
            slab(zF + lip_h, zBi + eps) ring(gap, gap + wall);
            slab(zF, zF + lip_h + eps) ring(gap + lip_t + fit, gap + wall);
            for (h = holes) at(h, zF) cylinder(d = post_d, h = zBi - zF + eps);
        }
        // room for the front shell's lip (also trims the posts next to it)
        slab(zF - 1, zF + lip_h + fit) ring(gap - fit, gap + lip_t + fit);
        for (h = holes) {
            at(h, zF - 1) cylinder(d = screw_d, h = 40);
            at(h, zF + post_floor) cylinder(d = head_bore, h = 40);
        }
        openings();
        // name on the back
        translate([0, 6, zBo - 0.6])
            linear_extrude(1) text("OpenSpand", size = 9, font = "Liberation Sans:style=Bold",
                                   halign = "center", valign = "center");
        translate([0, -8, zBo - 0.6])
            linear_extrude(1) text("Respin", size = 9, font = "Liberation Sans:style=Bold",
                                   halign = "center", valign = "center");
    }
}

// ------------------------------------------------- board and parts (checking)
module board_model() {
    color("darkgreen") slab(0, pcb) difference() {
        outline(0);
        for (h = holes) translate(P(h)) circle(d = 2.5);
    }
}
module parts_model() {
    for (p = parts) {
        z0 = p[5] == 0 ? zF : -p[4];
        if (p[6] == "D0" || p[6] == "D1") {                // LED: flange + body
            c = [(p[0] + p[2]) / 2, (p[1] + p[3]) / 2];
            l = p[6] == "D0" ? d0 : d1;
            at(l, -1) cylinder(d = 5.8, h = 1);
            at(l, -p[4]) cylinder(d = 5.0, h = p[4]);
        } else if (p[6] == "SW0" || p[6] == "SW1") {       // body on board + actuator
            at([p[0], p[3]], zF) cube([p[2] - p[0], p[3] - board[1] - 0.2, p[4]]);
            at([p[6] == "SW0" ? sw0_x : sw1_x, board[1] + 0.2], zF + sw_z)
                rotate([-90, 0, 0]) cylinder(d = 3.5, h = board[1] + 0.2 - sw_tip_y);
        } else if (p[6] == "VideoConnector1") {           // body + barrel out of the edge
            at([p[0], p[3]], zF) cube([p[2] - p[0], p[3] - p[1], p[4]]);
            at([p[2] - 1, rca_y], zF + rca_z) rotate([0, 90, 0]) cylinder(d = 8, h = board[2] + 1.0 - p[2] + 1);
        } else
            at([p[0], p[3]], z0) cube([p[2] - p[0], p[3] - p[1], p[4]]);
    }
    // micro-SD module (flat on a straight header) and its header
    at([sdmod[0] + 0.5, sdmod[3] - 0.5], zF + sd_pcb_z)
        cube([sdmod[2] - sdmod[0] - 1, sdmod[3] - sdmod[1] - 1, sd_h]);
    // ZX81 edge socket on the bottom side
    at([(edge_pins[0] + edge_pins[1]) / 2, (edge_pins[2] + edge_pins[3]) / 2], -sock_body[2])
        translate([-sock_body[0] / 2, -sock_body[1] / 2, 0]) cube(sock_body);
}

// the four side walls seen from outside, both shells, as 2D sections
module wall_sections() {
    d = gap + wall / 2;
    module sec(m, c) projection() multmatrix(m) intersection() {
        union() { front_shell(); back_shell(); }
        translate(c) cube([abs(c[0]) < 1 ? 200 : 0.4, abs(c[0]) < 1 ? 0.4 : 200, 60], center = true);
    }
    X = bw / 2 + d; Y = bh / 2 + d;
    module label(t) translate([-55, zFo - 7]) text(t, size = 3.6, font = "Liberation Sans");
    module split(w) translate([-w / 2, zF - 0.15]) square([w, 0.3]);   // shell joint
    translate([0, 0]) {
        difference() { sec([[0,1,0,0],[0,0,1,0],[1,0,0,0]], [X, 0, 0]); split(90); }
        label("Right side: RCA video, J5 I2C/UART, micro-SD card");
    }
    translate([0, -45]) {
        difference() { sec([[0,-1,0,0],[0,0,1,0],[1,0,0,0]], [-X, 0, 0]); split(90); }
        label("Left side: J2 external SPI");
    }
    translate([0, -90]) {
        difference() { sec([[-1,0,0,0],[0,0,1,0],[0,1,0,0]], [0, Y, 0]); split(110); }
        label("Top edge: Config and Reset buttons");
    }
    translate([0, -135]) {
        difference() { sec([[1,0,0,0],[0,0,1,0],[0,1,0,0]], [0, -Y, 0]); split(110); }
        label("Bottom edge (closed). Each view from outside; front shell below the joint line");
    }
}

module front_print() { translate([0, 0, -zFo]) front_shell(); }
module back_print()  { translate([0, 0, zBo]) rotate([180, 0, 0]) back_shell(); }

if (part == "front")         { if (print_ready) front_print(); else front_shell(); }
else if (part == "back")     { if (print_ready) back_print();  else back_shell(); }
else if (part == "parts")    { board_model(); parts_model(); }
else if (part == "collide_front") intersection() { front_shell(); union() { board_model(); parts_model(); } }
else if (part == "collide_back")  intersection() { back_shell();  union() { board_model(); parts_model(); } }
else if (part == "sections")     wall_sections();
else if (part == "shells")        intersection() { front_shell(); back_shell(); }
else if (part == "exploded") {
    color("#2b2b2b") translate([0, 0, -25]) front_shell();
    board_model(); color("silver") parts_model();
    color("#3a3a3a", 0.95) translate([0, 0, 30]) back_shell();
}
else {
    color("#2b2b2b") front_shell();
    board_model(); color("silver") parts_model();
    color("#3a3a3a", 0.35) back_shell();
}
