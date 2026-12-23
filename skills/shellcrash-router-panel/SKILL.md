---
name: shellcrash-router-panel
description: Deploy, upgrade, verify, and back up ShellCrash Router Panel on Redmi AX5 (Mihomo/sing-box) and Phicomm K2P (Padavan/sing-box) routers using the official release bootstrap or local repository build.
---

# ShellCrash Router Panel Deployment Skill

Use this skill when installing, upgrading, diagnosing, or backing up **ShellCrash Router Panel** (`wcbspp/ShellCrash-Router-Panel`) on **Redmi AX5 (RA67, 1.0.105)** or **Phicomm K2P (Padavan, 16 MB)**.

## Safety Rules

1. Never store or print router SSH passwords, subscription URLs, node passwords, WebDAV credentials, or backup archives in git, logs, or chat output.
2. Always back up existing device configuration before replacing files or restarting `CrashCore`.
3. For K2P, persist `/etc/storage` changes with `/sbin/mtd_storage.sh save` and keep `/etc/storage` well under its 6 MB limit (keep `cn.srs` in `/tmp`).
4. Do not run concurrent management clients against K2P.

## Prerequisites (Host Computer)

- Python 3.9+ and OpenSSH (`ssh`, `scp`)
- LAN / ZeroTier reachability and SSH enabled on the target router (`root` on AX5, `admin` on K2P)

## 1. Online One-Command Install / Check

Run on the computer (not inside the router shell):

```sh
curl -fL https://raw.githubusercontent.com/wcbspp/ShellCrash-Router-Panel/v1.0.5/bootstrap.py -o shellcrash-install.py
python3 shellcrash-install.py ax5 --router 192.168.31.1 --check-only
python3 shellcrash-install.py k2p --router 192.168.123.1 --check-only
```

Remove `--check-only` to run the interactive install/upgrade wizard.

## 2. Offline Preparation

```sh
python3 shellcrash-install.py ax5 --prepare-offline
python3 shellcrash-install.py k2p --prepare-offline
```

Copy the generated `shellcrash-router-panel-<device>-offline-<version>` folder to the machine connected to the router and run `python3 start.py`.

## 3. Build, Test, and Package From Source

```sh
python3 tools/build.py all
python3 -m unittest tests.test_build -v
python3 tools/run_tests.py all
python3 tools/package.py
```

When intentional changes are made to tracked files, record their new SHA256 hashes and rationale in `profiles/<device>/intentional_changes.json` (never mask failing baseline checks).

## 4. Post-Deployment Verification

### AX5 (Mihomo)
- Verify `RULE-SET,cn,DIRECT` → `RULE-SET,panel-cn-ip,DIRECT` → `MATCH,<group>` order in `/tmp/ShellCrash/config.yaml`.
- Verify `running=true`, `cn_domain_route=true`, and `MemAvailable` via `/data/ShellCrash/ax5/common.lua`.
- Confirm `/data/ShellCrash/cache/core-armv7.tar.gz` exists before running `/data/ShellCrash/ax5/backup-app.sh remote` (if missing and WebDAV is enabled, recover it first via `/data/ShellCrash/ax5/recover-core.sh`).
- Confirm `/tmp/ShellCrash/application-backup.tar.gz` is cleaned up after `remote` backup exits.

### K2P (Padavan / sing-box)
- Verify `/tmp/ShellCrash/jsons/dns.json` routes domestic/Apple `fake_ip_filter` entries to `dns-direct` and only the anti-pollution foreign list to `dns-proxy`.
- Verify `cn.srs` resides in `/tmp/ShellCrash/ruleset/` (never in `/etc/storage`).
- Persist `/etc/storage` changes with `/sbin/mtd_storage.sh save`.
