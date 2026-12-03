# 07 · 风险与红线

## 不可逆动作清单

| 动作 | 可逆性 | 说明 |
|---|---|---|
| 写 ocdt | 有 root/fastboot 时可逆 | 有备份就能回滚；无备份且写坏 = 高风险 |
| 写 abl / xbl / xbl_config / vbmeta | 基本不可逆 | 有签名或哈希校验（XBL 用 xbl_config 的表认证 ABL） |
| fastboot flashing unlock | 不可逆且清数据 | 解锁后 verifiedbootstate=orange |
| 跨版本降级 | 视 ARB 而定 | 可能触发防回滚熔断 |

## 常见失败模式

1. **fastboot 仍 1 秒自杀**：补丁没落到 ocdt / 项目号不在白名单 / 密文算错。
2. **触摸失灵**：项目号变了，`/odm/firmware/tp/<prjnum>/` 不存在 → 刷回原厂 ocdt。
3. **开机卡 logo**：优先怀疑 ocdt 内容损坏（回读比对 sha256）。
4. **解锁后仍进不去 fastboot**：预期行为（门禁只看资格）→ 用 root 内 dd 刷机。

## 红线

- 没有备份就写 ocdt；
- 把本方法套到联发科机型（seccfg / preloader / DA 鉴权，机制完全不同）；
- 在已引入严格 OSIG 或新门禁的新平台上照搬老白名单值；
- 长期保留改过项目号的 ocdt（触摸/机型识别会一直异常）；
- 在生产或唯一设备上试验未经静态自检的偏移与镜像。

## 免责声明

仅供自有设备研究与恢复使用。一切后果自负。
