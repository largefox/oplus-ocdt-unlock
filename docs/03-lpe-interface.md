# 03 · 提权层接口约定（LPE Interface Contract）

本节定义一个与具体漏洞无关的契约：任何能提供 root 的链，只要满足它，就能直接复用本项目的 B/C/D 层。

## 1. 必须提供的能力

| 编号 | 能力 | 验收方式 |
|---|---|---|
| **C1** | 以 uid=0 执行任意命令 | `id -u` 返回 0，且 `/proc/self/status` 的 `Uid:` 四列全 0 |
| **C2** | 能对块设备读写 | `dd if=/dev/block/by-name/ocdt of=/dev/null bs=4096 count=1` 成功 |

推荐但不强制：

- **C3** SELinux permissive：很多链拿到的 root 落在受限域（例如 `u:r:kernel:s0`），
  没有 permissive 时 `pm` / `settings` / 部分节点会被拒；只做 B/C 层可以不要。
- **C4** 至少存活 10 分钟（够 dump 全部分区）；
- **C5** 掉 adb 不跟着死（`setsid nohup` 或自带命令服务器）。

## 2. 命令通道（二选一）

### 形式 A：root 文件轮询（实测最稳，因为 root 域下 adb 常不可用）

```
/data/local/tmp/rcmd   写入一行 shell 命令
/data/local/tmp/rout   追加执行结果（含时间戳、uid、rc）
```

探针：

```bash
echo id > /data/local/tmp/rcmd; sleep 2; cat /data/local/tmp/rout
```

### 形式 B：传统 su 管道

```bash
/data/local/tmp/su -c id
```

> 本项目不绑定任何一种。把 `scripts/*.sh` 里的 `R()` 函数换掉即可。

## 3. 证据文件（便于自动判定与复盘）

提权层跑完后必须落盘：

```
/data/local/tmp/root_evidence.txt
  uid=<0>
  enforce=<Enforcing|Permissive>
  ctx=<u:r:xxx:s0>
  uptime=<秒>
```

## 4. 失败行为约定

| 现象 | 含义 | 处理 |
|---|---|---|
| 进程消失、uptime 归零 | 内核 panic，设备自动重启 | 该链在本 build 失败，换链或重标偏移 |
| 进程在、id -u 仍 2000 | 链没打通 | 看该链日志，**不要**继续写分区 |
| uid=0 但块设备读失败 | SELinux 未放开 | 需要 C3，或换允许的路径 |
| uid=0 且读成功，但 5 秒内必崩 | 临时 root 返回路径不稳 | 只做**一次**决定性写入，动作越短越好 |

## 5. 可插入的提权层示例

| 链 | 适用内核 | 依赖 | 备注 |
|---|---|---|---|
| CVE-2023-6931 | 4.19 / 5.4 / 5.10 若干区间 | perf_event 可用 + netlink | 无 userns 依赖；需按 build 重算偏移 |
| 其它内核 LPE | 视链而定 | 视链而定 | 满足 C1/C2 即可 |

**铁律**：偏移与 gadget 必须从**与本机完全同版本**的官方固件中提取内核后重新计算；
内核重新编译后符号会整体位移，套用他人偏移等于随机写内核内存。
