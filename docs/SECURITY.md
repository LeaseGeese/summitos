# Summit OS 2.0: security

What Summit does to protect the computer and the people using it, where each piece lives, and what it
does not cover. Introduced in 2.0.4.

## Firewall (`/usr/local/sbin/summit-firewall`, `summit-firewall.service`)

- Nothing from outside may start a connection to the computer. Replies to connections the computer made
  itself (browsing, updates, AirPlay to a TV) pass as usual.
- A Sharing feature that needs incoming connections opens only its own ports, only while it is on, and
  only to devices on the same network (private IPv4 ranges, IPv6 link-local and unique-local):

  | Feature | Ports | Opened by |
  |---|---|---|
  | Remote Login | TCP 22 | the ssh service being enabled |
  | File Sharing | TCP 445 | the smbd service being enabled |
  | Screen Sharing | TCP 5900 | `summit-connect-agent` via `summit-firewall-helper` |
  | AirPlay Receiver | TCP 7000, 7001, 7100; UDP 6000, 6001, 7011 | same |
  | AirPlay Speakers | UDP 32768–60999 (timing/control replies) | same |
  | Summit Drop | TCP 8765–8774 | `summit-drop` while its window is open |

- Always allowed from the same network: ping (rate-limited), Bonjour (mDNS 5353), answers to this
  computer's own discovery searches (source port 1900 or 5353 to an ephemeral port), DHCP replies.
- Session features are recorded under `/run/summit-firewall/session` (cleared at every start-up).
- Settings → Privacy & Security can switch the firewall off (administrator password); the choice is
  `/etc/summit/firewall-off`.
- Known limits: "same network" includes every private address, so on a public Wi-Fi other guests count as
  the same network for features you switched on. Sharing reached over a global IPv6 address is refused
  (devices fall back to IPv4 or link-local).

## System hardening

- `/etc/sysctl.d/91-summit-security.conf`: no ICMP redirects or source routing, loose reverse-path
  filtering, SYN cookies, IPv6 temporary addresses, kernel pointers and log hidden from programs, ptrace
  limited to a program's own children, unprivileged BPF off, kexec off, perf limited, protected links and
  FIFOs, no core dumps from set-user-ID programs.
- `/etc/security/limits.d/50-summit-nocore.conf`: no crash memory dumps written to disk.
- `/etc/modprobe.d/summit-hardening.conf`: DCCP, SCTP, RDS and TIPC can never be loaded.
- `/etc/ssh/sshd_config.d/50-summit.conf`: no root login, no empty passwords, 4 tries, 30 s to sign in.
- File Sharing answers only same-network addresses and requires signed SMB connections.
- The `root` account is locked; administrators act with their own password.
- AppArmor is on, with the profiles Debian ships for installed programs.
- Debian security updates are installed daily (`unattended-upgrades`, `/etc/apt/apt.conf.d/20summit-auto-upgrades`).

## Signed updates (`summit-update`, `tools/sign.py`)

- `tools/publish.sh` writes `SIGNED`: build number, signing time, update channel (git branch) and, for
  every file under `overlay/` and `hooks/` plus `update.json` and `removed.txt`, its SHA-256 and kind
  (link, program, plain file). It is signed with an Ed25519 key into `SIGNED.sig`.
- Computers hold the public keys in `/etc/summit/update-keys/`. Before touching anything, the updater checks
  the signature, the channel, that every file matches the list exactly (nothing missing, nothing added,
  nothing changed), and that the update is not older than the newest signed update ever installed
  (`/var/lib/summit-update/trust.json`; roll-backs do not lower it).
- A roll-back or failed update never removes the keys or reinstates an older update checker.
- The first update to 2.0.4 arrives before the computer has a key, so it is checked by HTTPS only.
- **Key custody.** The private key is not in this repository. If it is lost, computers refuse every later
  update until someone trusts a new key at each computer: `sudo summit-update trust-key new-key.pem`.
  Keep a backup of the private key offline.

## Kernel (`/usr/local/sbin/summit-kernel`)

- Summit's Wi-Fi and Magic Mouse drivers are prebuilt for exact kernels and there is no compiler on the
  system, so kernels arrive with Summit updates: the update ships the drivers and describes the kernel in
  `/usr/local/lib/summitos/kernel-version` (package name, download locations, SHA-256). The kernel comes
  from Debian through apt, or by direct download checked against that SHA-256 (Debian's security server or
  snapshot.debian.org, which keeps every package).
- A kernel without Summit's Wi-Fi driver is removed (never the running one). Two kernels are kept.

## Secure Boot (from 2.1.1)

- The USB image, and computers installed from it, start through `shim` signed by Microsoft's third-party
  UEFI certificate authority, then GRUB and the kernel signed by Debian (the same chain Debian uses), so PCs
  can keep Secure Boot switched on. The installer runs `summit-grub-install`, which asks `grub-install` for
  this chain on every UEFI computer, whether or not Secure Boot is on at the time.
- With Secure Boot on, the kernel runs in lockdown (integrity) mode and loads only signed modules. Summit's
  two drivers of its own, Broadcom `wl` Wi-Fi and Magic Mouse scrolling, are not signed and don't load then;
  they matter on Macs, which have no Secure Boot of this kind, and on the few PCs with those Broadcom cards
  (Check This Computer explains it when it applies).
- `summit-efi-sync` keeps the drive's fallback boot folder (`EFI/BOOT`) a copy of the newest boot loader, for
  Macs and for firmware that forgets boot entries.
- Computers installed before 2.1.1 keep the boot loader they have.

## Home folder encryption (`/usr/local/sbin/summit-encrypt-home`)

- Per account, opt-in from Settings. Linux's own file encryption (fscrypt, AES-256-XTS for contents,
  AES-256-CTS for names), unlocked at sign-in by the login password through `pam_fscrypt`, which also
  re-wraps the key when the password is changed.
- A 24-character recovery key (about 120 bits) is created and shown once. It unlocks the home folder if
  the password is lost or reset by someone else. Unlocking with it is a command-line task today:
  `sudo fscrypt unlock ~USER --unlock-with=/:<recovery protector id>`.
- Steps: check the password and PAM setup → create the empty encrypted folder and recovery key → sign the
  person out → copy with `rsync -aHAX` → verify every file's contents → swap folders → lock → the first
  sign-in must unlock it by itself → only then is the original overwritten with zeros, deleted and
  trimmed. `summit-encrypt-home undo USER` goes back while the original is still there.
- After a power cut, `summit-encrypt-recover.service` (before sign-in is possible) puts the original back
  or removes the partial copy.
- It also switches memory to compressed memory in RAM only and removes the swap file from the drive
  (`summit-memory`, which keeps it that way while any home folder is encrypted), and turns off automatic sign-in
  for that account.
- Known limits: files deleted before encryption may still be recoverable from the drive. While someone is
  signed in, their files are readable by programs running as them and by administrators, as on any system.
  The key stays loaded after signing out until the computer is restarted.
