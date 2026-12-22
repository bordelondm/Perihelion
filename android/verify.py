import struct, hashlib, zlib, sys
apk = open('Perihelion.apk','rb').read()
# ---------- v2 signature, parsed like Android's ApkSignatureSchemeV2Verifier
eo = apk.rfind(b'PK\x05\x06'); cd_off, = struct.unpack_from('<I', apk, eo+16); cd_size, = struct.unpack_from('<I', apk, eo+12)
assert apk[cd_off-16:cd_off] == b'APK Sig Block 42'
sz, = struct.unpack_from('<Q', apk, cd_off-24); blk = cd_off - sz - 8
assert struct.unpack_from('<Q', apk, blk)[0] == sz
p = blk + 8; pairs = {}
while p < cd_off - 24:
  ln, = struct.unpack_from('<Q', apk, p); i, = struct.unpack_from('<I', apk, p+8); pairs[i] = apk[p+12:p+8+ln]; p += 8 + ln
v = pairs[0x7109871a]
def lp(b, o): n, = struct.unpack_from('<I', b, o); return b[o+4:o+4+n], o+4+n
signers,_ = lp(v,0); signer,_ = lp(signers,0)
signed, o = lp(signer, 0); sigs, o = lp(signer, o); pub, o = lp(signer, o)
sig1,_ = lp(sigs,0); alg, = struct.unpack_from('<I', sig1, 0); sigb,_ = lp(sig1,4)
from cryptography.hazmat.primitives.serialization import load_der_public_key
from cryptography.hazmat.primitives import hashes; from cryptography.hazmat.primitives.asymmetric import padding
from cryptography import x509
load_der_public_key(pub).verify(sigb, signed, padding.PKCS1v15(), hashes.SHA256())
digs, o2 = lp(signed,0); certs, o2 = lp(signed,o2); d1,_ = lp(digs,0); dalg, = struct.unpack_from('<I', d1, 0); dig,_ = lp(d1,4)
cert,_ = lp(certs,0); c = x509.load_der_x509_certificate(cert)
assert c.public_key().public_bytes(__import__('cryptography.hazmat.primitives.serialization',fromlist=['x']).Encoding.DER, __import__('cryptography.hazmat.primitives.serialization',fromlist=['x']).PublicFormat.SubjectPublicKeyInfo) == pub
e = bytearray(apk[eo:]); struct.pack_into('<I', e, 16, blk)
secs = [apk[:blk], apk[cd_off:cd_off+cd_size], bytes(e)]
ch = [s[i:i+1048576] for s in secs for i in range(0, len(s), 1048576)]
top = hashlib.sha256(b'\x5a'+struct.pack('<I',len(ch))+b''.join(hashlib.sha256(b'\xa5'+struct.pack('<I',len(x))+x).digest() for x in ch)).digest()
print('v2: alg', hex(alg), hex(dalg), 'signature OK, digest match', top == dig, 'cert', c.subject.rfc4514_string())
# ---------- zip local-entry alignment / stored
import zipfile; z = zipfile.ZipFile('Perihelion.apk')
for zi in z.infolist():
  nl, xl = struct.unpack_from('<HH', apk, zi.header_offset+26); do = zi.header_offset+30+nl+xl
  print(f'  {zi.filename:24} data@{do} align4={do%4==0} method={zi.compress_type}')
# ---------- DEX
d = z.read('classes.dex')
assert zlib.adler32(d[12:]) == struct.unpack_from('<I', d, 8)[0] and hashlib.sha1(d[32:]).digest() == d[12:32]
h = struct.unpack_from('<20I', d, 32)
(fs, hs, endian, _, _, mapo, sn, so, tn, to, pn, po, fn, fo, mn, mo, cn, co, dsz, doff) = h
assert fs == len(d) and endian == 0x12345678
def uleb(b, o):
  r = s = 0
  while True:
    x = b[o]; o += 1; r |= (x & 0x7f) << s; s += 7
    if not x & 0x80: return r, o
def sget(i):
  off, = struct.unpack_from('<I', d, so+4*i); n, o = uleb(d, off); e = d.index(b'\0', o); return d[o:e].decode()
S = [sget(i) for i in range(sn)]; assert S == sorted(S)
Tt = [S[struct.unpack_from('<I', d, to+4*i)[0]] for i in range(tn)]
def tlist(off):
  if not off: return []
  n, = struct.unpack_from('<I', d, off); return [Tt[x] for x in struct.unpack_from('<%dH' % n, d, off+4)]
Pr = []
for i in range(pn):
  sh, rt, pa = struct.unpack_from('<III', d, po+12*i); Pr.append((S[sh], Tt[rt], tlist(pa)))
Me = []
for i in range(mn):
  c, p, nm = struct.unpack_from('<HHI', d, mo+8*i); Me.append(f'{Tt[c]}->{S[nm]}({"".join(Pr[p][2])}){Pr[p][1]}')
  sh, rt, pa = Pr[p]; exp = ''.join('L' if t[0] in 'L[' else t for t in [rt]+pa); assert sh == exp, (sh, exp)
cls, acc, sup, itf, src, ann, cdo, sv = struct.unpack_from('<8I', d, co)
print('class', Tt[cls], 'extends', Tt[sup], 'access', acc)
o = cdo; a, o = uleb(d,o); b, o = uleb(d,o); nd, o = uleb(d,o); nv, o = uleb(d,o)
ms = []; idx = 0
for k in range(nd+nv):
  if k == nd: idx = 0
  df, o = uleb(d,o); fl, o = uleb(d,o); co_, o = uleb(d,o); idx += df; ms.append((idx, fl, co_))
NAMES = {0x0e:'return-void',0x12:'const/4',0x13:'const/16',0x14:'const',0x0c:'move-result-object',0x1a:'const-string',0x22:'new-instance',0x6e:'invoke-virtual',0x6f:'invoke-super',0x70:'invoke-direct'}
SIZE = {0x0e:1,0x12:1,0x13:2,0x14:3,0x0c:1,0x1a:2,0x22:2,0x6e:3,0x6f:3,0x70:3}
for idx, fl, cof in ms:
  regs, ins, outs, tries, dbg, n = struct.unpack_from('<HHHHII', d, cof)
  u = struct.unpack_from('<%dH' % n, d, cof+16)
  print(f'\n{Me[idx]} flags={hex(fl)} regs={regs} ins={ins} outs={outs}')
  i = 0; maxargs = 0
  while i < n:
    op = u[i] & 0xff; nm = NAMES[op]; A = (u[i] >> 8)
    if op in (0x6e,0x6f,0x70):
      cnt = A >> 4; rr = [u[i+2] & 0xf, (u[i+2]>>4)&0xf, (u[i+2]>>8)&0xf, (u[i+2]>>12)&0xf, A & 0xf][:cnt]; maxargs = max(maxargs, cnt)
      assert all(r < regs for r in rr); txt = f'{{{", ".join("v%d"%r for r in rr)}}}, {Me[u[i+1]]}'
    elif op == 0x12: txt = f'v{A&0xf}, {A>>4}'
    elif op == 0x13: txt = f'v{A}, {hex(u[i+1])}'
    elif op == 0x14: txt = f'v{A}, {hex(u[i+1] | u[i+2]<<16)}'
    elif op == 0x1a: txt = f'v{A}, "{S[u[i+1]]}"'
    elif op == 0x22: txt = f'v{A}, {Tt[u[i+1]]}'
    elif op == 0x0c: txt = f'v{A}'
    else: txt = ''
    print(f'   {i:3}: {nm} {txt}'); i += SIZE[op]
  assert maxargs <= outs and i == n
# map list sanity
mc, = struct.unpack_from('<I', d, mapo); items = [struct.unpack_from('<HHII', d, mapo+4+12*k) for k in range(mc)]
offs = [x[3] for x in items]; assert offs == sorted(offs), 'map not ordered'
print('\nmap ok:', [(hex(t), n) for t,_,n,_ in items])
