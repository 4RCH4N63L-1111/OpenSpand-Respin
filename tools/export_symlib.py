#!/usr/bin/env python3
"""Write the symbols embedded in a schematic out as a KiCad symbol library.

usage: export_symlib.py design.kicad_sch out.kicad_sym
"""
import sys

import sx
from sx import Q

t = sx.parse(open(sys.argv[1]).read())
lib = ["kicad_symbol_lib", ["version", "20241209"], ["generator", Q("kicad_symbol_editor")],
       ["generator_version", Q("9.0")]]
for s in sx.find(t, "lib_symbols")[1:]:
    s[1] = Q(str(s[1]).split(":")[-1])
    lib.append(s)
open(sys.argv[2], "w").write(sx.dump(lib) + "\n")
print("wrote %d symbols" % (len(lib) - 4))
