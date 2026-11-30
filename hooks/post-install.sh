#!/bin/bash
# Runs as root after an update's files are installed (every update, so keep it idempotent).
# Environment: SUMMIT_FROM_BUILD, SUMMIT_TO_BUILD, SUMMIT_LIVE (1 in the USB live session)
set -u
systemctl enable --now summit-update.timer >/dev/null 2>&1 || true
systemctl --global enable summit-update-watch.path >/dev/null 2>&1 || true
# the update timer: every half hour, plus every 2 minutes in Live testing mode (1.25.0; was always 2 minutes).
# The timer is not restarted: it picks the change up from the reload, and a restart would fire it at once.
LIVE_D=/etc/systemd/system/summit-update.timer.d; LIVE_T='[Timer]\nOnUnitActiveSec=2min\nAccuracySec=15s\n'
if python3 -c 'import json,sys; sys.exit(0 if json.load(open("/etc/summit/update.json")).get("live") else 1)' 2>/dev/null; then
  if [ "$(cat $LIVE_D/live.conf 2>/dev/null)" != "$(printf "$LIVE_T")" ]; then
    mkdir -p $LIVE_D; printf "$LIVE_T" > $LIVE_D/live.conf; systemctl daemon-reload >/dev/null 2>&1 || true
  fi
elif [ -f $LIVE_D/live.conf ]; then
  rm -f $LIVE_D/live.conf; systemctl daemon-reload >/dev/null 2>&1 || true
fi
# performance tuning at every start (CPU and GPU clock floors on older Intel chips)
systemctl enable summit-tune.service >/dev/null 2>&1 || true
systemctl start summit-tune.service >/dev/null 2>&1 || true
# the startup disk turned out to be an SSD: the app preloader only wastes memory there
/usr/local/lib/summitos/root-is-rotational || systemctl stop preload.service >/dev/null 2>&1 || true
# fully preemptible kernel: the desktop stays responsive while something heavy runs (applies after restart)
if [ "${SUMMIT_LIVE:-0}" != 1 ] && [ -f /boot/grub/grub.cfg ] && ! grep -q "preempt=full" /boot/grub/grub.cfg; then
  update-grub >/dev/null 2>&1 || true
fi
# Magic Mouse driver with USB-C Magic Mouse support (Linux 6.16 backport), rebuilt automatically for new kernels
MM=summit-magicmouse; MMV=6.16
if [ "${SUMMIT_LIVE:-0}" != 1 ] && [ -d /usr/src/$MM-$MMV ] && command -v dkms >/dev/null; then
  if ! dkms status -m $MM -v $MMV -k "$(uname -r)" 2>/dev/null | grep -q installed; then
    dkms status -m $MM -v $MMV 2>/dev/null | grep -q . || dkms add -m $MM -v $MMV >/dev/null 2>&1
    if dkms install -m $MM -v $MMV >/dev/null 2>&1; then
      modprobe -r hid_magicmouse 2>/dev/null; modprobe hid_magicmouse 2>/dev/null || true
    fi
  fi
fi
# Magic Mouse options (/usr/lib/modprobe.d/summit-magicmouse.conf) for a driver that is already loaded
for kv in emulate_3button=N scroll_acceleration=Y; do
  f=/sys/module/hid_magicmouse/parameters/${kv%%=*}; [ -w "$f" ] && echo "${kv#*=}" > "$f" 2>/dev/null || true
done
# Bluetooth: quicker reconnects for mice, keyboards and trackpads (see bluetooth-setup)
if [ "$(/usr/local/lib/summitos/bluetooth-setup 2>/dev/null)" = changed ]; then
  systemctl try-restart bluetooth.service >/dev/null 2>&1 || true
fi
# touch surfaces readable for gestures (applies to devices already connected too)
udevadm control --reload >/dev/null 2>&1 || true
udevadm trigger --action=change --subsystem-match=input >/dev/null 2>&1 || true
# momentum scrolling sends its glide through a virtual scroll device (see 72-summit-uinput.rules)
modprobe uinput >/dev/null 2>&1 || true
udevadm trigger --action=change --sysname-match=uinput >/dev/null 2>&1 || true
# Summit icon themes (2.0.4: light menu bar uses dark status icons, so the network icon is visible)
python3 /usr/local/lib/summitos/make-icon-themes >/dev/null 2>&1 || true
for t in /usr/share/icons/Summit-*; do [ -f "$t/index.theme" ] && gtk-update-icon-cache -q -f "$t" >/dev/null 2>&1; done
# ---------------------------------------------------------------- 2.0.4: security
systemctl daemon-reload >/dev/null 2>&1 || true
# kernel and network hardening (/etc/sysctl.d/91-*, 92-*), and the faster connection handling it names
modprobe tcp_bbr >/dev/null 2>&1 || true
sysctl -q --system >/dev/null 2>&1 || true
# the firewall: on at every start-up from now on, and right away
systemctl enable summit-firewall.service >/dev/null 2>&1 || true
systemctl restart summit-firewall.service >/dev/null 2>&1 || true
# home folder encryption finishes its work at start-up if the power was cut in the middle
systemctl enable summit-encrypt-recover.service summit-encrypt-watch.service >/dev/null 2>&1 || true
# File Sharing set up before 2.0.4: answer only devices on the same network, and only signed connections
if [ -f /etc/samba/smb.conf ] && grep -q '^   map to guest = never' /etc/samba/smb.conf && ! grep -q '^   hosts allow' /etc/samba/smb.conf; then
  sed -i 's|^   map to guest = never$|   map to guest = never\n   hosts allow = 127.0.0.0/8 10.0.0.0/8 172.16.0.0/12 192.168.0.0/16 169.254.0.0/16 fe80::/10 fc00::/7\n   hosts deny = ALL\n   server signing = mandatory|' /etc/samba/smb.conf
  systemctl try-reload-or-restart smbd >/dev/null 2>&1 || true
fi
# Remote Login limits (/etc/ssh/sshd_config.d/50-summit.conf), if it is switched on
systemctl try-reload-or-restart ssh >/dev/null 2>&1 || true
# nobody signs in as the all-powerful "root" account directly; administrators use their own password
passwd -S root 2>/dev/null | awk '{print $2}' | grep -q '^P$' && passwd -l root >/dev/null 2>&1
# Debian's daily security fixes (/etc/apt/apt.conf.d/20summit-auto-upgrades)
systemctl enable --now apt-daily.timer apt-daily-upgrade.timer >/dev/null 2>&1 || true
# program confinement: load the AppArmor profiles that came with the system's programs
systemctl enable apparmor.service >/dev/null 2>&1 && systemctl start apparmor.service >/dev/null 2>&1 || true
# kernels: fetch the newer kernel this update brings drivers for, and keep kernels and drivers together
[ "${SUMMIT_LIVE:-0}" = 1 ] || /usr/local/sbin/summit-kernel install >/dev/null 2>&1 || true
# ---------------------------------------------------------------- 2.0.5
# "About This iMac" becomes "About This Mac" or "About This Computer" on other computers
[ "${SUMMIT_LIVE:-0}" = 1 ] || python3 /usr/local/lib/summitos/device-names >/dev/null 2>&1 || true
# ---------------------------------------------------------------- 2.1.1: beta channel
# Summit is public from 2.1.1. Computers that ran it before then are the maintainer's own, and they become the
# beta channel: they get each new version first, before it is released to everyone (Settings → Software Update →
# Beta updates). Computers installed from a public USB image (2.1.1 or later) stay on the main channel.
# (summit-update is busy installing this very update and holds its lock, so the setting is written here directly)
if [ "${SUMMIT_FROM_BUILD:-0}" -gt 0 ] && [ "${SUMMIT_FROM_BUILD:-0}" -le 20100 ] && [ ! -e /var/lib/summit-update/beta-210 ]; then
  if python3 - <<'PY'
import json, os
p = "/etc/summit/update.json"
c = json.load(open(p))
if c.get("branch") == "summit-2":
    c["branch"] = "summit-2-beta"
    with open(p + ".tmp", "w") as f: json.dump(c, f, indent=2)
    os.chmod(p + ".tmp", 0o644); os.replace(p + ".tmp", p)
    print("summit: this computer now gets beta updates (Settings → Software Update → Beta updates)")
PY
  then touch /var/lib/summit-update/beta-210; fi
fi

# ---------------------------------------------------------------- 2.1.0: memory
# compressed memory first, then the SSD for what is used least (summit-memory, from the next start-up on; this
# update asks for a restart). zram still starts first at every boot and is the fallback whenever the drive can't
# be used, so going back to an older update keeps compressed memory working.
systemctl daemon-reload >/dev/null 2>&1 || true
systemctl enable summit-memory.service >/dev/null 2>&1 || true
# make sure the drive starts on a Mac through the generic "EFI Boot" path (fixes 1.0–1.21 installs)
[ "${SUMMIT_LIVE:-0}" = 1 ] || /usr/local/sbin/summit-efi-sync || true
exit 0
