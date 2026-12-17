#!/usr/bin/env bash
# Build the 3D-printed case from the PCB: tools/build_case.sh (from the repo root).
# Needs OpenSCAD and the KiCad pcbnew Python module.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
C="$ROOT/case"; IMG="$ROOT/docs/img"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
SCAD="$C/openspand_respin_case.scad"
scad() { openscad "$@" "$SCAD" 2>&1 | grep -iE "error|warning" || true; }

python3 "$ROOT/tools/case_data.py" "$ROOT/hardware/OpenSpand_Respin.kicad_pcb" "$C/board_data.scad" \
    2>&1 | grep -v "Font '" || true

scad -D 'part="front"' -o "$C/OpenSpand_Respin_case_front.stl"
scad -D 'part="back"'  -o "$C/OpenSpand_Respin_case_back.stl"
python3 "$ROOT/tools/stl_check.py" info "$C"/OpenSpand_Respin_case_*.stl

# fit checks: nothing on the board may cut into a shell, and the shells must not overlap
for t in collide_front collide_back shells; do
    openscad -D "part=\"$t\"" -o "$TMP/$t.stl" "$SCAD" >/dev/null 2>&1 || true
done
python3 "$ROOT/tools/stl_check.py" empty "$TMP"/collide_front.stl "$TMP"/collide_back.stl "$TMP"/shells.stl

png() { scad -D "part=\"$1\"" -D 'print_ready=false' --colorscheme=Tomorrow --imgsize=1400,1000 \
            --autocenter --viewall --camera=0,0,0,$2,0,$3,0 -o "$IMG/$4"; }
png exploded 62 30 case_exploded.png
png assembly 55 210 case_assembled.png
png front    40 25  case_front_shell.png
png back     140 20 case_back_shell.png
scad -D 'part="sections"' -o "$TMP/sections.svg"
rsvg-convert -w 1400 -b white "$TMP/sections.svg" -o "$IMG/case_wall_openings.png"
echo "case done -> $C"
