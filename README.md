# oplus-ocdt-unlock

> 纯软件、免 9008 的高通欧加（OPPO / 一加 / realme）机型 Bootloader 解锁框架。
> 核心手法：临时 root → 对**未验签**的 `ocdt` 分区做 **2 字节白盒补丁** → 绕开 ABL 的 fastboot 门禁 →
> `fastboot flashing unlock` → 立刻刷回原厂 `ocdt`，保留解锁状态并恢复触摸/设备树配置。

---

## ✨ 项目特点（为什么用这个而不是社区脚本）

### 1. 只动 2 个字节，且动的是「不验签」的字段

```
ocdt+0x10 项目号：8f b2 -> a3 82   （其余 131070 字节一字不动）
```

不碰 `abl` / `xbl` / `vbmeta` / 签名段。
社区常见做法是「整段 graft 别的机型前 32 字节」或「改 Device State Flags 并清零签名」，
前者会连 `DtsiNo` 一起换掉（机型/触摸跟着变），后者**必须先刷解锁版 ABL**——而刷 ABL 才是真正的高风险动作。

### 2. 免 9008、免拆机、免解锁 ABL

整条链只需要**一次临时 root**（任何 LPE，见 [docs/03](docs/03-lpe-interface.md)）。
对 2025 年后普遍被 ARB 熔断、9008 已不可用的老机型，这是少数仍然可行的路径。

### 3. 可无损回滚：解锁拿到，触摸也保住

```
改 ocdt → fastboot 常驻 → flashing unlock → fastboot flash ocdt 原厂镜像
```

因为**解锁状态不在 ocdt 里**，刷回原厂后 `ro.boot.flash.locked` 仍为 0，触摸/机型识别全部恢复。
这是本项目与「永久保留 grafted ocdt、忍受触摸失灵」方案最大的区别。

### 4. 全离线自检，先判定再动手

| 工具 | 作用 |
|---|---|
| `tools/compat_check.py` | 三档判定（SUPPORTED / EXPERIMENTAL / UNSUPPORTED）+ 逐条理由 |
| `tools/abl_scan.py` | ABL 启发式扫描：门禁入口 / 白名单 / ocdt 解析痕迹 |
| `tools/ocdt_projnum.py` | ocdt 解码 / patch / 自检（含实测用例） |

全部只读，不碰设备，先把「这台机器能不能做」判定清楚。

### 5. 提权层与业务层解耦

本项目不绑定任何具体 CVE。只要满足两个能力——`uid=0`、能读写块设备——任何 LPE 都能接进来；
`scripts/lib.sh` 里一个 `R()` 函数就是适配点。

### 6. 每一步都有判据、失败现象与回滚

[docs/06-runbook.md](docs/06-runbook.md) 里每个阶段都写了：怎么算成功、失败是什么样、怎么退回去。
特别是「fastboot 仍 1 秒自杀」「触摸失灵」「命令静默 OKAY」这三个最容易误判的现象，都给了明确解释。

### 7. 有真实成功案例，不是纸面方案

[examples/pexm00-f23.md](examples/pexm00-f23.md) 记录了 OPPO K9（PEXM00 / ColorOS 13 F.23）的完整过程：
从内核提权、分区备份、改 2 字节、解锁、到刷回原厂修触摸，含 5 个踩过的坑与最终判据。

---

## 它解决什么问题

欧加高通机型进 fastboot 时会遇到「1 秒自动重启回系统」。这不是 bug，是 ABL 的资格门禁：

```
ABL 启动 fastboot
  └─ FastbootUnlockVerify()
       ├─ ① 读 oplusreserve1 里的解锁数据块（逐机绑定、高熵加密，离线无法伪造）
       ├─ ② 读 ocdt 前 0x1000 → geyixue 解混淆 → 取项目号 → 查 ABL 内置白名单
       └─ 两者皆不满足 → ResetSystem() → fastboot 存活约 1 秒
```

而 `ocdt` 的特殊之处在于：**ABL 对它不做签名/哈希校验**（不同于 `abl` / `xbl` / `vbmeta`），
且**解锁状态并不存放在 ocdt 里**。于是只要拿到块设备写权限，就能：

```
改 ocdt 项目号（命中白名单） → fastboot 常驻 → flashing unlock → 刷回原厂 ocdt
```

既完成解锁，又恢复原厂的触摸固件与设备树选择。

---

## 仓库结构

```
oplus-ocdt-unlock/
├── README.md
├── docs/
│   ├── 01-architecture.md     三层架构 + 数据流 + 各层职责边界
│   ├── 02-gate-principle.md   ABL 门禁原理（资格两来源 / ResetSystem / 命令表）
│   ├── 03-lpe-interface.md    提权层接口约定（任何 LPE 都能插进来）
│   ├── 04-abl-static-check.md ABL 静态自检流程（判断机型是否在适用面内）
│   ├── 05-ocdt-format.md      ocdt 结构 + geyixue 编解码推导
│   ├── 06-runbook.md          实操 runbook（含判据、失败现象、回滚）
│   ├── 07-risks.md            风险与红线清单
│   └── 08-device-matrix.md    ★ 机型适用性矩阵（SUPPORTED / EXPERIMENTAL / 禁区）
├── tools/
│   ├── ocdt_projnum.py        ocdt 项目号 编解码 / 校验 / 打补丁（可独立使用）
│   ├── abl_scan.py            ABL 静态扫描：白名单 / 命令表 / ResetSystem 调用点
│   ├── compat_check.py        ★ 一键判定机型是否适用（三档结论 + 理由）
│   └── dump_partitions.sh     root 下分区备份
├── scripts/
│   ├── 02_patch_ocdt.sh
│   ├── 03_fastboot_unlock.sh
│   └── 04_restore_ocdt.sh
└── examples/
    └── pexm00-f23.md          实战复盘：OPPO K9 5G / ColorOS 13 F.23
```

---

## 快速开始

```bash
# 0) ABL 静态自检：确认你的 ABL 有没有白名单门、门在第几条判据
python3 tools/abl_scan.py --abl abl.img --report

# 1) 读你机器的 ocdt（root 下），确认项目号与 DtsiNo
python3 tools/ocdt_projnum.py decode ocdt_orig.img

# 2) 生成补丁镜像（只改 0x10 的两个字节，DtsiNo 保持不动）
python3 tools/ocdt_projnum.py patch ocdt_orig.img ocdt_patched.img 0x4D5D

# 3) root 下刷入 → 重启进 fastboot → 解锁 → 刷回原厂
bash scripts/02_patch_ocdt.sh ocdt_patched.img
bash scripts/03_fastboot_unlock.sh
bash scripts/04_restore_ocdt.sh ocdt_orig.img
```

---

## ⚠️ 前置条件：**必须有一次临时 root**

写 `ocdt` 是**块设备写**，而 `/dev/block/by-name/ocdt` 属 `root:root 0600` ——
`adb shell`（uid 2000）连读都读不到，更别说写。两条常见「不需要 root」的路径都不成立：

| 路径 | 为什么不行 |
|---|---|
| EDL / 9008 | 需要厂商签名的 programmer + digest + sign；新固件普遍已 ARB 熔断 |
| fastboot | 需要**已经解锁**才能写 ocdt —— 而解锁正是我们要达成的目标（循环依赖） |

所以完整链条是：**任意 LPE 拿一次 root → 写 ocdt → 重启进 fastboot 解锁 → 刷回原厂 ocdt**。
提权层与具体漏洞解耦，接口约定见 [docs/03-lpe-interface.md](docs/03-lpe-interface.md)。

---

## 适用面与红线

**先跑一条命令判定你的机型**：

```bash
python3 tools/compat_check.py \
    --abl firmware-update/abl.img \
    --xbl firmware-update/xbl.img \
    --ocdt ocdt_orig.img \
    --ota <你的固件版本号>
```

三档结论与完整机型清单见 [docs/08-device-matrix.md](docs/08-device-matrix.md)。

**适用**
- 高通平台 + ABL 存在「项目号白名单 / 一加工程号」这条放行路径；
- `ocdt` 未被严格 OSIG 签名校验（4.19 / 5.4 / 5.10 早期机型常见）；
- 能拿到一次临时 root（任意 LPE，见 docs/03）。

**红线（不要做）**
- 联发科（天玑）机型：门禁机制完全不同（seccfg / preloader），勿套用；
- 出厂预装较新 ColorOS 且已引入严格 OSIG、或 fastboot 门禁再收紧的新平台；
- 在**没有备份** ocdt 的情况下写入；
- 改 abl / xbl / vbmeta / xbl_config（有签名或哈希校验，改必砖）。

---

## 已知限制（务必读完）

1. **「原厂 ocdt」与「能进 fastboot」互斥**：刷回原厂 ocdt 后门禁恢复，`adb reboot bootloader` 又会 1 秒自杀。
   这**不影响解锁状态**（`ro.boot.flash.locked` 仍为 0），但会影响后续刷机方式。
   实践建议：解锁后装 Magisk 拿持久 root，以后用 `su` 在系统内 dd 改 ocdt，而不是依赖 fastboot。
2. **改项目号会改触摸/机型识别**：系统会去找 `/odm/firmware/tp/<项目号>/`，项目号不对则触屏失灵。
   所以 `0x14` 的 `DtsiNo` 必须保持原值，且解锁后要刷回原厂 ocdt。
3. **解锁动作必须有人在屏幕上按键确认**：ABL 把「资格通过」和「写入解锁状态」拆开了，
   `fastboot flashing unlock` 只负责画菜单，真正的写入发生在菜单确认回调里。

---

## 免责声明

本项目仅用于**自有设备**的研究与恢复。改分区、跑内核提权都有变砖/丢数据风险；
请先完整备份、确认可回滚路径，再动手。作者不对任何设备损坏负责。
