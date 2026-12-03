#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ABL 静态扫描（启发式，只读，不修改镜像）。

在碰设备前，粗略判断 abl/xbl 里是否存在「项目号白名单 -> 放行 fastboot」这条路径。

说明：
  * 欧加 ABL 常见为 ELF32/ARM 或 PE，字符串可能是 ASCII / UTF-16LE，�定属某白名单可能是
    位图而不是 u32 数组；因此本工具给出的是**候选**与 confidence，
    最终结论必须按 docs/04 用 objdump 人工确认。
  * 若什么都没扫到，先确认镜像是否需要先解包/解压（有的 ABL 是压缩或封装过的）。
"""
import argparse
import struct
import sys

KNOWN = [0x4D59, 0x4D5D, 0x4D63, 0x4D65, 0x4D6D, 0x4D6F, 0x4D7B, 0x4D7D,
         0x4D7F, 0x4D81, 0x4D8F, 0x4D95, 0x4D97, 0x4D9B,
         0x4985, 0x49A9, 0x49B1, 0x5141, 0x5149, 0x514B, 0x514D, 0x515C, 0x5166]

KEYS = ["fastboot_unlock_verify", "Flashing Unlock is not allowed",
        "UNLOCK THE BOOTLOADER", "DO NOT UNLOCK THE BOOTLOADER",
        "Device unlocked", "ocdt", "oplusreserve1", "opporeserve1"]


def read(p):
    with open(p, "rb") as f:
        return f.read()


def find_all(d, needle):
    out, i = [], d.find(needle)
    while i != -1 and len(out) < 8:
        out.append(i)
        i = d.find(needle, i + 1)
    return out


def describe(d):
    if d[:4] == b"\x7fELF":
        cls = "ELF64" if d[4] == 2 else "ELF32"
        return cls + " (ARM/ARM64 bootloader image)"
    if d[:2] == b"MZ":
        return "PE (UEFI application)"
    return "unknown container"


def scan_strings(d):
    print("-- key strings (ascii / utf-16le) --")
    found = 0
    for k in KEYS:
        a = find_all(d, k.encode("ascii"))
        u = find_all(d, k.encode("utf-16-le"))
        if a or u:
            found += 1
        print("  %-32s ascii=%-18s utf16=%s" % (
            k,
            ("0x%X" % a[0]) if a else "-",
            ("0x%X" % u[0]) if u else "-"))
    return found


def scan_whitelist(d):
    print("-- known whitelist values as u32 --")
    hits = 0
    for v in KNOWN:
        a = find_all(d, struct.pack("<I", v))
        if a:
            hits += 1
            print("  0x%04X  u32=0x%X" % (v, a[0]))
    if hits == 0:
        print("  (none)")
    return hits


def main():
    ap = argparse.ArgumentParser(description="ABL static scanner (read-only)")
    ap.add_argument("--abl", help="abl.img path")
    ap.add_argument("--xbl", help="xbl.img path (optional)")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--find-whitelist", action="store_true")
    ap.add_argument("--strings", action="store_true")
    a = ap.parse_args()

    targets = [p for p in (a.abl, a.xbl) if p]
    if not targets:
        ap.print_help()
        return

    for path in targets:
        d = read(path)
        print("=" * 66)
        print("file   : %s" % path)
        print("size   : %d" % len(d))
        print("format : %s" % describe(d))
        print("=" * 66)

        s_hits = scan_strings(d) if (a.strings or a.report) else 0
        w_hits = scan_whitelist(d) if (a.find_whitelist or a.report) else 0

        if a.report:
            print()
            print("confidence: %s" % ("MEDIUM" if (s_hits or w_hits) else "LOW"))
            print("next steps (manual, see docs/04):")
            print("  1) objdump 反汇编，找 fastboot app 入口里连续两次校验 + ResetSystem(0x3e)")
            print("  2) 定位白名单比较函数，确认比较对象是 SMEM_PROJECT_INFO+4")
            print("  3) 在 XBL 侧确认 ocdt 解析没有 RSA/OSIG 校验")
            if not (s_hits or w_hits):
                print()
                print("NOTE: 什么都没扫到 —— 该镜像可能需要先解包/解压，")
                print("      或字符串/白名单是位图形式，请直接人工反汇编。")


if __name__ == "__main__":
    main()
