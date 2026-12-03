# oplus-ocdt-unlock

在免 9008（EDL）、免刷写解锁版 `abl` 的前提下，通过内核本地提权（LPE）获取临时 root 写入未验签的 `ocdt` 分区，触发 Bootloader 白名单解锁条件后，完成欧加（OPPO / 一加 / realme）高通机型 Bootloader 解锁。

> **核心路径**：获取临时 root → 备份分区 → 对 `ocdt` 实施 **2 字节白盒补丁**（替换项目号、保留 `DtsiNo`）→ 绕过 ABL 的 `fastboot` 限制并执行 `fastboot flashing unlock` → 刷回原厂 `ocdt`（保留解锁状态并恢复触摸与设备树配置）。

---

## 一、背景与限制原理

部分欧加高通机型在执行 `fastboot` 时会出现约 1 秒后自动重启的现象。这是引导程序 ABL（Android Bootloader）对解锁资格的校验限制：

```text
ABL 启动 fastboot
  └─ FastbootUnlockVerify()
       ├─ ① 校验 oplusreserve1 中的解锁数据块（逐机绑定、高熵加密，离线无法伪造）
       ├─ ② 读取 ocdt 前 0x1000 字节 → geyixue 解混淆 → 提取项目号 → 匹配 ABL 内置白名单
       └─ 两者均不满足 → ResetSystem() → fastboot 存活约 1 秒后重启

```

在尚未引入严格 `OSIG` 签名校验的高通平台上，`ocdt` 具备两个关键特性：

1. **ABL 不对 `ocdt` 做签名或哈希校验**（不同于 `abl`、`xbl`、`vbmeta`）。
2. **Bootloader 解锁状态不保存在 `ocdt` 中**。

因此，只要在 root 环境下（临时或永久 root 均可）获得 `/dev/block/by-name/ocdt` 的写权限，即可通过临时修改项目号通过 `fastboot` 解锁校验，解锁后再刷回原厂 `ocdt` 恢复触摸固件路径（如 `/odm/firmware/tp/<项目号>/`）与设备树配置。

---

## 二、方案特点

### 1. 2 字节精准补丁，不动 `abl` 与签名段

* 仅修改 `ocdt` 偏移 `0x10` 处的混淆项目号字节（例如 PEXM00 中 `8f b2` → `a3 82`），保留 `0x14` 处的明文 `DtsiNo` 不变。
* **不替换 `abl`、`xbl`、`vbmeta**`，避免因刷写非原厂 `abl` 带来的签名校验失败、防回滚（ARB）风险或 `fastboot` 显示异常。

### 2. 免 9008、免拆机、提权层解耦

* 整个流程只需**一次临时 root** 写入 `ocdt`。
* 提权层与 `ocdt` 补丁层解耦：只要提权漏洞（LPE）能提供 `uid=0` 与块设备写入能力即可接入（见 [`docs/03-lpe-interface.md`](./docs/03-lpe-interface.md) 与 `scripts/lib.sh` 中的 `R()` 接口）。对于已关闭官方深度测试、且因 ARB 熔断导致免授权 9008 不可用的老机型，这是一条纯软件替代路径。

### 3. 可回滚、先评估后操作

* 解锁状态与 `ocdt` 分区解耦，解锁完成后刷回原厂 `ocdt` 备份即可恢复原厂项目号与触摸配置，且 `ro.boot.flash.locked` 保持为 `0`。
* 内置只读静态分析与校验脚本，可在写入前评估兼容性、扫描 `abl` 特征并解码/校验 `ocdt`。

---

## 三、目录结构

```text
oplus-ocdt-unlock/
├── README.md
├── docs/
│   ├── 01-architecture.md     # 架构、数据流与模块职责边界
│   ├── 02-gate-principle.md   # ABL 限制原理（资格来源、ResetSystem、命令处理）
│   ├── 03-lpe-interface.md    # 提权层接口规范（LPE 接入方式）
│   ├── 04-abl-static-check.md # ABL 静态自检方法
│   ├── 05-ocdt-format.md      # ocdt 结构与 geyixue 编解码说明
│   ├── 06-runbook.md          # 完整操作步骤（含判据、异常现象与回滚）
│   ├── 07-risks.md            # 风险提示与操作红线
│   └── 08-device-matrix.md    # 机型适用性矩阵（SUPPORTED / EXPERIMENTAL / UNSUPPORTED）
├── tools/
│   ├── ocdt_projnum.py        # ocdt 项目号编解码、校验与补丁工具
│   ├── abl_scan.py            # ABL 静态特征扫描工具
│   ├── compat_check.py        # 兼容性一键判定工具
│   └── dump_partitions.sh     # root 环境分区备份脚本
├── scripts/
│   ├── 02_patch_ocdt.sh
│   ├── 03_fastboot_unlock.sh
│   └── 04_restore_ocdt.sh
└── examples/
    └── pexm00-f23.md          # 实测记录：OPPO K9 5G / ColorOS 13 F.23 / 内核 4.19.157-perf+

```

---

## 四、前置条件与适用范围

### 1. 为什么需要临时 root

`/dev/block/by-name/ocdt` 通常为 `root:root 0600`，普通 `adb shell`（`uid=2000`）无权写入；锁定状态下 `fastboot` 无法刷写 `ocdt`，而部分固件的 9008 通道已受限或熔断。因此需先通过 LPE 获取临时 root 完成分区备份与 `ocdt` 写入。

### 2. 适用条件与边界

* **适用**：高通平台欧加机型，目标固件的 ABL 保留白名单放行路径、且 `ocdt` 未被严格 `OSIG` 签名校验（常见于部分 4.19 / 5.4 / 5.10 早期内核机型），同时存在可用的内核提权路径。
* **不适用 / 高危**：已升级至 ColorOS `16.0.3.500` / `501` / `503` 及以上版本、出厂预装 ColorOS 16、引入严格 `OSIG` 校验或 `fastboot` 限制进一步收紧的新平台（如 SM8650 新固件及 SM8750 等），以及联发科（天玑）机型。详见 [`docs/08-device-matrix.md`](./docs/08-device-matrix.md)。

动手前建议先运行兼容性检查：

```bash
python3 tools/compat_check.py \
    --abl firmware-update/abl.img \
    --xbl firmware-update/xbl.img \
    --ocdt ocdt_orig.img \
    --ota "<你的固件版本号>"

```

---

## 五、快速开始

> **操作前提**：请务必提前获取与当前设备**完全同版本**的官方 OTA 全量包用于核对符号/偏移与 ABL 特征，并在修改前完成关键分区备份。

### 1. 静态分析与生成补丁镜像

```bash
# 扫描 ABL 中的限制与白名单特征
python3 tools/abl_scan.py --abl abl.img --report

# 解码并核对原厂 ocdt 的项目号与 DtsiNo
python3 tools/ocdt_projnum.py decode ocdt_orig.img

# 生成补丁镜像（仅替换 0x10 处项目号，保留 0x14 的 DtsiNo 不变）
python3 tools/ocdt_projnum.py patch ocdt_orig.img ocdt_patched.img 0x4D5D

```

### 2. 刷写补丁、解锁并恢复原厂 `ocdt`

```bash
# 在已获取临时 root 的环境中执行刷写、解锁与回滚
bash scripts/02_patch_ocdt.sh ocdt_patched.img
bash scripts/03_fastboot_unlock.sh
bash scripts/04_restore_ocdt.sh ocdt_orig.img

```

执行 `fastboot flashing unlock` 后，需在手机屏幕上使用音量键选择解锁选项并用电源键确认；完成后可通过 `fastboot getvar unlocked` 或系统属性 `ro.boot.flash.locked`（`0`）与 `ro.boot.verifiedbootstate`（`orange`）核对状态。完整步骤、异常排查与回滚见 [`docs/06-runbook.md`](./docs/06-runbook.md)。

---

## 六、注意事项与免责声明

1. **刷回原厂 `ocdt` 后的 `fastboot` 行为**：恢复原厂 `ocdt` 后，原厂限制逻辑重新生效，此时执行 `adb reboot bootloader` 可能会再次出现 1 秒自动重启，但**不会撤销已生效的解锁状态**。如需持久化 root，可在解锁后刷入修补后的 `boot`（如 Magisk / KernelSU）。
2. **触摸与设备树匹配**：修改项目号可能影响 `/odm/firmware/tp/<项目号>/` 等路径匹配，导致临时触屏异常。切勿改动 `0x14` 的 `DtsiNo`，并在解锁后及时刷回原厂 `ocdt`。
3. **免责声明**：本项目仅供**自有设备**的安全研究、技术验证与系统恢复使用。内核提权与底层分区读写存在数据丢失或设备无法启动的风险，请自行评估并承担相应操作风险。

```
