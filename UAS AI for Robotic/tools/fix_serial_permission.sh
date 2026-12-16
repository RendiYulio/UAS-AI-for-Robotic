#!/usr/bin/env bash
# Grant the current user access to the Arduino serial port (CH340 / ttyUSB0).
# Run once with:  sudo bash tools/fix_serial_permission.sh
set -e

USER_NAME="${SUDO_USER:-$USER}"

echo "[1/3] Adding '$USER_NAME' to the 'dialout' group..."
usermod -aG dialout "$USER_NAME"

echo "[2/3] Installing udev rule for CH340 (1a86:7523)..."
cat > /etc/udev/rules.d/99-arduino-ch340.rules <<'RULE'
SUBSYSTEM=="tty", ATTRS{idVendor}=="1a86", ATTRS{idProduct}=="7523", MODE="0666", GROUP="dialout"
RULE

echo "[3/3] Reloading udev rules..."
udevadm control --reload-rules || true
udevadm trigger || true

# Apply immediately to the currently connected device (until next replug).
for port in /dev/ttyUSB* /dev/ttyACM*; do
    [ -e "$port" ] && chmod 666 "$port"
done

echo "Done. If access is still denied, log out and log back in (or reboot)."
