"""Build Perihelion.apk from scratch: dex, binary manifest, resources.arsc, zip, APK v2 signature.
No Android SDK needed. Needs Python 3, Pillow and cryptography.
Usage: python3 build_apk.py ../index.html Perihelion.apk
The signing key is created on first run as signing_key.pem next to this script (kept out of git)."""
import struct, hashlib, zlib, sys, io, datetime
from PIL import Image, ImageDraw, ImageFilter

PKG = 'com.claude.perihelion'
CLS = 'L' + PKG.replace('.', '/') + '/MainActivity;'

def uleb(n):
    out = bytearray()
    while True:
        b = n & 0x7f; n >>= 7
        if n: out.append(b | 0x80)
        else: out.append(b); return bytes(out)

def align(buf, a):
    while len(buf) % a: buf.append(0)

# ---------------------------------------------------------------- DEX
def build_dex():
    A, CTX, BUN, VIEW, WIN = 'Landroid/app/Activity;', 'Landroid/content/Context;', 'Landroid/os/Bundle;', 'Landroid/view/View;', 'Landroid/view/Window;'
    WS, WV, STR = 'Landroid/webkit/WebSettings;', 'Landroid/webkit/WebView;', 'Ljava/lang/String;'
    URL = 'file:///android_asset/index.html'
    # (class, name, return, params)
    meths = [
        (A, '<init>', 'V', []), (A, 'onCreate', 'V', [BUN]), (A, 'requestWindowFeature', 'Z', ['I']),
        (A, 'getWindow', WIN, []), (A, 'setContentView', 'V', [VIEW]),
        (WIN, 'setFlags', 'V', ['I', 'I']),
        (WV, '<init>', 'V', [CTX]), (WV, 'setBackgroundColor', 'V', ['I']), (WV, 'getSettings', WS, []), (WV, 'loadUrl', 'V', [STR]),
        (WS, 'setJavaScriptEnabled', 'V', ['Z']), (WS, 'setDomStorageEnabled', 'V', ['Z']), (WS, 'setMediaPlaybackRequiresUserGesture', 'V', ['Z']),
        (CLS, '<init>', 'V', []), (CLS, 'onCreate', 'V', [BUN]),
    ]
    short = lambda t: 'L' if t[0] in 'L[' else t
    protos = sorted({(r, tuple(p)) for _, _, r, p in meths})
    types = sorted({t for c, _, r, p in meths for t in [c, r, *p]})
    strings = set(types) | {n for _, n, _, _ in meths} | {URL}
    for r, p in protos: strings.add(short(r) + ''.join(short(x) for x in p))
    strings = sorted(strings, key=lambda s: s.encode('utf-16-be'))
    S = {s: i for i, s in enumerate(strings)}
    types.sort(key=lambda t: S[t]); T = {t: i for i, t in enumerate(types)}
    protos.sort(key=lambda pr: (T[pr[0]], [T[x] for x in pr[1]]))
    P = {pr: i for i, pr in enumerate(protos)}
    mlist = sorted(meths, key=lambda m: (T[m[0]], S[m[1]], P[(m[2], tuple(m[3]))]))
    M = {(m[0], m[1]): i for i, m in enumerate(mlist)}

    def m(c, n): return M[(c, n)]
    def i35(op, regs, idx):  # format 35c
        r = regs + [0] * (5 - len(regs))
        return [op | (len(regs) << 12) | (r[4] << 8), idx, r[0] | r[1] << 4 | r[2] << 8 | r[3] << 12]
    # <init>: regs 1 (p0=v0)
    init = i35(0x70, [0], m(A, '<init>')) + [0x000e]
    # onCreate: v0..v4 locals, p0=v5, p1=v6
    oc = []
    oc += i35(0x6f, [5, 6], m(A, 'onCreate'))
    oc += [0x1112]                                   # const/4 v1, 1
    oc += i35(0x6e, [5, 1], m(A, 'requestWindowFeature'))
    oc += i35(0x6e, [5], m(A, 'getWindow'))
    oc += [0x020c]                                   # move-result-object v2
    oc += [0x0313, 0x0400]                           # const/16 v3, 0x400 (FLAG_FULLSCREEN)
    oc += i35(0x6e, [2, 3, 3], m(WIN, 'setFlags'))
    oc += [0x0022, T[WV]]                            # new-instance v0, WebView
    oc += i35(0x70, [0, 5], m(WV, '<init>'))
    oc += [0x0314, 0x0818, 0xFF06]                   # const v3, 0xFF060818
    oc += i35(0x6e, [0, 3], m(WV, 'setBackgroundColor'))
    oc += i35(0x6e, [0], m(WV, 'getSettings'))
    oc += [0x020c]                                   # move-result-object v2
    oc += i35(0x6e, [2, 1], m(WS, 'setJavaScriptEnabled'))
    oc += i35(0x6e, [2, 1], m(WS, 'setDomStorageEnabled'))
    oc += [0x0312]                                   # const/4 v3, 0
    oc += i35(0x6e, [2, 3], m(WS, 'setMediaPlaybackRequiresUserGesture'))
    oc += [0x041a, S[URL]]                           # const-string v4, URL
    oc += i35(0x6e, [0, 4], m(WV, 'loadUrl'))
    oc += i35(0x6e, [5, 0], m(A, 'setContentView'))
    oc += [0x000e]

    # layout
    HDR = 0x70
    off_str = HDR
    off_type = off_str + 4 * len(strings)
    off_proto = off_type + 4 * len(types)
    off_meth = off_proto + 12 * len(protos)
    off_cls = off_meth + 8 * len(mlist)
    data_off = off_cls + 32
    data = bytearray()
    def here(): return data_off + len(data)
    # code items
    def code(regs, ins, outs, insns):
        align(data, 4); o = here()
        data.extend(struct.pack('<HHHHII', regs, ins, outs, 0, 0, len(insns)))
        data.extend(struct.pack('<%dH' % len(insns), *insns))
        return o
    off_code = None
    c_init = code(1, 1, 1, init); off_code = c_init
    c_oc = code(7, 2, 3, oc)
    # type lists
    align(data, 4); off_tl = here(); tl = {}
    for r, p in protos:
        if p and p not in tl:
            align(data, 4); tl[p] = here()
            data.extend(struct.pack('<I', len(p)) + struct.pack('<%dH' % len(p), *[T[x] for x in p]))
    # string data
    off_sd = here(); sd = []
    for s in strings:
        sd.append(here()); data.extend(uleb(len(s.encode('utf-16-le')) // 2) + s.encode('utf-8') + b'\0')
    # class data
    off_cd = here()
    mi, mo = m(CLS, '<init>'), m(CLS, 'onCreate')
    data.extend(uleb(0) + uleb(0) + uleb(1) + uleb(1))
    data.extend(uleb(mi) + uleb(0x10001) + uleb(c_init))
    data.extend(uleb(mo) + uleb(0x1) + uleb(c_oc))
    # map list
    align(data, 4); off_map = here()
    items = [(0x0000, 1, 0), (0x0001, len(strings), off_str), (0x0002, len(types), off_type), (0x0003, len(protos), off_proto),
             (0x0005, len(mlist), off_meth), (0x0006, 1, off_cls), (0x2001, 2, c_init), (0x1001, len(tl), off_tl),
             (0x2002, len(strings), off_sd), (0x2000, 1, off_cd), (0x1000, 1, off_map)]
    data.extend(struct.pack('<I', len(items)))
    for t, n, o in items: data.extend(struct.pack('<HHII', t, 0, n, o))
    size = data_off + len(data)

    f = bytearray(size)
    for i, o in enumerate(sd): struct.pack_into('<I', f, off_str + 4 * i, o)
    for i, t in enumerate(types): struct.pack_into('<I', f, off_type + 4 * i, S[t])
    for i, (r, p) in enumerate(protos):
        sh = short(r) + ''.join(short(x) for x in p)
        struct.pack_into('<III', f, off_proto + 12 * i, S[sh], T[r], tl[p] if p else 0)
    for i, (c, n, r, p) in enumerate(mlist): struct.pack_into('<HHI', f, off_meth + 8 * i, T[c], P[(r, tuple(p))], S[n])
    struct.pack_into('<IIIIIIII', f, off_cls, T[CLS], 0x1, T[A], 0, 0xffffffff, 0, off_cd, 0)
    f[data_off:] = data
    f[0:8] = b'dex\n035\0'
    struct.pack_into('<20I', f, 32, size, HDR, 0x12345678, 0, 0, off_map,
                     len(strings), off_str, len(types), off_type, len(protos), off_proto, 0, 0, len(mlist), off_meth, 1, off_cls,
                     len(data), data_off)
    f[12:32] = hashlib.sha1(f[32:]).digest()
    struct.pack_into('<I', f, 8, zlib.adler32(bytes(f[12:])))
    return bytes(f)

# ------------------------------------------------------- binary XML / string pools
def strpool(strs):
    body = bytearray(); offs = []
    for s in strs:
        offs.append(len(body)); u = s.encode('utf-16-le')
        body.extend(struct.pack('<H', len(u) // 2) + u + b'\0\0')
    align(body, 4)
    hdr = 28; start = hdr + 4 * len(strs)
    out = struct.pack('<HHIIIIII', 0x0001, hdr, start + len(body), len(strs), 0, 0, start, 0)
    return out + struct.pack('<%dI' % len(strs), *offs) + bytes(body)

ANDROID_NS = 'http://schemas.android.com/apk/res/android'
ATTR_IDS = {'label': 0x01010001, 'icon': 0x01010002, 'name': 0x01010003, 'exported': 0x01010010,
            'screenOrientation': 0x0101001e, 'configChanges': 0x0101001f, 'minSdkVersion': 0x0101020c,
            'versionCode': 0x0101021b, 'versionName': 0x0101021c, 'targetSdkVersion': 0x01010270}

def build_manifest():
    STR, INT, BOOL, REF, HEX = 0x03, 0x10, 0x12, 0x01, 0x11
    A = lambda n, t, v: ('a', n, t, v)
    tree = ('manifest', [('', 'package', STR, PKG), A('versionCode', INT, 2), A('versionName', STR, '1.1')], [
        ('uses-sdk', [A('minSdkVersion', INT, 24), A('targetSdkVersion', INT, 34)], []),
        ('uses-permission', [A('name', STR, 'android.permission.INTERNET')], []),
        ('uses-permission', [A('name', STR, 'android.permission.VIBRATE')], []),
        ('application', [A('label', STR, 'Perihelion'), A('icon', REF, 0x7f010000)], [
            ('activity', [A('name', STR, PKG + '.MainActivity'), A('exported', BOOL, 1), A('screenOrientation', INT, 1),
                          A('configChanges', HEX, 0x4a0), A('label', STR, 'Perihelion')], [
                ('intent-filter', [], [
                    ('action', [A('name', STR, 'android.intent.action.MAIN')], []),
                    ('category', [A('name', STR, 'android.intent.category.LAUNCHER')], [])])])])])
    attr_names = sorted(ATTR_IDS, key=lambda k: ATTR_IDS[k])
    strs = list(attr_names) + ['android', ANDROID_NS]
    def add(s):
        if s not in strs: strs.append(s)
        return strs.index(s)
    def walk(n):
        add(n[0])
        for a in n[1]:
            add(a[1])
            if a[2] == STR: add(a[3])
        for c in n[2]: walk(c)
    walk(tree)
    body = bytearray()
    body += struct.pack('<HHI', 0x0180, 8, 8 + 4 * len(attr_names)) + struct.pack('<%dI' % len(attr_names), *[ATTR_IDS[a] for a in attr_names])
    NS, URI = strs.index('android'), strs.index(ANDROID_NS)
    body += struct.pack('<HHIIIII', 0x0100, 16, 24, 1, 0xffffffff, NS, URI)
    def emit(n):
        nonlocal body
        attrs = []
        for a in n[1]:
            ns = URI if a[0] == 'a' else 0xffffffff
            name = strs.index(a[1]); t, v = a[2], a[3]
            raw = strs.index(v) if t == STR else 0xffffffff
            data = strs.index(v) if t == STR else (0xffffffff if (t == BOOL and v) else v)
            attrs.append((ATTR_IDS.get(a[1], 0xfffffff), struct.pack('<IIIHBBI', ns, name, raw, 8, 0, t, data)))
        attrs.sort(key=lambda x: x[0])
        ab = b''.join(x[1] for x in attrs)
        body += struct.pack('<HHIII', 0x0102, 16, 36 + len(ab), 1, 0xffffffff)
        body += struct.pack('<IIHHHHHH', 0xffffffff, strs.index(n[0]), 20, 20, len(attrs), 0, 0, 0) + ab
        for c in n[2]: emit(c)
        body += struct.pack('<HHIIIII', 0x0103, 16, 24, 1, 0xffffffff, 0xffffffff, strs.index(n[0]))
    emit(tree)
    body += struct.pack('<HHIIIII', 0x0101, 16, 24, 1, 0xffffffff, NS, URI)
    sp = strpool(strs)
    return struct.pack('<HHI', 0x0003, 8, 8 + len(sp) + len(body)) + sp + bytes(body)

def build_arsc():
    gp = strpool(['res/drawable/icon.png'])
    ts, ks = strpool(['drawable']), strpool(['icon'])
    spec = struct.pack('<HHIBBHI', 0x0202, 16, 20, 1, 0, 0, 1) + struct.pack('<I', 0)
    config = struct.pack('<I', 64) + b'\0' * 60
    entry = struct.pack('<HHI', 8, 0, 0) + struct.pack('<HBBI', 8, 0, 0x03, 0)
    thdr = 20 + len(config)
    tchunk = struct.pack('<HHIBBHII', 0x0201, thdr, thdr + 4 + len(entry), 1, 0, 0, 1, thdr + 4) + config + struct.pack('<I', 0) + entry
    name = PKG.encode('utf-16-le').ljust(256, b'\0')
    ph = 288
    pkg_body = ts + ks + spec + tchunk
    pkg = struct.pack('<HHII', 0x0200, ph, ph + len(pkg_body), 0x7f) + name + struct.pack('<IIIII', ph, 1, ph + len(ts), 1, 0) + pkg_body
    return struct.pack('<HHII', 0x0002, 12, 12 + len(gp) + len(pkg), 1) + gp + pkg

def build_icon():
    N = 512; im = Image.new('RGBA', (N, N), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse((8, 8, N - 8, N - 8), fill=(9, 12, 34, 255))
    glow = Image.new('RGBA', (N, N), (0, 0, 0, 0)); g = ImageDraw.Draw(glow)
    g.ellipse((150, 170, 360, 380), fill=(255, 150, 70, 110)); glow = glow.filter(ImageFilter.GaussianBlur(40)); im.alpha_composite(glow)
    for i in range(70):  # planet with shading
        t = i / 70; r = int(92 * (1 - t * 0.55))
        c = (int(140 + 115 * t), int(70 + 120 * t), int(40 + 90 * t), 255)
        cx, cy = 255 - int(26 * t), 275 - int(28 * t)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=c)
    d.arc((120, 230, 390, 320), 190, 350, fill=(255, 220, 170, 200), width=7)
    tr = Image.new('RGBA', (N, N), (0, 0, 0, 0)); t2 = ImageDraw.Draw(tr)
    for k in range(40):  # comet trail
        a = k / 40; x, y = 110 + 250 * a, 430 - 330 * a ** 1.6
        rr = 3 + 9 * a; t2.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(255, 210, 150, int(60 + 180 * a)))
    tr = tr.filter(ImageFilter.GaussianBlur(3)); im.alpha_composite(tr)
    d = ImageDraw.Draw(im); d.ellipse((345, 92, 385, 132), fill=(255, 250, 235, 255))
    mask = Image.new('L', (N, N), 0); ImageDraw.Draw(mask).ellipse((8, 8, N - 8, N - 8), fill=255)
    im.putalpha(Image.composite(im.getchannel('A'), mask, mask))
    im = im.resize((192, 192), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, 'PNG'); return b.getvalue()

# ---------------------------------------------------------------- zip
def build_zip(files):
    out = bytearray(); cd = bytearray()
    for name, data in files:
        nb = name.encode(); crc = zlib.crc32(data) & 0xffffffff
        hdr_len = 30 + len(nb); pad = (-(len(out) + hdr_len)) % 4
        extra = b'\0' * pad
        off = len(out)
        out += struct.pack('<IHHHHHIIIHH', 0x04034b50, 10, 0, 0, 0, 0x21, crc, len(data), len(data), len(nb), len(extra)) + nb + extra + data
        cd += struct.pack('<IHHHHHHIIIHHHHHII', 0x02014b50, 10, 10, 0, 0, 0, 0x21, crc, len(data), len(data), len(nb), 0, 0, 0, 0, 0, off) + nb
    cd_off = len(out)
    eocd = struct.pack('<IHHHHIIH', 0x06054b50, 0, 0, len(files), len(files), len(cd), cd_off, 0)
    return bytes(out), bytes(cd), eocd

# ---------------------------------------------------------------- v2 signing
def sign_v2(entries, cd, eocd):
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa, padding
    import os
    kp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'signing_key.pem')
    if os.path.exists(kp): key = serialization.load_pem_private_key(open(kp, 'rb').read(), None)
    else:
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        open(kp, 'wb').write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    nm = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Perihelion'), x509.NameAttribute(NameOID.ORGANIZATION_NAME, 'Claude')])
    now = datetime.datetime(2026, 1, 1)
    cert = (x509.CertificateBuilder().subject_name(nm).issuer_name(nm).public_key(key.public_key()).serial_number(0x5045524948454c)
            .not_valid_before(now).not_valid_after(now + datetime.timedelta(days=365 * 30)).sign(key, hashes.SHA256()))
    cert_der = cert.public_bytes(serialization.Encoding.DER)
    pub_der = key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    lp = lambda b: struct.pack('<I', len(b)) + b

    def chunks(b):
        return [b[i:i + 1048576] for i in range(0, len(b), 1048576)] or []
    def digest(eocd_for_digest):
        cs = chunks(entries) + chunks(cd) + chunks(eocd_for_digest)
        ds = b''.join(hashlib.sha256(b'\xa5' + struct.pack('<I', len(c)) + c).digest() for c in cs)
        return hashlib.sha256(b'\x5a' + struct.pack('<I', len(cs)) + ds).digest()
    # In the digest, EOCD's CD-offset field points at the signing block start = len(entries)
    e2 = bytearray(eocd); struct.pack_into('<I', e2, 16, len(entries))
    dg = digest(bytes(e2))
    ALG = 0x0103
    signed = lp(lp(struct.pack('<I', ALG) + lp(dg))) + lp(lp(cert_der)) + lp(b'')
    sig = key.sign(signed, padding.PKCS1v15(), hashes.SHA256())
    signer = lp(signed) + lp(lp(struct.pack('<I', ALG) + lp(sig))) + lp(pub_der)
    value = lp(lp(signer))
    pair = struct.pack('<Q', 4 + len(value)) + struct.pack('<I', 0x7109871a) + value
    blk_size = len(pair) + 8 + 16
    block = struct.pack('<Q', blk_size) + pair + struct.pack('<Q', blk_size) + b'APK Sig Block 42'
    e3 = bytearray(eocd); struct.pack_into('<I', e3, 16, len(entries) + len(block))
    return entries + block + cd + bytes(e3)

if __name__ == '__main__':
    html = open(sys.argv[1], 'rb').read()
    files = [('AndroidManifest.xml', build_manifest()), ('classes.dex', build_dex()), ('resources.arsc', build_arsc()),
             ('res/drawable/icon.png', build_icon()), ('assets/index.html', html)]
    apk = sign_v2(*build_zip(files))
    open(sys.argv[2], 'wb').write(apk)
    print('wrote', sys.argv[2], len(apk), 'bytes')
