# 05 · ocdt 结构与 geyixue 编解码

## 1. 分区形态

| 项 | 值 |
|---|---|
| 大小 | 128 KiB（0x20000） |
| 头部魔数 | `TDCO`（ASCII，即 OCDT 反写） |
| 加密块 | `offset=0x10, len=4` |

```
offset  size  field
0x00    4     magic TDCO
0x04    4     version (=1)
0x08    4     encrypt offset (=0x10)
0x0C    4     encrypt length (=4)
0x10    4     project number (geyixue, 小端明文再混淆)
0x14    4     DtsiNo (明文, 小端)   ← 决定 DTBO / 触摸固件
0x18..  其余：token / entry data / OSIG(0x1000,0x2000) / 签名(0x1100,0x2100)
```

> 关键：加密块只有 4 字节，所以替换项目号不会波及 `0x14` 的 DtsiNo。

## 2. geyixue 编解码

```
encode: c[i] = swapnib(p[i] ^ key[i % 7])
decode: p[i] = swapnib(c[i]) ^ key[i % 7]

swapnib(x) = ((x & 0x0F) << 4) | ((x & 0xF0) >> 4)
key = g e y i x u e  (7 字节 ASCII)
```

### 实测校验（PEXM00 原厂）

```
项目号 20127 = 0x00004E9F，明文小端: 9f 4e 00 00

  i=0: 9f ^ 67 = f8 -> 8f
  i=1: 4e ^ 65 = 2b -> b2
  i=2: 00 ^ 79 = 79 -> 97
  i=3: 00 ^ 69 = 69 -> 96

密文 = 8f b2 97 96     （与设备 dump 逐字节一致）
```

### 目标值 0x4D5D = 19805

```
明文: 5d 4d 00 00
  i=0: 5d ^ 67 = 3a -> a3
  i=1: 4d ^ 65 = 28 -> 82
  i=2: 97   i=3: 96
密文 = a3 82 97 96     （实际只变前 2 字节）
```

## 3. 工具

```bash
python3 tools/ocdt_projnum.py decode  ocdt.img
python3 tools/ocdt_projnum.py encode  0x4D5D
python3 tools/ocdt_projnum.py patch   ocdt.img out.img 0x4D5D
python3 tools/ocdt_projnum.py verify  out.img 0x4D5D 20127
python3 tools/ocdt_projnum.py selftest
```

## 4. 安全约束

- 只允许改 `0x10..0x13`，工具拒绝其它偏移；
- 输出镜像必须仍是 131072 字节；
- `DtsiNo` 默认校验必须与备份一致；
- 写入前后各算 sha256 并回读校验（见 `scripts/02_patch_ocdt.sh`）。

---

## 5. ocdt 里的两个「杠杆」，不要混用

同一个 ocdt 文件里存在**两组互不相同的字段**，对应两种完全不同的改法：

| | **杠杆 A：项目号**（本仓库采用） | **杠杆 B：Device State Flags + 签名** |
|---|---|---|
| 偏移 | `0x10`（geyixue 密文，4 字节） | `0x1060 / 0x1064 / 0x1068`（u16）+ `0x1100` 起 256B 签名 |
| 改动 | 项目号 → 白名单值（如 0x4D5D） | Flags `0x528B` → `0x594D`（ASCII `MY`），并**清零签名** |
| 目的 | **绕过 fastboot 门禁**，让未解锁机器能进 fastboot | **让设备表现为「已解锁」**，且不掉触摸 |
| 前置 | 只需临时 root | **必须先刷解锁版 ABL**（`unlock_abl.img` 到 A/B 双槽）+ 已有 root |
| 签名 | **完全不动**（ABL 根本不读 OSIG） | 必须清零（因为改的是需要验签的字段） |
| 适用 | 未解锁、但 ABL 只读前 0x1000 的老平台 | 已解锁/已刷解锁 ABL、想「永久 fastboot 不掉触摸」 |
| 风险 | 低（ABL 不验签，可回滚） | **高**：动 ABL 本身有硬砖风险；且不刷解锁 ABL 只改 Flags 会签名失败开不了机 |

### 为什么不能把两者混着用

- **我们的杠杆 A 不动签名**，所以不需要解锁 ABL，也不会触发签名校验；
- **杠杆 B 必须清零签名**，只有在「解锁 ABL 不校验签名」的前提下才成立；
  对原厂锁定的 ABL 这么做，abort 在启动早期 → 不开机。

### 组合场景（可选，非必需）

如果你已经解锁、并且已经刷了解锁版 ABL，那么杠杆 B 可以让你**永久保留 fastboot 且触摸正常**；
而本仓库的杠杆 A 是「从锁定到解锁」的那一步。两者是先后关系，不是替代关系。


### 补充：三种改法各自的前置条件（易混淆）

| 改法 | 改什么 | 要不要解锁 ABL | 原因 |
|---|---|---|---|
| **A 只改项目号**（本仓库） | `0x10` 4 字节密文 | **不要** | ABL 只读前 0x1000 解项目号，不读签名段 |
| **A′ 整段 graft 前 32 字节**（社区常见） | `0x00..0x1F` 全部（魔数/版本/偏移/项目号/DtsiNo） | **不要** | 同样不碰签名；XDA 原文明确写它就是为了**替代**「刷改过的 ABL」 |
| **B 改 Flags + 清零签名** | `0x1060/64/68` + `0x1100` 签名 | **要** | 清零签名会破坏验签，只有「解锁 ABL 跳过验签」才开机 |

> 实证：本仓库在 **BL 仍锁定、ABL 为原厂** 的 K9 上只改 `0x10` 就拿到了 fastboot 常驻，
> 说明 A/A′ 都不依赖解锁 ABL。

> 反例边界：若机型属 SM8650+ 且 ABL **真的校验 OSIG**，那么 A/A′ 也无效——
> 这时的障碍不是「需要解锁 ABL」，而是「需要重签 OSIG」，本地无法做到。

