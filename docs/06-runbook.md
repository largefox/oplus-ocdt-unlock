# 06 · 实操 Runbook

> 每步都有判据与失败现象。判据不满足就停下，不要为了进度硬上。

## 阶段 0：准备（零风险）

1. `adb shell getprop ro.build.version.ota` 记录当前固件版本；
2. 下载与之**同版本**的官方 OTA 全量包；
3. 跑 `docs/04` 的 ABL 静态自检，确认 `verdict: SUPPORTED`；
4. 记下目标白名单值（默认 0x4D5D），确认不在 token 例外集。

## 阶段 1：提权（一次性）

```bash
# 按你的链执行；本项目只约定跑完后有 uid=0 命令通道
echo id > /data/local/tmp/rcmd; sleep 2; cat /data/local/tmp/rout
```

判据：`Uid: 0 0 0 0`；可选 `getenforce` = Permissive。
失败现象：进程消失且 uptime 归零 = 内核 panic。

## 阶段 2：备份（不可跳过）

```bash
bash tools/dump_partitions.sh
```

至少：`ocdt abl xbl xbl_config vbmeta frp devinfo oplus_sec oplusreserve1 persist misc`。

判据：`ocdt` = 131072 B；全部能 pull 到上位机并核对 sha256。

## 阶段 3：生成并写入补丁 ocdt

```bash
python3 tools/ocdt_projnum.py patch ocdt_orig.img ocdt_patched.img 0x4D5D 20127
bash scripts/02_patch_ocdt.sh ocdt_patched.img
```

脚本会：校验镜像 → dd 写入 → 回读 → decode 确认。
判据：回读得到 `project=19805 (0x4D5D)`、`dtsi=0x4E9F`。

## 阶段 4：解锁

```bash
bash scripts/03_fastboot_unlock.sh
```

流程：reboot bootloader → 等 fastboot（应常驻）→ `flashing unlock` → **屏幕音量键选 UNLOCK + 电源确认** → 校验。

判据：

```
fastboot getvar unlocked   -> unlocked: yes
fastboot oem device-info   -> Device unlocked: true
Android 侧: ro.boot.flash.locked=0 / verifiedbootstate=orange
```

失败现象：

| 现象 | 含义 |
|---|---|
| fastboot 仍 1 秒消失 | 补丁没生效（写错分区/密文错）→ 回读 decode |
| 命令回 OKAY 但无菜单 | 没走 UI 分支；重试并盯屏幕（菜单是异步的） |
| 菜单出现但按键无效 | 用音量键移动到 UNLOCK 行再按电源 |

## 阶段 5：回滚 ocdt（恢复触摸）

```bash
bash scripts/04_restore_ocdt.sh ocdt_orig.img
```

判据：重启后触摸正常、`ro.boot.flash.locked` 仍为 0。
注意：回滚后 fastboot 门禁恢复（1 秒自杀），这是预期行为。

## 阶段 6（可选）：Magisk

```bash
# 同版本 OTA 取 boot.img -> Magisk 打补丁 -> 用阶段 3 临时恢复 fastboot -> 刷入
fastboot flash boot magisk_patched.img
fastboot reboot
```

然后立刻用 Magisk 的 root 把原厂 ocdt dd 回去，恢复触摸。

## 回滚总表

| 出问题的阶段 | 回滚动作 | 后果 |
|---|---|---|
| 写 ocdt 后开不了机 | EDL 刷回 ocdt_orig.img；无 EDL 则需 fastboot | 可能暂时失联 |
| 解锁后触摸失灵 | `fastboot flash ocdt ocdt_orig.img` | 触摸恢复，解锁保持 |
| 刷 Magisk 后不开机 | `fastboot flash boot boot_orig.img` | 恢复原系统 |
