#!/usr/bin/env bash
# Explicit owner installation of an approved immutable pack catalog, never generic sudo.
set -euo pipefail
umask 077
test "$(id -un)" = blackmarket
BASE="$HOME/llm-benchmark.r4fQz399"
HERE="$(cd "$(dirname "$0")" && pwd -P)"
test "$HERE" = "$BASE/development-continuous-bc/scripts/coder-tools"
for n in fbm-coder-19 owner-task-dispatch; do test -f "$BASE/$n/PAUSED"; done
test -f "$BASE/development-discovery/INTAKE_ENABLED"
test ! -e "$BASE/development-discovery/PAUSED"
test "$(getenforce)" = Enforcing
tmp=$(mktemp -d "$BASE/.qualified-install.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
# BB must have closed successfully before switching timers.
python3 - "$BASE/model-lab-development-bb-fbm270/summary.json" <<'PY2'
import json,sys
d=json.load(open(sys.argv[1]))
assert d["stage"]=="BB" and d["completed"] is True and d["state"]=="awaiting_review"
assert d["verified_repairs"]==d["expected_repairs"]==2 and d["production_modified"] is False
assert d["deployment_authorized"] is False and d["unattended"] is True
print("BB closure: PASS")
PY2
test "$(systemctl show ibis-qualified-development.service -p ActiveState --value)" = inactive
if systemctl list-units --all --no-legend --plain --state=active,activating,deactivating,failed 'ibis-development-*.service' | grep -q '[^[:space:]]'; then
  echo "Existing wave must be reconciled first" >&2; exit 1
fi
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
printf '%s\n' 'blackmarket ALL=(root) NOPASSWD: /usr/local/libexec/ibis-development-queue-wave ""' > "$tmp/sudoers"
sudo visudo -cf "$tmp/sudoers"
if sudo test -e /var/lib/ibis-development-queue-wave; then
  test "$(sudo stat -c '%u:%g:%a:%F' /var/lib/ibis-development-queue-wave)" = '0:0:700:directory'
else
  sudo install -d -o root -g root -m 0700 /var/lib/ibis-development-queue-wave
fi
# Root trust is explicit: seed runtime hashes from the same sealed U runtime used by BB.
U="$BASE/model-lab-07d-g-ij-tdd-u.EgEibbGn"
(cd "$U" && sha256sum -c workflow.sha256 >/dev/null && sha256sum -c runtime.sha256 >/dev/null)
python3 - "$U" "$tmp/catalog.json" <<'PY2'
import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1])
pins={n:hashlib.sha256((root/"bin"/n).read_bytes()).hexdigest() for n in ("wave.py","review.py","stream_decoder.py")}
pathlib.Path(sys.argv[2]).write_text(json.dumps({"schema":1,"runtime_pins":pins,"entries":[]},indent=2)+"\n")
PY2
if sudo test -e /etc/ibis-development-queue; then
  test "$(sudo stat -c '%u:%g:%a:%F' /etc/ibis-development-queue)" = '0:0:755:directory'
else
  sudo install -d -o root -g root -m 0755 /etc/ibis-development-queue
fi
# Never erase an owner's existing approval catalog.
if ! sudo test -e /etc/ibis-development-queue/catalog.json; then
  sudo install -o root -g root -m 0644 "$tmp/catalog.json" /etc/ibis-development-queue/catalog.json
fi
install_once "$HERE/queue-wave-root.py" /usr/local/libexec/ibis-development-queue-wave 0755
# Validate complete sudoers configuration after installing the exact no-argument grant.
install_once "$tmp/sudoers" /etc/sudoers.d/ibis-development-queue-wave 0440
sudo visudo -c
printf '%s' '{"action":"probe"}' | sudo -n /usr/local/libexec/ibis-development-queue-wave
cat > "$tmp/service" <<EOF
[Unit]
Description=IBIS approved development queue dispatcher
After=docker.service network-online.target
Wants=network-online.target
ConditionPathExists=$BASE/development-discovery/INTAKE_ENABLED
ConditionPathExists=!$BASE/development-discovery/PAUSED
ConditionPathExists=!$BASE/development-qualified-queue/PAUSED

[Service]
Type=oneshot
User=blackmarket
WorkingDirectory=$HERE
Environment=HOME=$HOME
UnsetEnvironment=PYTHONOPTIMIZE PYTHONPATH PYTHONHOME
UMask=0077
ExecStart=/usr/bin/python3 -B $HERE/run_development_queue.py --dispatch
TimeoutStartSec=3600
KillMode=control-group
StandardOutput=journal
StandardError=journal
EOF
cat > "$tmp/timer" <<'EOF'
[Unit]
Description=IBIS approved development queue cadence

[Timer]
OnCalendar=*:0/5
Persistent=true
Unit=ibis-development-queue.service

[Install]
WantedBy=timers.target
EOF
install_once "$tmp/service" /etc/systemd/system/ibis-development-queue.service 0644
install_once "$tmp/timer" /etc/systemd/system/ibis-development-queue.timer 0644
rm -rf -- "$tmp"
trap - EXIT
sudo systemctl daemon-reload
# Read-only inventory before enabling the replacement timer.
python3 -B "$HERE/run_development_queue.py"
sudo systemctl start ibis-development-queue.service
sudo systemctl enable --now ibis-development-queue.timer
sudo systemctl disable --now ibis-qualified-development.timer

sudo journalctl -u ibis-development-queue.service -n 60 --no-pager -o cat
systemctl list-timers ibis-development-queue.timer --no-pager
echo "Continuous qualified queue: ACTIVE (only approved packs will execute)"
