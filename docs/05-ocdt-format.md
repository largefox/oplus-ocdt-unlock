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
