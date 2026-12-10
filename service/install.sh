#!/usr/bin/env bash
#
# Set Weather Or Not up to run by itself.
#
#   ./install.sh              the daemon (survives logout) + autostart the app
#   ./install.sh --daemon     the daemon only
#   ./install.sh --autostart  autostart the windowed app only
#   ./install.sh --uninstall  take both back out
#
# Nothing is installed system-wide and nothing needs sudo: it is all under
# your own home directory.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP="$(cd "$HERE/../desktop" && pwd)/weatherornot.py"
PYTHON="$(command -v python3 || true)"

UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
UNIT="$UNIT_DIR/weatherornot.service"
AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
AUTOSTART="$AUTOSTART_DIR/weatherornot.desktop"

say() { printf '  %s\n' "$*"; }
head2() { printf '\n== %s ==\n' "$*"; }

# systemctl being on PATH is not the same as a usable user bus - inside a
# container, or over a bare ssh session, the binary is there and the bus
# isn't. Ask the bus itself.
have_user_systemd() {
  command -v systemctl >/dev/null 2>&1 &&
    systemctl --user show-environment >/dev/null 2>&1
}

check() {
  if [ -z "$PYTHON" ]; then
    echo "python3 isn't on PATH. Install it and try again." >&2
    exit 1
  fi
  if [ ! -f "$APP" ]; then
    echo "Can't find $APP - run this from inside the repo." >&2
    exit 1
  fi
  chmod +x "$APP" 2>/dev/null || true
}

install_daemon() {
  head2 "Alarm daemon"
  if ! have_user_systemd; then
    say "No systemd user session reachable here, so skipping the service."
    say "You can still run the daemon yourself:"
    say "    $APP --daemon"
    return
  fi
  mkdir -p "$UNIT_DIR"
  sed -e "s|__PYTHON__|$PYTHON|g" -e "s|__APP__|$APP|g" \
      "$HERE/weatherornot.service" > "$UNIT"
  say "wrote $UNIT"
  systemctl --user daemon-reload
  systemctl --user enable --now weatherornot.service
  say "enabled and started"

  # Without lingering, the user manager is torn down at logout and the
  # daemon goes with it - which defeats the point.
  if command -v loginctl >/dev/null 2>&1; then
    if loginctl show-user "$USER" -p Linger 2>/dev/null | grep -q 'Linger=yes'; then
      say "lingering is already on, so it survives logout"
    else
      say ""
      say "To keep it running after you log out, lingering has to be on."
      say "That one step does need sudo:"
      say "    sudo loginctl enable-linger $USER"
    fi
  fi
}

install_autostart() {
  head2 "Autostart the app at login"
  mkdir -p "$AUTOSTART_DIR"
  sed -e "s|__PYTHON__|$PYTHON|g" -e "s|__APP__|$APP|g" \
      "$HERE/weatherornot.desktop" > "$AUTOSTART"
  say "wrote $AUTOSTART"
}

uninstall() {
  head2 "Removing"
  if have_user_systemd; then
    systemctl --user disable --now weatherornot.service 2>/dev/null || true
  fi
  rm -f "$UNIT" "$AUTOSTART"
  if have_user_systemd; then
    systemctl --user daemon-reload 2>/dev/null || true
  fi
  say "service and autostart entry removed"
  say "your alarms and settings are untouched, in ~/.config/weatherornot/"
}

status() {
  head2 "Where things stand"
  if have_user_systemd && [ -f "$UNIT" ]; then
    systemctl --user --no-pager --lines=0 status weatherornot.service \
      2>/dev/null | sed 's/^/  /' || true
    say ""
    say "Follow the log with:  journalctl --user -u weatherornot -f"
  fi
  say "Alarms and settings:  ${XDG_CONFIG_HOME:-$HOME/.config}/weatherornot/"
  say "Open the app with:    $APP"
}

check
case "${1:---all}" in
  --all)       install_daemon; install_autostart; status ;;
  --daemon)    install_daemon; status ;;
  --autostart) install_autostart; status ;;
  --uninstall) uninstall ;;
  -h|--help)   sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//' ;;
  *) echo "Unknown option: $1  (try --help)" >&2; exit 2 ;;
esac
