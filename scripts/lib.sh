#!/usr/bin/env bash
# lib.sh —— 适配层：把「root 命令通道」抽象出来
#
# 默认实现：文件轮询（/data/local/tmp/rcmd -> /data/local/tmp/rout）
# 如果你的提权层用 su 管道，把 R() 换成: R() { /data/local/tmp/su -c "$*"; }
set -u

A() { adb ${SERIAL:+-s "$SERIAL"} "$@"; }

R() {
  local cmd="$*"
  A shell "echo \"$cmd; echo RC=\$?\" > /data/local/tmp/rcmd" >/dev/null
  sleep "${R_WAIT:-4}"
  A shell "cat /data/local/tmp/rout" | tr -d "\r"
}

R_UID() { R "id -u" | tail -1; }

require_root() {
  local u
  u=$(R "id -u" | tr -dc "0-9" | tail -c 2)
  [ "$u" = "0" ] || { echo "[-] root channel not ready (got uid=$u)"; exit 1; }
}
