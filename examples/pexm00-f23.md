# 实战复盘：OPPO K9 5G（PEXM00）· ColorOS 13 F.23

> 本文件记录一次真实成功案例，用于校准期待与排查同类问题。

## 设备基线

| 项 | 值 |
|---|---|
| 机型 | OPPO K9 5G / PEXM00 / OP4E9F |
| SoC | 骁龙 768G（lito / SM7250 家族） |
| 系统 | ColorOS 13 `PEXM00_11.F.23_2230_202306022342`（Android 13） |
| 内核 | `4.19.157-perf+`（2023-05-29 编译） |
| 安全补丁 | 2023-06-05 |
| 初始状态 | `flash.locked=1` / `verifiedbootstate=green` / `vbmeta locked` |

## 关键时间线

| 阶段 | 做了什么 | 结果 |
|---|---|---|
| 1 | 从官方 OTA 提取 `boot.img`，还原 `vmlinux`（124,344 符号） | 为提权层准备偏移 |
| 2 | 移植 CVE-2023-6931 到本 build，重算全部 gadget 并逐条反汇编核对 | 两阶段提权成功 |
| 3 | root 下 dump 11 个分区（ocdt/frp/abl/xbl/…） | 备份完成 |
| 4 | 离线解析 ocdt：项目号 20127（不在白名单） | 定位门禁原因 |
| 5 | 只改 `ocdt+0x10` 两字节（8f b2 -> a3 82，项目号 -> 0x4D5D） | fastboot 从 1 秒变常驻 |
| 6 | `fastboot flashing unlock` + 屏幕确认 | `unlocked: yes` |
| 7 | `fastboot flash ocdt` 刷回原厂 | 触摸恢复，解锁保持 |

## 踩过的坑（按价值排序）

### 1. 系统自动升级导致所有偏移失效

开机后被自动升级到 F.23（内核重新编译），已编译的 exploit 偏移全部错位。
**教训**：先冻结 OTA（`pm suspend com.oplus.ota`），并从**同版本**固件重算偏移。

### 2. 「probe MISS」不代表几何没标定

日志里的 `OOB 2048 probe MISS` 来自一条已知有 bug 的 groups 位图探针（假阴性）；
真正的 cred portid 探针命中率约 25-50%/attempt。**教训**：看是哪条探针在报错。

### 3. `--selinux-permissive` 在移植时最容易漏

`selinux_state` 偏移与零写 gadget 都必须按新 build 重算；用旧值会直接 panic。

### 4. 解锁命令「静默 OKAY」是正常的

ABL 把「资格通过」与「写入解锁状态」拆开了：命令只负责画菜单，
真正的写入发生在菜单确认回调。所以必须有人按一次键。

### 5. 刷回原厂 ocdt 后 fastboot 又进不去了

这是**预期行为**，不是失败：门禁只看资格。解锁状态不受影响。
以后要刷机：用 root 在系统内 dd 改 ocdt（见 README 的「已知限制」）。

## 成功判据（可直接复用）

```
ro.boot.flash.locked        = 0
ro.boot.verifiedbootstate   = orange
ro.boot.vbmeta.device_state = unlocked
fastboot getvar unlocked    = yes
fastboot oem device-info    = Device unlocked: true
ocdt                        = 原厂（20127），触摸正常
```
