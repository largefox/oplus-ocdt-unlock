#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ocdt 项目号 编解码 / 校验 / 打补丁（欧加机型 Bootloader 解锁用）。

只改 0x10 起的 4 字节项目号（geyixue 混淆），DtsiNo 保持不变。
"""
import argparse
import hashlib
import struct
import sys

KEY = b"geyixue"
MAGIC = b"TDCO"
PROJ_OFF = 0x10
DTSI_OFF = 0x14
ENC_LEN = 4
DEF_SIZE = 0x20000


def swapnib(x):
    return ((x & 0x0F) << 4) | ((x & 0xF0) >> 4)


def encode_proj(proj):
    p = struct.pack("<I", proj)
    return bytes(swapnib(p[i] ^ KEY[i % len(KEY)]) for i in range(ENC_LEN))


def decode_proj(c):
    p = bytes(swapnib(c[i]) ^ KEY[i % len(KEY)] for i in range(ENC_LEN))
    return struct.unpack("<I", p)[0]


def load(path):
    with open(path, "rb") as f:
        return bytearray(f.read())


def check_magic(data):
    if bytes(data[0:4]) != MAGIC:
        raise SystemExit("bad magic at 0x00: %r (expected TDCO)" % bytes(data[0:4]))


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def info(data):
    check_magic(data)
    off, ln = struct.unpack("<II", data[8:16])
    proj = decode_proj(bytes(data[PROJ_OFF:PROJ_OFF + ENC_LEN]))
    dtsi = struct.unpack("<I", data[DTSI_OFF:DTSI_OFF + 4])[0]
    return dict(size=len(data), enc_off=off, enc_len=ln, project=proj, dtsi=dtsi,
                cipher=bytes(data[PROJ_OFF:PROJ_OFF + ENC_LEN]).hex(" "))


def cmd_decode(a):
    d = load(a.image)
    i = info(d)
    print("file      : %s" % a.image)
    print("size      : %d (0x%X)" % (i["size"], i["size"]))
    print("magic     : TDCO ok")
    print("enc block : off=0x%X len=%d" % (i["enc_off"], i["enc_len"]))
    print("cipher    : %s" % i["cipher"])
    print("project   : %d (0x%X)" % (i["project"], i["project"]))
    print("dtsi      : %d (0x%X)" % (i["dtsi"], i["dtsi"]))
    print("sha256    : %s" % sha(a.image))


def cmd_encode(a):
    proj = int(a.value, 0)
    print("project 0x%X -> %s" % (proj, encode_proj(proj).hex(" ")))


def cmd_patch(a):
    src = load(a.src)
    info_before = info(src)
    if len(src) != DEF_SIZE:
        print("WARN: size %d != %d" % (len(src), DEF_SIZE))
    proj = int(a.project, 0)
    if a.expect_dtsi is not None and info_before["dtsi"] != a.expect_dtsi:
        raise SystemExit("DtsiNo mismatch: got %d, expected %d" % (info_before["dtsi"], a.expect_dtsi))
    new_c = encode_proj(proj)
    dst = bytearray(src)
    dst[PROJ_OFF:PROJ_OFF + ENC_LEN] = new_c
    with open(a.dst, "wb") as f:
        f.write(dst)
    print("patched: %s -> %s" % (a.src, a.dst))
    print("  project %d -> %d (0x%X)" % (info_before["project"], proj, proj))
    print("  cipher  %s -> %s" % (info_before["cipher"], new_c.hex(" ")))
    print("  dtsi    %d (unchanged)" % info_before["dtsi"])
    print("  sha256  %s" % sha(a.dst))


def cmd_verify(a):
    i = info(load(a.image))
    proj = int(a.project, 0)
    ok = i["project"] == proj
    if a.expect_dtsi is not None:
        ok = ok and i["dtsi"] == a.expect_dtsi
    print("project=%d (0x%X) dtsi=%d  -> %s" % (i["project"], i["project"], i["dtsi"], "OK" if ok else "MISMATCH"))
    sys.exit(0 if ok else 1)


def cmd_selftest(_a):
    cases = [(0x4E9F, "8f b2 97 96"), (0x4D5D, "a3 82 97 96")]
    for proj, want in cases:
        got = encode_proj(proj).hex(" ")
        assert got == want, "encode(0x%X) = %s, want %s" % (proj, got, want)
        back = decode_proj(bytes.fromhex(want.replace(" ", "")))
        assert back == proj, "decode mismatch"
        print("ok: 0x%X <-> %s" % (proj, got))
    print("selftest passed")


def main():
    ap = argparse.ArgumentParser(description="ocdt project-number codec / patcher")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("decode");  p.add_argument("image"); p.set_defaults(fn=cmd_decode)
    p = sub.add_parser("encode");  p.add_argument("value"); p.set_defaults(fn=cmd_encode)
    p = sub.add_parser("patch")
    p.add_argument("src"); p.add_argument("dst"); p.add_argument("project")
    p.add_argument("--expect-dtsi", type=lambda s: int(s, 0), default=None)
    p.set_defaults(fn=cmd_patch)
    p = sub.add_parser("verify")
    p.add_argument("image"); p.add_argument("project")
    p.add_argument("--expect-dtsi", type=lambda s: int(s, 0), default=None)
    p.set_defaults(fn=cmd_verify)
    p = sub.add_parser("selftest"); p.set_defaults(fn=cmd_selftest)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
