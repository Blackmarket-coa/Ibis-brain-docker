#!/usr/bin/env bash
# Explicit owner installation of one narrow approved recipe, never generic sudo.
set -euo pipefail
umask 077
test "$(id -un)" = blackmarket
BASE="$HOME/llm-benchmark.r4fQz399"
HERE="$(cd "$(dirname "$0")" && pwd -P)"
test "$HERE" = "$BASE/development-continuous-bb/scripts/coder-tools"
for n in fbm-coder-19 owner-task-dispatch; do test -f "$BASE/$n/PAUSED"; done
test -f "$BASE/development-discovery/INTAKE_ENABLED"
test ! -e "$BASE/development-discovery/PAUSED"
test "$(getenforce)" = Enforcing
tmp=$(mktemp -d "$BASE/.qualified-install.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
sudo -v
# Never overwrite an existing, different privileged service/policy.
install_once() {
  local src=$1 dest=$2 mode=$3
  if sudo test -e "$dest"; then
    sudo test ! -L "$dest"
    sudo cmp -s "$src" "$dest" || { echo "Existing different privileged file: $dest" >&2; return 1; }
    sudo test "$(sudo stat -c '%u:%g:%a' "$dest")" = "0:0:${mode#0}"
  else
    sudo install -D -o root -g root -m "$mode" "$src" "$dest"
  fi
}
printf '%s\n' 'blackmarket ALL=(root) NOPASSWD: /usr/local/libexec/ibis-qualified-wave ""' > "$tmp/sudoers"
sudo visudo -cf "$tmp/sudoers"
if sudo test -e /var/lib/ibis-qualified-wave; then
  test "$(sudo stat -c '%u:%g:%a:%F' /var/lib/ibis-qualified-wave)" = '0:0:700:directory'
else
  sudo install -d -o root -g root -m 0700 /var/lib/ibis-qualified-wave
fi
install_once "$HERE/qualified-wave-root.py" /usr/local/libexec/ibis-qualified-wave 0755
# Validate complete sudoers configuration after installing the exact no-argument grant.
install_once "$tmp/sudoers" /etc/sudoers.d/ibis-qualified-wave 0440
sudo visudo -c
printf '%s' '{"action":"probe"}' | sudo -n /usr/local/libexec/ibis-qualified-wave
cat > "$tmp/service" <<EOF
[Unit]
Description=IBIS qualified development dispatcher
After=docker.service network-online.target
Wants=network-online.target
ConditionPathExists=$BASE/development-discovery/INTAKE_ENABLED
ConditionPathExists=!$BASE/development-discovery/PAUSED
ConditionPathExists=!$BASE/model-lab-development-bb-fbm270/summary.json
ConditionPathExists=!$BASE/model-lab-development-bb-fbm270/dispatcher-failure.json

[Service]
Type=oneshot
User=blackmarket
WorkingDirectory=$HERE
Environment=HOME=$HOME
UnsetEnvironment=PYTHONOPTIMIZE PYTHONPATH PYTHONHOME
UMask=0077
ExecStart=/usr/bin/python3 -B $HERE/run_qualified_development.py --activate --unattended
TimeoutStartSec=3600
KillMode=control-group
StandardOutput=journal
StandardError=journal
EOF
cat > "$tmp/timer" <<'EOF'
[Unit]
Description=IBIS qualified development dispatch cadence

[Timer]
OnCalendar=*:0/5
Persistent=true
Unit=ibis-qualified-development.service

[Install]
WantedBy=timers.target
EOF
install_once "$tmp/service" /etc/systemd/system/ibis-qualified-development.service 0644
install_once "$tmp/timer" /etc/systemd/system/ibis-qualified-development.timer 0644
rm -rf -- "$tmp"
trap - EXIT
sudo systemctl daemon-reload
sudo systemctl enable --now ibis-qualified-development.timer
rc=0
sudo systemctl start ibis-qualified-development.service || rc=$?
sudo journalctl -u ibis-qualified-development.service -n 60 --no-pager -o cat
systemctl list-timers ibis-qualified-development.timer --no-pager
exit "$rc"
