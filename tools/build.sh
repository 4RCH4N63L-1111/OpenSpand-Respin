#!/usr/bin/env bash
# Rebuild the OpenSpand Respin hardware from the upstream V1.31 design.
#   tools/build.sh            (run from the repository root)
# Needs KiCad 10 (kicad-cli + the pcbnew Python module).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
UP="$ROOT/upstream/OpenSpand_HW/V1.31"
HW="$ROOT/hardware"
OUT="$ROOT/fabrication"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
quiet() { grep -v -E "Font '|swig/python|Debug: Adding" || true; }

cd "$ROOT/tools"
python3 sch_respin.py "$UP/OpenSpandPico2XL.kicad_sch" "$HW/OpenSpand_Respin.kicad_sch"
python3 export_symlib.py "$HW/OpenSpand_Respin.kicad_sch" "$HW/OpenSpand_Respin.kicad_sym"
python3 make_footprints.py "$HW/OpenSpand_Respin.pretty"

cd "$HW"
kicad-cli sch export netlist --format kicadxml -o "$TMP/net.xml" OpenSpand_Respin.kicad_sch 2>&1 | quiet
python3 "$ROOT/tools/pcb_respin.py" "$UP/OpenSpandPico2XL.kicad_pcb" "$TMP/net.xml" OpenSpand_Respin.kicad_pcb 2>&1 | quiet
python3 "$ROOT/tools/route.py" OpenSpand_Respin.kicad_pcb J3.2:0.5 C4.1:0.5 J3.6 J3.5 J3.4 J3.3 C5.1 2>&1 | quiet

mkdir -p "$OUT/reports"
kicad-cli sch erc --severity-all -o "$OUT/reports/erc.rpt" OpenSpand_Respin.kicad_sch 2>&1 | quiet | grep -i found
kicad-cli pcb drc --severity-all --schematic-parity -o "$OUT/reports/drc.rpt" OpenSpand_Respin.kicad_pcb 2>&1 | quiet | grep -i found

# ---- fabrication outputs --------------------------------------------------
G="$OUT/gerbers"
rm -rf "$G" && mkdir -p "$G"
kicad-cli pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,Edge.Cuts \
    --subtract-soldermask --use-drill-file-origin -o "$G/" OpenSpand_Respin.kicad_pcb 2>&1 | quiet >/dev/null
kicad-cli pcb export drill --format excellon --excellon-separate-th --generate-map --map-format gerberx2 \
    --drill-origin plot -o "$G/" OpenSpand_Respin.kicad_pcb 2>&1 | quiet >/dev/null
rm -f "$OUT/OpenSpand_Respin_gerbers.zip"
(cd "$G" && zip -q -9 "$OUT/OpenSpand_Respin_gerbers.zip" ./*)
kicad-cli sch export bom --fields 'Reference,Value,Footprint,${QUANTITY},Description' \
    --labels 'Refs,Value,Footprint,Qty,Description' --group-by 'Value,Footprint' \
    --exclude-dnp -o "$OUT/OpenSpand_Respin_kicad_bom.csv" OpenSpand_Respin.kicad_sch 2>&1 | quiet >/dev/null
kicad-cli sch export pdf -o "$OUT/OpenSpand_Respin_schematic.pdf" OpenSpand_Respin.kicad_sch 2>&1 | quiet >/dev/null
kicad-cli pcb export pdf --layers F.Cu,B.Cu,F.SilkS,Edge.Cuts --mode-separate \
    -o "$OUT/pcb_pdf/" OpenSpand_Respin.kicad_pcb 2>&1 | quiet >/dev/null || true
mkdir -p "$ROOT/docs/img"
for side in top bottom; do
  kicad-cli pcb render --side "$side" --quality high --width 1600 --height 1250 --background opaque \
      -o "$ROOT/docs/img/pcb_$side.png" OpenSpand_Respin.kicad_pcb 2>&1 | quiet >/dev/null || true
done
kicad-cli pcb export svg --mode-single --layers F.Cu,B.Cu,F.SilkS,Edge.Cuts --exclude-drawing-sheet \
    --fit-page-to-board -o "$TMP/layout.svg" OpenSpand_Respin.kicad_pcb 2>&1 | quiet >/dev/null
rsvg-convert -w 1800 -b white "$TMP/layout.svg" -o "$ROOT/docs/img/pcb_layout.png"
kicad-cli sch export svg -o "$TMP/" OpenSpand_Respin.kicad_sch 2>&1 | quiet >/dev/null
rsvg-convert -w 2400 -b white "$TMP/OpenSpand_Respin.svg" -o "$ROOT/docs/img/schematic.png"

# ---- checks ----------------------------------------------------------------
cd "$ROOT"
python3 tools/verify.py "$UP/OpenSpandPico2XL.kicad_pcb" "$HW/OpenSpand_Respin.kicad_pcb" 2>&1 | quiet \
    | tee "$OUT/reports/verify.txt"
(cd sim && for c in *.cir; do ngspice -b "$c" >/dev/null 2>&1; done)
"$ROOT/tools/build_case.sh"
echo "done -> $OUT"
