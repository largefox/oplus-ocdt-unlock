#!/system/bin/sh
# dump_partitions.sh —— root 下备份关键分区
# 用法: sh dump_partitions.sh [输出目录]
set -u
OUT="${1:-/sdcard/ocdt-unlock-backup}"
mkdir -p "$OUT" || exit 1
for part in ocdt abl xbl xbl_config vbmeta frp devinfo oplus_sec oplusreserve1 persist misc; do
  src="/dev/block/by-name/$part"
  [ -e "$src" ] || { echo "skip (not found): $part"; continue; }
  echo "dumping $part ..."
  dd if="$src" of="$OUT/$part.img" bs=4096 2>/dev/null
  chmod 666 "$OUT/$part.img" 2>/dev/null
done
sync
echo "--- result ---"
ls -l "$OUT"
sha256sum "$OUT"/*.img 2>/dev/null
echo "DUMP_DONE"
