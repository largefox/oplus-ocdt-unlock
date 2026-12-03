#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""compat_check.py —— 判断一台欧加高通机型是否落在「ocdt 2 字节改法」的适用面内。

输入：abl.img（必需，来自同版本官方固件）、ocdt.img（可选，root 下 dump）、
      xbl.img（可选）、--ota（当前固件版本号，用于红线判断）。

输出：SUPPORTED / EXPERIMENTAL / UNSUPPORTED / UNKNOWN + 逐条理由。

注意：本工具是**启发式**的，带 confidence。它不会修改任何文件，也不会碰设备。
      UNKNOWN 一律表示「需要按 docs/04 人工反汇编确认」。
"""
import argparse
import json
import struct
import sys

RED_LINE_OTA = ["16.0.3.500", "16.0.3.501", "16.0.3.503"]
OSIG_GEN_PLATFORMS = ["SM8650", "SM8750", "sm8650", "sm8750", "sun", "pineapple"]
LEGACY_PLATFORMS = ["lito", "kona", "lahaina", "yupik", "shima", "cape", "waipio",
                    "kalama", "taro", "holi", "blair", "parrot", "mt6983", "mt6"]
MTK_MARKERS = ["MT6983", "MT6789", "MT6833", "MT6855", "MT6886", "MT6895", "mt6983"]

KNOWN_WHITELIST = [0x4D59, 0x4D5D, 0x4D63, 0x4D65, 0x4D6D, 0x4D6F, 0x4D7B,
                   0x4D7D, 0x4D7F, 0x4D81, 0x4D8F, 0x4D95, 0x4D97, 0x4D9B,
                   0x4985, 0x49A9, 0x49B1, 0x5141, 0x5149, 0x514B, 0x514D,
                   0x515C, 0x5166, 22825, 22877, 23927, 23978, 24211]


def read(p):
    with open(p, "rb") as f:
        return f.read()


def find(d, needle, limit=4):
    out, i = [], d.find(needle)
    while i != -1 and len(out) < limit:
        out.append(i)
        i = d.find(needle, i + 1)
    return out


def check_ota(ota):
    res = []
    if not ota:
        return res
    for bad in RED_LINE_OTA:
        if bad in ota:
            res.append(("UNSUPPORTED", "OTA %s 命中红线（ARB 熔断批次）" % bad))
    if "ColorOS 17" in ota or "16.0.5" in ota:
        res.append(("EXPERIMENTAL", "OTA %s 属于新校验/新入口收紧批次" % ota))
    return res


def check_ocdt(data):
    out = {"present": True, "magic": None, "project": None, "dtsi": None,
           "osig_blocks": [], "size": len(data), "verdict_hints": []}
    if len(data) < 0x20:
        out["verdict_hints"].append(("UNSUPPORTED", "ocdt 太小，不像有效镜像"))
        return out
    out["magic"] = data[:4].decode("latin1")
    if data[:4] != b"TDCO":
        out["verdict_hints"].append(("UNSUPPORTED", "ocdt 魔数不是 TDCO"))
        return out
    KEY = b"geyixue"
    c = data[0x10:0x14]
    p = bytes(((c[i] & 0x0F) << 4 | (c[i] & 0xF0) >> 4) ^ KEY[i % 7] for i in range(4))
    out["project"] = struct.unpack("<I", p)[0]
    out["dtsi"] = struct.unpack("<I", data[0x14:0x18])[0]
    out["osig_blocks"] = [hex(i) for i in range(len(data)) if data.startswith(b"OSIG", i)][:4]
    if out["project"] in KNOWN_WHITELIST:
        out["verdict_hints"].append(("INFO", "本机项目号已在已知白名单内"))
    else:
        out["verdict_hints"].append(("INFO", "本机项目号 0x%X 不在已知白名单 → 需要改" % out["project"]))
    return out


def check_abl(data, label="abl"):
    info = {"label": label, "size": len(data), "format": "unknown",
            "strings": {}, "whitelist_hits": 0, "packed": False,
            "platform": None, "hints": []}
    if data[:4] == b"\x7fELF":
        info["format"] = "ELF32" if data[4] == 1 else "ELF64"
    elif data[:2] == b"MZ":
        info["format"] = "PE"

    keys = ["fastboot_unlock_verify", "TDCO", "geyixue", "OSIG",
            "oplusreserve1", "opporeserve1", "Flashing Unlock is not allowed"]
    for k in keys:
        hits = find(data, k.encode()) + find(data, k.encode("utf-16-le"))
        info["strings"][k] = [hex(h) for h in hits[:3]]

    total = sum(len(v) for v in info["strings"].values())
    if total == 0:
        info["packed"] = True
        info["hints"].append(("WARN", "镜像里找不到任何已知字符串 → 可能被压缩/封装，需先解包再反汇编"))

    hits = 0
    for v in KNOWN_WHITELIST:
        if find(data, struct.pack("<I", v), 1):
            hits += 1
    info["whitelist_hits"] = hits

    for p in OSIG_GEN_PLATFORMS:
        if find(data, p.encode(), 1):
            info["platform"] = p
            info["hints"].append(("EXPERIMENTAL", "命中新平台标记 %s（可能存在 OSIG 验签）" % p))
            break
    if info["platform"] is None:
        for p in LEGACY_PLATFORMS:
            if find(data, p.encode(), 1):
                info["platform"] = p
                info["hints"].append(("INFO", "命中平台标记 %s" % p))
                break

    for m in MTK_MARKERS:
        if find(data, m.encode(), 1):
            info["hints"].append(("UNSUPPORTED", "命中联发科标记 %s —— 本方法不适用" % m))
            break

    if not info["packed"]:
        if info["strings"].get("OSIG"):
            info["hints"].append(("WARN", "ABL 内出现 OSIG 字样 —— 可能读取/校验 OSIG 块，需人工确认"))
        if info["strings"].get("geyixue") or info["strings"].get("TDCO"):
            info["hints"].append(("INFO", "ABL 内出现 TDCO/geyixue —— 说明有 ocdt 解析逻辑（好迹象）"))
        if info["whitelist_hits"] >= 3:
            info["hints"].append(("INFO", "命中 %d 个已知白名单值 —— 很可能存在白名单表" % info["whitelist_hits"]))
    return info


def verdict(ota_hints, abl_info, ocdt_info, xbl_info=None):
    reasons = []
    level = "UNKNOWN"

    for lvl, msg in ota_hints:
        if lvl == "UNSUPPORTED":
            return "UNSUPPORTED", [m for _, m in ota_hints]
        if lvl == "EXPERIMENTAL":
            level = "EXPERIMENTAL"
            reasons.append(msg)

    # ocdt 解析逻辑实际在 XBL 里；XBL 的证据往往比 ABL 更直接
    if xbl_info:
        xb = xbl_info["strings"]
        has_parser = bool(xb.get("geyixue") or xb.get("TDCO"))
        has_osig = bool(xb.get("OSIG"))
        if has_osig:
            level = "EXPERIMENTAL"
            reasons.append("XBL 内出现 OSIG 字样 → 可能对 ocdt 的 OSIG 块做校验，需人工确认")
        if has_parser and not has_osig:
            return "SUPPORTED", reasons + [
                "XBL 内含 geyixue/TDCO（ocdt 解析器存在）且未见 OSIG 标记 → 传统白名单门禁",
                "ABL 侧仍需按 docs/04 人工确认白名单表与 ResetSystem 分支",
            ]

    for _, msg in abl_info.get("hints", []):
        if "联发科" in msg:
            return "UNSUPPORTED", reasons + [msg]

    hard = [m for lvl, m in abl_info.get("hints", []) if lvl == "EXPERIMENTAL"]
    if hard:
        level = "EXPERIMENTAL"
        reasons.extend(hard)

    has_ocdt_parse = bool(abl_info["strings"].get("TDCO") or abl_info["strings"].get("geyixue"))
    has_whitelist = abl_info["whitelist_hits"] >= 3

    if abl_info["packed"]:
        reasons.append("ABL 需要先解包（未识别到字符串）→ 结论只能是 UNKNOWN，请按 docs/04 人工确认")
        return level if level != "UNKNOWN" else "UNKNOWN", reasons

    if has_ocdt_parse and has_whitelist and not hard:
        return "SUPPORTED", reasons + ["ABL 有 ocdt 解析 + 白名单证据，且未见 OSIG 验签标记"]

    reasons.append("证据不足（缺少 TDCO/geyixue 或白名单痕迹）→ 需人工反汇编")
    return "UNKNOWN", reasons


def main():
    ap = argparse.ArgumentParser(description="OPPO/OnePlus ocdt-unlock compatibility check")
    ap.add_argument("--abl", required=True)
    ap.add_argument("--ocdt")
    ap.add_argument("--xbl")
    ap.add_argument("--ota", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    abl = check_abl(read(a.abl), "abl")
    oc = check_ocdt(read(a.ocdt)) if a.ocdt else None
    xbl = check_abl(read(a.xbl), "xbl") if a.xbl else None
    ota_hints = check_ota(a.ota)

    lvl, reasons = verdict(ota_hints, abl, oc, xbl)

    if a.json:
        print(json.dumps({"verdict": lvl, "reasons": reasons, "abl": abl,
                          "xbl": xbl, "ocdt": oc}, ensure_ascii=False, indent=2))
        return

    print("=" * 66)
    print("ocdt-unlock compatibility check")
    print("=" * 66)
    if a.ota:
        print("OTA        : %s" % a.ota)
    print("ABL        : %s  size=%d  bytes" % (a.abl, abl["size"]))
    print("  format   : %s" % abl["format"])
    print("  platform : %s" % (abl["platform"] or "unknown"))
    print("  strings  : " + ", ".join("%s=%s" % (k, v[0] if v else "-") for k, v in abl["strings"].items()))
    print("  whitelist hits: %d" % abl["whitelist_hits"])
    if xbl:
        print("XBL        : format=%s platform=%s strings=%s" % (
            xbl["format"], xbl["platform"] or "unknown",
            sum(len(v) for v in xbl["strings"].values())))
    if oc:
        print("OCDT       : magic=%s project=%d (0x%X) dtsi=%d osig=%s" % (
            oc["magic"], oc["project"], oc["project"], oc["dtsi"], oc["osig_blocks"] or "-"))
    print("-" * 66)
    print("VERDICT    : %s" % lvl)
    for r in reasons:
        print("  - %s" % r)
    print("-" * 66)
    print("提醒：本工具是启发式。SUPPORTED 也建议按 docs/04 人工复核一次。")


if __name__ == "__main__":
    main()
