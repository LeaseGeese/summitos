# Releasing Summit OS

Summit reaches people two ways: **updates**, which installed computers fetch from this repository, and the
**USB image**, which new people download from a GitHub release. Both are signed with Summit's Ed25519 key.

## What you need

- The signing key, `~/.summit-sign-key.pem` (or `SUMMIT_SIGN_KEY=/path/to/key.pem`). It never goes into
  this repository. Its public half is `overlay/etc/summit/update-keys/summit-2026.pem`; every installed
  computer has it. Keep a backup of the private key somewhere safe and offline: without it, no installed
  computer will accept another update.
- Permission to push to the repository: plain git credentials, or a token in `~/.summit-gh-token`
  (`SUMMIT_TOKEN_FILE` to put it elsewhere), which is used for the push and never written to git's settings.
- Optionally `~/.summit-commit-trailer`: extra lines added to every release commit.

## Updates: beta first, then everyone

| Branch | Who gets it |
|---|---|
| `summit-2-beta` | Computers with **Beta updates** switched on (Settings → Software Update). The maintainer's own computers are here |
| `summit-2` | Everyone else, including every computer installed from a USB image |

1. Make the change under `overlay/` (files as they appear on the computer). When installed computers need a
   one-time step, add it to `hooks/post-install.sh` (as the administrator, gets `SUMMIT_FROM_BUILD` and
   `SUMMIT_TO_BUILD`) or `hooks/user.sh` (once in each account). Files that installed computers should lose go
   in `removed.txt`.
2. Publish to beta:
   ```
   tools/publish.sh "What changed, as people will read it" ["Another change" ...]
   ```
   This counts the version up (2.1.1 → 2.1.2; `--minor` for 2.2.0), records the notes, checks every script
   compiles, signs the files for `summit-2-beta`, commits and pushes. Add `--reboot` when people should
   restart afterwards (kernel or driver changes); otherwise signing out and in is enough.
3. Try it on a beta computer. Beta computers check every 6 hours; **Check Now** in Software Update fetches
   it straight away, and **Live testing** checks every 2 minutes.
4. Release it to everyone:
   ```
   tools/promote.sh
   ```
   It refuses unless this checkout is exactly what the beta channel has, then signs the same files for
   `summit-2` and pushes.

An urgent fix can go to both at once with `tools/publish.sh --everyone "…"` (beta, then promoted).

Why it is safe: a signature names its channel, so a beta update is refused by computers on the main channel,
and the other way round. A computer refuses any update whose files don't match the signed list, and any
signed update older than the newest one it has installed, so an old update can't be replayed to undo a fix.
Never rewrite the history of `summit-2` or `summit-2-beta` (no force-pushes).

## The USB image

Build it after a version has been promoted, so the image and the update channel agree.

1. On Debian 13 or Ubuntu 24.04, as root, with about 15 GB free:
   ```
   sudo apt install debootstrap squashfs-tools xorriso dosfstools mtools
   sudo build/v2/build-live.sh /var/tmp/summit-build
   ```
   The image is named after `update.json`'s version: `/var/tmp/summit-build/SummitOS-2.1.1-amd64.iso`. It starts
   on BIOS PCs, on UEFI PCs with or without Secure Boot (Microsoft-signed shim, Debian-signed GRUB and kernel),
   and on Macs. Reusing the same folder later is much faster: only what changed is fetched again. After
   changing only how the image starts (`build/v2/iso/boot`), `SUMMIT_REPACK=1` remakes the image around the
   system already packed there, in a minute or two.
2. Try it in a virtual machine (QEMU and OVMF from Debian's or Ubuntu's `qemu-system-x86` and `ovmf`):
   ```
   # UEFI with Secure Boot on (Microsoft's keys enrolled)
   cp /usr/share/OVMF/OVMF_VARS_4M.ms.fd vars.fd
   qemu-system-x86_64 -machine q35,smm=on -m 4096 -smp 2 \
     -global driver=cfi.pflash01,property=secure,value=on \
     -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.secboot.fd \
     -drive if=pflash,format=raw,file=vars.fd -cdrom SummitOS-2.1.1-amd64.iso
   # BIOS
   qemu-system-x86_64 -m 4096 -smp 2 -cdrom SummitOS-2.1.1-amd64.iso
   ```
3. Checksums and their signature:
   ```
   tools/sign-iso.sh /var/tmp/summit-build/SummitOS-2.1.1-amd64.iso
   ```
   writes `SHA256SUMS` and `SHA256SUMS.sig` next to the image and checks them.
4. On GitHub: **Releases → Draft a new release**. Tag `v2.1.1` on branch `summit-2`, title
   `Summit OS 2.1.1`, the release notes from `update.json`, and attach the `.iso`, `SHA256SUMS` and
   `SHA256SUMS.sig` (GitHub takes files up to 2 GB). Publish.

## The website

The download page is the `gh-pages` branch (Settings → Pages → Deploy from a branch → `gh-pages`, `/ (root)`).
It asks GitHub for the latest release when it opens, so a new release appears on it by itself; the version
written into `index.html` is only what shows if that request fails, so update it now and then.
