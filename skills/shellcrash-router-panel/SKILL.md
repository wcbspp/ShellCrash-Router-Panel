---
name: shellcrash-router-panel
description: 在 Redmi AX5（Mihomo / sing-box）与斐讯 K2P（Padavan / sing-box）路由器上安装、升级、验证和备份 ShellCrash Router Panel。适用于用户要求通过 AI 助手一键部署、升级面板、检查分流/DNS 兜底或同步 WebDAV 备份时使用。
---

# ShellCrash Router Panel 部署与运维指南

用于指导 AI 助手（Claude Code、Codex、Antigravity、Hermes 等）在 **Redmi AX5（RA67 / 1.0.105）** 与 **K2P（Padavan 16 MB）** 上完成面板的安装、升级、核验与备份。

## 安全底线

1. **绝不记录或回显敏感信息**：路由器 SSH 密码、订阅链接、节点密码、WebDAV 密码与备份包严禁写入仓库或打印到对话。
2. **先备份再改动**：替换路由器文件或重启 `CrashCore` 前，务必先保留旧文件备份。
3. **K2P 闪存保护**：修改 `/etc/storage` 后必须执行 `/sbin/mtd_storage.sh save`；`cn.srs` 等大规则库仅放 `/tmp` 内存盘，绝不塞进 `/etc/storage`。
4. **K2P 单客户端原则**：不要同时开多个管理端操作 K2P。

---

## 1. 一键安装与升级（推荐，在电脑端运行）

> 所有命令均在**电脑终端**执行，不要在路由器 SSH 里执行。电脑需有 Python 3.9+ 和 OpenSSH（Windows 使用 WSL）。

### 下载安装助手（安装与升级共用同一个脚本）
```sh
curl -fL https://raw.githubusercontent.com/wcbspp/ShellCrash-Router-Panel/main/bootstrap.py -o shellcrash-install.py
```

### 交互式向导（按提示选机型 + 选「1 安装 / 2 更新 / 3 只检查」）
```sh
python3 shellcrash-install.py
```

### 直接一步升级已有面板（保留全部现有配置）
```sh
# Redmi AX5
python3 shellcrash-install.py ax5 --update --router 192.168.31.1

# 斐讯 K2P
python3 shellcrash-install.py k2p --update --router 192.168.123.1
```

- 仅检查环境不改动：把 `--update` 换成 `--check-only`。
- 自定义 SSH 用户名或端口：追加 `--user <用户名> --port <端口>`。
- 离线准备（在有网电脑提前下载面板和内核）：`python3 shellcrash-install.py ax5 --prepare-offline`（或 `k2p`），把生成的离线文件夹带到路由器所在电脑运行 `python3 start.py`。

---

## 2. 源码构建、测试与打包（开发者 / 本机源码部署）

```sh
python3 tools/build.py all
python3 -m unittest tests.test_build -v
python3 tools/run_tests.py all
python3 tools/package.py
```

如修改了受基线跟踪的文件，须同步在 `profiles/<机型>/intentional_changes.json` 中登记新 SHA256 与修改原因。

---

## 3. 部署后必检清单

### Redmi AX5
1. **分流优先级与双层兜底**：确认 `/tmp/ShellCrash/config.yaml` 中自定义分流在最前、末尾为 `RULE-SET,cn,DIRECT` → `RULE-SET,panel-cn-ip,DIRECT` → `MATCH,<默认组>`。
2. **核心与状态**：检查 `running=true`、`cn_domain_route=true` 及 `MemAvailable`（建议 ≥ 18 MB）。
3. **WebDAV 备份**：如已开启 WebDAV，执行 `/data/ShellCrash/ax5/backup-app.sh remote` 确认备份成功且 `/tmp/ShellCrash/application-backup.tar.gz` 无残留。

### 斐讯 K2P
1. **分流优先级与 DNS 拆流**：确认 `/tmp/ShellCrash/jsons/cust_dns.json` 中自定义直连域名（`policy.tsv`）位于最前走 `dns-direct`，国内/Apple 走 `dns-direct`，仅防污染国外名单走 `dns-proxy`。
2. **双层兜底**：确认 `/tmp/ShellCrash/jsons/route.json` 包含 `cn`（`cn.srs`）与 `panel-cn-ip` 两条直连兜底。
3. **持久化与空间**：执行 `/sbin/mtd_storage.sh save` 保存配置，确认 `cn.srs` 位于 `/tmp/ShellCrash/ruleset/` 而非 `/etc/storage`。
