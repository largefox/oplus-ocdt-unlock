#!/usr/bin/env bash
# 02_patch_ocdt.sh —— 把补丁后的 ocdt 写入设备并回读校验（需要已经拿到 root 命令通道）
#
# 用法:  bash scripts/02_patch_ocdt.sh <ocdt_patched.img> [分区名]
# 依赖:   scripts/lib.sh 里的 R() 函数（root 命令通道）
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=lib.sh
. "$HERE/lib.sh"

IMG="${1:?usage: 02_patch_ocdt.sh <ocdt_patched.img> [part]}"
PART="${2:-ocdt}"

[ -f "$IMG" ] || { echo "[-] not found: $IMG"; exit 1; }
SZ=$(stat -f%z "$IMG" 2>/dev/null || stat -c%s "$IMG")
[ "$SZ" = "131072" ] || { echo "[-] size is $SZ, expected 131072 (0x20000)"; exit 1; }

echo "[*] local decode:"
python3 "$HERE/../tools/ocdt_projnum.py" decode "$IMG"

REMOTE=/data/local/tmp/ocdt_patch.img
echo "[*] push -> $REMOTE"
A push "$IMG" "$REMOTE" >/dev/null

echo "[*] write /dev/block/by-name/$PART"
R "dd if=$REMOTE of=/dev/block/by-name/$PART bs=4096 conv=fsync && sync && sha256sum /dev/block/by-name/$PART"

echo "[*] readback + decode"
R "dd if=/dev/block/by-name/$PART of=/data/local/tmp/ocdt_after.img bs=4096 && chmod 666 /data/local/tmp/ocdt_after.img"
A pull /data/local/tmp/ocdt_after.img /tmp/ocdt_after.img >/dev/null
python3 "$HERE/../tools/ocdt_projnum.py" decode /tmp/ocdt_after.img

echo "[+] done. 下一步：bash scripts/03_fastboot_unlock.sh"
