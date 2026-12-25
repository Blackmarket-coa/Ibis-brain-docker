#!/usr/bin/env bash
# Run ONLY after review/merge from an exact approved checkout as blackmarket.
set -euo pipefail
test "$(id -un)" = blackmarket
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
BASE="$HOME/llm-benchmark.r4fQz399"
test -f "$BASE/development-discovery/INTAKE_ENABLED"
test ! -e "$BASE/development-discovery/PAUSED"
for p in fbm-coder-19 owner-task-dispatch; do test -f "$BASE/$p/PAUSED"; done
test "$(getenforce)" = Enforcing
# No new sudo broker or privileges for the model. Only replace old cadence.
sudo -v
for timer in ibis-development-queue.timer ibis-qualified-development.timer; do
  if systemctl is-active --quiet "$timer" || systemctl is-enabled --quiet "$timer"; then
    sudo systemctl disable --now "$timer"
  fi
done
for unit in ibis-development-queue.service ibis-qualified-development.service; do
  case "$(systemctl show "$unit" -p ActiveState --value)" in
    inactive|failed) ;;
    *) echo "Old dispatcher still active: $unit"; exit 1;;
  esac
done
if systemctl list-units --all --no-legend --plain --state=active,activating,deactivating 'ibis-development-*.service' |
  grep -Eq '^[[:space:]]*ibis-development-[0-9a-f]{32}\.service[[:space:]]'; then
  echo "Prior inference still active; no new worker started"; exit 1
fi
test -f "$HERE/run_autonomous_development.py"
test -f "$HERE/autonomous_test.mjs"
[[ "$HERE" =~ ^/[a-zA-Z0-9_./-]+$ ]]
[[ "$BASE" =~ ^/[a-zA-Z0-9_./-]+$ ]]
umask 077
mkdir -p "$BASE/development-autonomous"
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
cat > "$tmp/service" <<EOF
[Unit]
Description=IBIS autonomous test-first development (review only)
After=docker.service network-online.target
Wants=network-online.target
ConditionPathExists=$BASE/development-discovery/INTAKE_ENABLED
ConditionPathExists=!$BASE/development-discovery/PAUSED
ConditionPathExists=!$BASE/development-autonomous/PAUSED
ConditionPathExists=$BASE/fbm-coder-19/PAUSED
ConditionPathExists=$BASE/owner-task-dispatch/PAUSED

[Service]
Type=oneshot
User=blackmarket
WorkingDirectory=$HERE
Environment=HOME=$HOME
UnsetEnvironment=PYTHONOPTIMIZE PYTHONPATH PYTHONHOME
UMask=0077
ExecStart=/usr/bin/python3 -B $HERE/run_autonomous_development.py
TimeoutStartSec=3600
TimeoutStopSec=30
KillMode=control-group
AllowedCPUs=0-7 10-17
MemoryMax=192G
MemorySwapMax=0
TasksMax=128
NoNewPrivileges=yes
ProtectSystem=full
PrivateTmp=yes
StandardOutput=journal
StandardError=journal
EOF
cat > "$tmp/timer" <<'EOF'
[Unit]
Description=IBIS continuous autonomous development cadence

[Timer]
OnBootSec=3min
OnUnitInactiveSec=10min
Unit=ibis-autonomous-development.service

[Install]
WantedBy=timers.target
EOF
install_once() {
  if sudo test -e "$2"; then
    sudo test ! -L "$2"
    sudo cmp -s "$1" "$2" || { echo "Different existing unit: $2"; return 1; }
  else
    sudo install -o root -g root -m 0644 "$1" "$2"
  fi
}
install_once "$tmp/service" /etc/systemd/system/ibis-autonomous-development.service
install_once "$tmp/timer" /etc/systemd/system/ibis-autonomous-development.timer
sudo systemctl daemon-reload
sudo systemctl enable --now ibis-autonomous-development.timer
sudo systemctl start --no-block ibis-autonomous-development.service
systemctl list-timers ibis-autonomous-development.timer --no-pager
echo "Autonomous worker started; review-only. No per-issue catalog. Old evidence preserved."
