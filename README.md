# oplus-ocdt-unlock

> **免 9008、免解锁 ABL 的欧加（OPPO / 一加 / realme）高通机型 Bootloader 解锁框架。**  
> **核心路径**：获取临时 root → 对未验签的 `ocdt` 分区实施 **2 字节白盒补丁** → 绕过 ABL 的 `fastboot` 限制 → `fastboot flashing unlock` → 立即刷回原厂 `ocdt`（保留解锁状态并恢复触摸与设备树配置）。

---

## 一、背景与门禁原理

在欧加高通机型上，进入 `fastboot` 时出现“约 1 秒后自动重启回系统”并非异常 Bug，而是 ABL（Android Bootloader）的解锁资格门禁：

```text
ABL 启动 fastboot
  └─ FastbootUnlockVerify()
       ├─ ① 校验 oplusreserve1 中的解锁数据块（逐机绑定、高熵加密，离线无法伪造）
       ├─ ② 读取 ocdt 前 0x1000 字节 → geyixue 解混淆 → 提取项目号 → 匹配 ABL 内置白名单
       └─ 两者均不满足 → ResetSystem() → fastboot 存活约 1 秒后重启

```

`ocdt` 的关键特性在于：

1. **ABL 不对 `ocdt` 做签名或哈希校验**（与 `abl`、`xbl`、`vbmeta` 不同，在未引入严格 `OSIG` 验签的平台上可直接改写）。
2. **Bootloader 解锁状态不保存在 `ocdt` 中**。

因此，只要拿到 `/dev/block/by-name/ocdt` 的写入权限，即可走通以下闭环：

```text
改写 ocdt 项目号（命中白名单） → fastboot 正常驻留 → flashing unlock → 刷回原厂 ocdt

```

既能完成解锁，又能恢复原厂触摸固件目录（如 `/odm/firmware/tp/<项目号>/`）与设备树配置。

---

## 二、为什么选择本方案

### 1. 仅修改 2 个字节，不动签名与关键分区

```text
ocdt + 0x10 项目号：8f b2 -> a3 82   （其余 131,070 字节保持不变）

```

本方案**不修改 `abl`、`xbl`、`vbmeta` 或签名段**。相比之下：

* 社区常见的“整段替换他机前 32 字节”会连带改动 `DtsiNo`，影响机型识别与触摸配置；
* 某些“修改标志位并清零签名段”的方案通常要求**先刷入解锁版 `abl**`，而刷写 `abl` 往往伴随更高的校验或防回滚（ARB）风险。

### 2. 免 9008、免拆机、免解锁版 ABL

整个流程只需**一次临时 root**（任何本地提权漏洞 LPE 均可接入，见 [`docs/03-lpe-interface.md`](https://www.google.com/search?q=docs/03-lpe-interface.md)）。对于已关闭官方深度测试、且因 ARB 熔断导致免授权 9008（EDL）不可用的老机型，这是一条可行的纯软件路径。

### 3. 可无损回滚：保住解锁，也保住触摸

解锁状态与 `ocdt` 解耦。完成解锁后立即刷回原厂 `ocdt` 镜像，`ro.boot.flash.locked` 仍为 `0`，同时恢复原厂触摸与设备参数。

### 4. 离线自检先行，先判定再操作

仓库提供只读分析与校验工具，先评估可行性再动刀：

| 工具 | 功能说明 |
| --- | --- |
| `tools/compat_check.py` | 三档兼容性判定（`SUPPORTED` / `EXPERIMENTAL` / `UNSUPPORTED`）并输出逐条依据 |
| `tools/abl_scan.py` | 静态扫描 `abl` 中的门禁逻辑、白名单特征与 `ocdt` 解析线索 |
| `tools/ocdt_projnum.py` | `ocdt` 项目号编解码、校验与补丁生成（支持独立运行） |

### 5. 提权层与业务层解耦

框架不绑定单一内核漏洞。只要满足 `uid=0` 且具备块设备读写能力，任何 LPE 均可接入（参见 `scripts/lib.sh` 中的 `R()` 适配接口）。

### 6. 明确判据、常见误判与回滚指引

[`docs/06-runbook.md`](https://www.google.com/search?q=docs/06-runbook.md) 为各阶段提供成功判据、失败表现与回滚步骤，重点覆盖 **fastboot 仍 1 秒重启**、**触摸失灵**、**`fastboot flashing unlock` 仅返回 `OKAY` 未实际解锁**等典型现象。

### 7. 经过实机验证

[`examples/pexm00-f23.md`](https://www.google.com/search?q=examples/pexm00-f23.md) 记录了 **OPPO K9 5G（PEXM00 / ColorOS 13 F.23 / 内核 4.19.157-perf+）** 的完整实战过程与踩坑记录。

---

## 三、仓库目录结构

```text
oplus-ocdt-unlock/
├── README.md
├── docs/
│   ├── 01-architecture.md     # 三层架构、数据流与模块职责边界
│   ├── 02-gate-principle.md   # ABL 门禁原理（两类资格来源、ResetSystem、命令处理）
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
    └── pexm00-f23.md          # 实战案例：OPPO K9 5G / ColorOS 13 F.23

```

---

## 四、前置条件：为什么必须先拿到一次临时 root

`/dev/block/by-name/ocdt` 属主与权限通常为 `root:root 0600`，普通 `adb shell`（`uid=2000`）无法读写。其他常见路径均存在限制：

| 路径 | 不可行 / 受限原因 |
| --- | --- |
| **EDL / 9008** | 依赖厂商签名的 `programmer`、`digest`、`sign`；大量新固件或老机后期包已触发 ARB 熔断 |
| **fastboot 直接刷写** | 锁定状态下无法刷写 `ocdt`，而解锁正是本流程的目标（存在先决条件死锁） |

因此，完整顺序为：**通过 LPE 获取临时 root → 备份分区并写入补丁 `ocdt` → 重启至 `fastboot` 完成解锁 → 刷回原厂 `ocdt**`。

---

## 五、快速开始

### 1. 静态检查与生成补丁镜像

```bash
# 0) 扫描 ABL，确认门禁与白名单特征
python3 tools/abl_scan.py --abl abl.img --report

# 1) 解析原厂 ocdt，核对当前项目号与 DtsiNo
python3 tools/ocdt_projnum.py decode ocdt_orig.img

# 2) 生成补丁镜像（仅修改 0x10 处 2 字节，保留 0x14 的 DtsiNo 不变）
python3 tools/ocdt_projnum.py patch ocdt_orig.img ocdt_patched.img 0x4D5D

```

### 2. 刷入补丁、解锁并恢复原厂 `ocdt`

```bash
# 3) 在已获取临时 root 的环境中执行刷写、解锁与回滚
bash scripts/02_patch_ocdt.sh ocdt_patched.img
bash scripts/03_fastboot_unlock.sh
bash scripts/04_restore_ocdt.sh ocdt_orig.img

```

---

## 六、适用范围与操作红线

建议在动手前先运行兼容性检查脚本：

```bash
python3 tools/compat_check.py \
    --abl firmware-update/abl.img \
    --xbl firmware-update/xbl.img \
    --ocdt ocdt_orig.img \
    --ota "<你的固件版本号>"

```

详细机型分类见 [`docs/08-device-matrix.md`](https://www.google.com/search?q=docs/08-device-matrix.md)。

### 适用条件

* 高通平台欧加机型，且目标 ABL 保留一加/测试项目号白名单放行路径；
* `ocdt` 未被严格 `OSIG` 签名校验（常见于部分 4.19 / 5.4 / 5.10 早期内核机型）；
* 能够通过 LPE 获取一次临时 root 与块设备写权限。

### 操作红线（切勿尝试）

* **联发科（天玑）机型**：启动与安全校验机制不同（如 `seccfg` / `preloader`），切勿套用；
* **已引入严格 `OSIG` 校验、已发生 ARB 熔断或 `fastboot` 门禁进一步收紧的新平台/新版本**；
* **未完成完整分区备份**前直接改写 `ocdt`；
* **随意改写 `abl`、`xbl`、`xbl_config`、`vbmeta**`：这些分区通常带有签名或哈希校验，改写极易导致无法开机。

---

## 七、已知限制与注意事项

1. **“原厂 `ocdt`”与“直接进入 `fastboot`”存在互斥**：刷回原厂 `ocdt` 后，原门禁逻辑恢复，`adb reboot bootloader` 可能会再次触发 1 秒重启。这**不会撤销已生效的解锁状态**（`ro.boot.flash.locked` 仍为 `0`），但会影响后续操作方式。建议解锁后刷入 Magisk / KernelSU 获取持久化 root，后续如需再次修改 `ocdt`，可直接在系统内通过 `su` 执行 `dd`。
2. **项目号变更会影响触摸与设备树匹配**：系统可能按项目号查找 `/odm/firmware/tp/<项目号>/` 下的触摸固件，项目号不匹配会导致触屏失灵。务必保持 `0x14` 的 `DtsiNo` 不变，并在解锁后及时刷回原厂 `ocdt`。
3. **解锁确认必须人工在屏幕上完成**：`fastboot flashing unlock` 仅触发确认界面，真正的解锁状态写入发生在屏幕菜单确认回调中，需使用音量键与电源键手动确认。

---

## 八、免责声明

本项目仅供**自有设备**的安全研究、技术验证与系统恢复使用。内核提权与底层分区读写均存在数据丢失或设备无法启动的风险；请在充分理解原理、完成完整备份并确认可回滚方案后再行操作。作者不对因使用本项目导致的任何设备损坏或数据损失承担责任。
