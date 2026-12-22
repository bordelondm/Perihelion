import struct, zipfile
z = zipfile.ZipFile('Perihelion.apk')
def pool(b, o):
  t, hs, sz, n, sn, fl, ss, st = struct.unpack_from('<HHIIIIII', b, o); assert t == 1 and fl == 0
  offs = struct.unpack_from('<%dI' % n, b, o+hs); out = []
  for x in offs:
    p = o+ss+x; ln, = struct.unpack_from('<H', b, p); out.append(b[p+2:p+2+2*ln].decode('utf-16-le')); assert b[p+2+2*ln:p+4+2*ln] == b'\0\0'
  return out, o+sz
m = z.read('AndroidManifest.xml'); t, hs, sz = struct.unpack_from('<HHI', m, 0); assert t == 3 and sz == len(m)
S, o = pool(m, 8); rid = []; depth = 0; ns = {}
while o < len(m):
  t, hs, sz = struct.unpack_from('<HHI', m, o)
  if t == 0x180: rid = struct.unpack_from('<%dI' % ((sz-8)//4), m, o+8)
  elif t == 0x100: pfx, uri = struct.unpack_from('<II', m, o+16); ns[uri] = S[pfx]
  elif t == 0x102:
    _, nm, ast, asz, ac = struct.unpack_from('<IIHHH', m, o+16); attrs = []
    for k in range(ac):
      a_ns, a_nm, raw, vs, r0, dt, data = struct.unpack_from('<IIIHBBI', m, o+16+ast+k*asz)
      key = (ns.get(a_ns, '') + ':' if a_ns != 0xffffffff else '') + S[a_nm] + (f'[{hex(rid[a_nm])}]' if a_nm < len(rid) else '')
      val = S[data] if dt == 3 else ('true' if data else 'false') if dt == 0x12 else f'@{hex(data)}' if dt == 1 else hex(data) if dt == 0x11 else data
      attrs.append(f'{key}={val!r}')
    print('  '*depth + f'<{S[nm]} ' + ' '.join(attrs) + '>'); depth += 1
  elif t == 0x103: depth -= 1
  o += sz
assert depth == 0
r = z.read('resources.arsc'); t, hs, sz, pc = struct.unpack_from('<HHII', r, 0); assert t == 2 and sz == len(r) and pc == 1
G, o = pool(r, 12)
t, hs, sz, pid = struct.unpack_from('<HHII', r, o); name = r[o+12:o+268].decode('utf-16-le').rstrip('\0')
tso, lpt, kso, lpk = struct.unpack_from('<IIII', r, o+268)
TS, _ = pool(r, o+tso); KS, e = pool(r, o+kso); assert o+sz == len(r)
p = e
while p < o+sz:
  ct, chs, csz = struct.unpack_from('<HHI', r, p)
  if ct == 0x201:
    tid, fl, res, ec, es = struct.unpack_from('<BBHII', r, p+8); cfgsz, = struct.unpack_from('<I', r, p+20)
    eo, = struct.unpack_from('<I', r, p+chs); es_, ef, key = struct.unpack_from('<HHI', r, p+es+eo); vsz, _, dt, data = struct.unpack_from('<HBBI', r, p+es+eo+8)
    print(f'res 0x{pid:02x}{tid:02x}{0:04x}  {name}:{TS[tid-1]}/{KS[key]} -> {G[data]!r} (config size {cfgsz})')
  p += csz
assert 'res/drawable/icon.png' in z.namelist()
