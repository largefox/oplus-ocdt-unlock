# 04 · ABL 静态自检流程

> 目的：**在碰设备之前**判断这台机器的 ABL 是否存在可被 ocdt 绕过的门禁。全部离线、零风险。

## 0. 素材

| 素材 | 来源 | 用途 |
|---|---|---|
| abl.img | 官方 OTA 的 `firmware-update/abl.img`，或 root 下 dd | 反汇编主体 |
| xbl.img | 同上 | 看 ocdt 解析与 SMEM 发布 |
| xbl_config.img | 同上 | 看 ABL 哈希认证表、ARB 版本 |
| ocdt.img | root 下 dd（**逐机唯一，OTA 里没有**） | 解出本机项目号 |

## 1. 五步判定法

### 步骤 1：定位入口与「自杀点」

```
... bl <FastbootUnlockVerify>
... bl <WhitelistCheck>
... b.ne / cbz  → 失败分支
失败分支：
... mov w0,#0x3e ; bl <ResetSystem>     ← 「1 秒重启」的根
```

判据：能看到 `ResetSystem(0x3e)` 紧跟两次校验之后。

### 步骤 2：确认「资格」的两个来源

- 来源 ①：读 `oplusreserve1`（老平台 `opporeserve1`）的固定块；
- 来源 ②：读 SMEM 里的项目号（XBL 从 `ocdt+0x10` 解出后发布）。

判据：找到 `ldr wX,[... , #4]`（项目号在结构 +4）与白名单比较。

### 步骤 3：导出白名单

```bash
python3 tools/abl_scan.py --abl abl.img --find-whitelist
```

按 4 字节小端导出允许值。选值原则：命中白名单 + 避开 token 例外集。

### 步骤 4：确认 ocdt 是否验签

```bash
python3 tools/abl_scan.py --xbl xbl.img --check-ocdt-parser
```

典型解析链：`读前 0x1000 → 校验 TDCO → geyixue 解混淆 → memcpy 到 SMEM+4`。

判据：**没有 RSA / OSIG / 哈希校验分支** → ocdt 可白盒修改。
若发现对 OSIG 段（0x1000 / 0x2000）做签名校验，本项目不适用。

### 步骤 5：确认解锁状态与 ocdt 无关

看 SetUnlockState 的落盘路径（通常在 `oplusreserve1`，经 OEM 协议加密写入），不在 ocdt。
→ 「补丁 → 解锁 → 回滚」闭环成立。

## 2. 结论模板

```yaml
device: PEXM00
firmware: PEXM00_11.F.23_2230_202306022342
gate:
  entry: 0x23114
  verify_call: 0x2314c -> 0x5c038
  whitelist_check: 0x23154 -> 0x11660
  reset_on_fail: 0x23188 mov w0,#0x3e / 0x2318c bl 0x2a798
whitelist: [0x4D59, 0x4D5D, ...]
token_gate_projects: [0x5149, 0x4D8F]
ocdt:
  offsets: { project: 0x10, dtsi: 0x14, len: 4 }
  signature_check: none
unlock_state_location: oplusreserve1 (encrypted)
verdict: SUPPORTED
```

## 3. 工具边界

`tools/abl_scan.py` 是**启发式**工具：定位候选偏移并给出 confidence，
最终结论仍需人工用反汇编确认。工具不会修改任何镜像。
