#!/usr/bin/env python3
"""Small STL helper for the case build (no numpy needed).

  stl_check.py info  a.stl ...          bounding box, triangle count, volume
  stl_check.py empty a.stl ...          fail if any file encloses volume
                                       (touching faces have zero volume and pass)
"""
import struct,sys
def tris(p):
    d=open(p,'rb').read()
    if d[:5]==b'solid' and b'facet' in d[:300]:
        v=[tuple(map(float,l.split()[1:4])) for l in d.decode().splitlines() if l.strip().startswith('vertex')]
        return [v[i:i+3] for i in range(0,len(v),3)]
    n=struct.unpack('<I',d[80:84])[0]
    return [[struct.unpack('<3f',d[84+50*i+12*k:84+50*i+12*k+12]) for k in (1,2,3)] for i in range(n)]
def vol(t): return abs(sum((a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6 for a,b,c in t))
def info(p):
    t=tris(p)
    if not t: return p+": empty", 0.0
    xs,ys,zs=zip(*[v for tr in t for v in tr])
    v=vol(t)
    return ("%-34s tris %5d  vol %9.3f mm3  size %.2f x %.2f x %.2f mm"%(p.split('/')[-1],len(t),v,max(xs)-min(xs),max(ys)-min(ys),max(zs)-min(zs))), v

if __name__=="__main__":
    mode, files = sys.argv[1], sys.argv[2:]
    bad = 0
    for p in files:
        line, v = info(p)
        if mode == "empty":
            ok = v < 0.01
            bad += not ok
            print(("ok    " if ok else "CLASH ") + line)
        else:
            print(line)
    sys.exit(1 if bad else 0)
