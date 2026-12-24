#!/bin/sh
# Derive a small runtime-only fallback from ShellCrash's validated domestic table.
# Subscription and user rules keep their order; only the default exit is preceded.
cn_fallback_prepare(){
 cn_input=$1;cn_output=$2;cn_work=${SC_CN_WORK:-/tmp/panel-dns}
 mkdir -p "$cn_work" || return 1
 . "$CRASHDIR/starts/resource_health.sh";resource_limits
 [ "$rh_limits_valid" = 1 ] || return 1
 cn_available=$(awk '/^MemAvailable:/{print $2;exit}' /proc/meminfo)
 [ "${cn_available:-0}" -ge "$(((rh_protect_mb+1)*1024))" ] || { echo '国内 IP 兜底暂存内存不足，未加载新配置' >&2;return 1; }
 cn_table="$CRASHDIR/configs/cn_ip.txt"
 [ -s "$cn_table" ] && [ "$(wc -c < "$cn_table")" -le 262144 ] || return 1
 awk -f "$CRASHDIR/starts/rules_validate.awk" "$cn_table" > "$cn_work/cn-ip.valid" || { rm -f "$cn_work/cn-ip.valid";return 1; }
 cn_hash=$(sha256sum "$cn_work/cn-ip.valid" 2>/dev/null | awk '{print $1}')
 cn_cache="$CRASHDIR/configs/cn-ip.srs";cn_cache_hash="$CRASHDIR/configs/cn-ip.srs.sha256"
 cn_asset="$cn_work/cn-ip.json";cn_fmt="source";cn_used_srs=0
 if [ -n "$cn_hash" ] && [ -s "$cn_cache" ] && [ "$(cat "$cn_cache_hash" 2>/dev/null)" = "$cn_hash" ]; then
  cn_asset="$cn_cache";cn_fmt="binary";cn_used_srs=1
 else
  { printf '{"version":3,"rules":[{"ip_cidr":['
    awk 'BEGIN{s=""}{printf "%s\"%s\"",s,$0;s=","}' "$cn_work/cn-ip.valid"
    printf ']}]}\n'; } > "$cn_work/cn-ip.json.new" || { rm -f "$cn_work/cn-ip.valid";return 1; }
  cn_bin=${SC_RULE_COMPILER:-}
  if [ -z "$cn_bin" ]; then
   if [ -x /tmp/ShellCrash/CrashCore ]; then cn_bin=/tmp/ShellCrash/CrashCore
   else cn_pid=$(pidof CrashCore 2>/dev/null | awk '{print $1}'); [ -z "$cn_pid" ] || [ ! -x "/proc/$cn_pid/exe" ] || cn_bin="/proc/$cn_pid/exe"; fi
  fi
  if [ -n "$cn_bin" ] && [ -x "$cn_bin" ] && [ "${cn_available:-0}" -ge "$(((rh_protect_mb+4)*1024))" ]; then
   if GOMEMLIMIT=8MiB GOGC=10 "$cn_bin" rule-set compile --output "$cn_work/cn-ip.srs.new" "$cn_work/cn-ip.json.new" >/dev/null 2>&1 && [ -s "$cn_work/cn-ip.srs.new" ] && [ "$(wc -c < "$cn_work/cn-ip.srs.new")" -le 131072 ]; then
    mv "$cn_work/cn-ip.srs.new" "$cn_work/cn-ip.srs"
    rm -f "$cn_work/cn-ip.json.new" "$cn_work/cn-ip.json"
    cn_asset="$cn_work/cn-ip.srs";cn_fmt="binary";cn_used_srs=1
    if [ -n "$cn_hash" ] && cp "$cn_work/cn-ip.srs" "$cn_cache.new" 2>/dev/null; then
     printf '%s\n' "$cn_hash" > "$cn_cache_hash.new" 2>/dev/null && mv "$cn_cache.new" "$cn_cache" && mv "$cn_cache_hash.new" "$cn_cache_hash" && cn_asset="$cn_cache" && rm -f "$cn_work/cn-ip.srs" || rm -f "$cn_cache.new" "$cn_cache_hash.new"
    fi
   else
    rm -f "$cn_work/cn-ip.srs.new"
   fi
  fi
 fi
 rm -f "$cn_work/cn-ip.valid"
 awk -v asset="$cn_asset" -v fmt="$cn_fmt" -f "$CRASHDIR/starts/cn_fallback.awk" "$cn_input" > "$cn_output.new" || { rm -f "$cn_output.new" "$cn_work/cn-ip.json.new";return 1; }
 if [ "$cn_used_srs" = 0 ]; then mv "$cn_work/cn-ip.json.new" "$cn_work/cn-ip.json" || { rm -f "$cn_output.new";return 1; }; fi
 mv "$cn_output.new" "$cn_output"
}
