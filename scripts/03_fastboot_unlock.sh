#!/usr/bin/env bash
# 03_fastboot_unlock.sh —— 进 fastboot 并解锁（需要屏幕上人工按键确认）
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=lib.sh
. "$HERE/lib.sh"

echo "[*] reboot to bootloader"
A reboot bootloader || true

echo "[*] waiting for fastboot ..."
FB=""
for _ in $(seq 1 30); do
  FB=$(fastboot devices 2>/dev/null | awk '{print $1}' | head -1)
  [ -n "$FB" ] && break
  sleep 2
done
[ -n "$FB" ] || { echo "[-] fastboot 没出现 —— ocdt 补丁是否生效？"; exit 1; }
echo "[+] fastboot: $FB"

echo "[*] current state:"
fastboot -s "$FB" getvar unlocked 2>&1 | head -2 || true

echo "[*] sending flashing unlock —— 请立刻看手机屏幕"
echo "    出现 UNLOCK / DO NOT UNLOCK 时：音量键选 UNLOCK，电源键确认"
fastboot -s "$FB" flashing unlock || true

echo "[*] 等待你按键确认（最多 60 秒）..."
for _ in $(seq 1 30); do
  sleep 2
  ST=$(fastboot -s "$FB" getvar unlocked 2>&1 | grep -o "unlocked: .*" || true)
  echo "    $ST"
  case "$ST" in *yes*) echo "[+] UNLOCKED"; break;; esac
done

echo "[*] final:"
fastboot -s "$FB" oem device-info 2>&1 | head -6 || true
echo "[!] 下一步：bash scripts/04_restore_ocdt.sh <ocdt_orig.img>"
