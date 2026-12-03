#!/usr/bin/env bash
# 04_restore_ocdt.sh —— 刷回原厂 ocdt，恢复触摸/机型识别（解锁状态保持不变）
set -euo pipefail
IMG="${1:?usage: 04_restore_ocdt.sh <ocdt_orig.img>}"
[ -f "$IMG" ] || { echo "[-] not found: $IMG"; exit 1; }

FB=$(fastboot devices 2>/dev/null | awk '{print $1}' | head -1)
[ -n "$FB" ] || { echo "[-] no fastboot device (先 reboot bootloader)"; exit 1; }

echo "[*] flash ocdt <- $IMG"
fastboot -s "$FB" flash ocdt "$IMG"
echo "[*] reboot"
fastboot -s "$FB" reboot

echo "[+] done. 开机后请确认：触摸正常、ro.boot.flash.locked 仍为 0"
