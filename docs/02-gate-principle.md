# 02 · ABL 门禁原理

## 1. 现象

执行 `adb reboot bootloader` 后，fastboot 界面约 1 秒后自动重启回 Android；
在这 1 秒内 `fastboot devices` 通常也来不及枚举。

## 2. 机制（以 PEXM00 F.23 实测为例）

```
fastboot app 入口 0x23114
  0x2314c  bl 0x5c038            ; FastbootUnlockVerify：读 oplusreserve1 的解锁数据块并校验
  0x23154  bl 0x11660            ; 项目号白名单判定（读 SMEM_PROJECT_INFO+4）
  0x23188  mov w0,#0x3e          ; 失败：ResetSystem 目标
  0x2318c  bl 0x2a798            ; ResetSystem()  ← 「1 秒自杀」的根
```

两个「资格」来源：

| 来源 | 位置 | 能否离线伪造 |
|---|---|---|
| 解锁数据块 | `oplusreserve1`（老平台 `opporeserve1`）固定块 | ❌ 高熵加密 + 块号边界检查 |
| 项目号白名单 | `ocdt+0x10` → XBL 解混淆 → SMEM+4 | ✅ 只要改写分区 |

## 3. ocdt 为什么可改

XBL 侧流程（实测地址）：

```
0x14834fc8  读 ocdt 前 0x1000，校验 TDCO 魔数，按头部 off/len 用 geyixue 解密
0x14835154  memcpy(SMEM_PROJECT_INFO+4, ocdt+0x10, 0x34)
0x1483517c  smem_alloc(0x87, 0x64) 后发布
```

**整条路径没有 RSA / OSIG / 哈希校验**。（对比：ABL 由 XBL 用 `xbl_config` 内的表认证，改 abl 必砖。）

## 4. 解锁指令为什么不生效

`flashing unlock` 与 `oem unlock` 共用同一个 handler，它做三件事：

```
1. 已解锁？→ 打印提示并返回
2. 复合 build/secure 检查（0x4D5D 这类白名单值直接通过）
3. token 门：仅对少数项目号（实测 {0x5149, 0x4D8F}）要求 unlock token —— 选对项目号即可绕过
4. 画确认菜单（异步），随后直接回 OKAY
```

**真正的写入发生在菜单确认回调里**（调用 SetUnlockState）：所以会出现「命令静默 OKAY、状态没变」，
直到有人在屏幕上用音量键选 UNLOCK 并按电源。

## 5. 白名单与选值

白名单是 ABL 内的静态表。实测 PEXM00 F.23 与 C.12 逐字节相同：

```
0x4D59 0x4D5D 0x4D63 0x4D65 0x4D6D 0x4D6F 0x4D7B 0x4D7D 0x4D7F 0x4D81
0x4D8F 0x4D95 0x4D97 0x4D9B 0x4985 0x49A9 0x49B1 0x5141 0x5149 0x514B
0x514D 0x515C 0x5166 0xFFFFFFFF
```

选值原则：**命中白名单**，且**避开 token 例外集**（0x4D8F / 0x5149 等）。本项目默认 0x4D5D。
