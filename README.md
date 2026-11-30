# Summit OS

**A calm, Mac-like desktop that gives older computers a second life.**

Summit OS is a complete operating system for 64-bit PCs and Intel Macs. It is built on Debian 13, starts
quickly, and looks and feels at home to anyone who has used a Mac: a menu bar, a Dock, Search, Apps and a
Control Center, with glass that picks up your wallpaper. It was made on, and for, a 2014 iMac that was too
good to throw away.

![Summit OS: Personalize in Settings, on the Desert wallpaper](https://raw.githubusercontent.com/LeaseGeese/summitos/gh-pages/img/personalize.jpg)

**[Download Summit OS](https://leasegeese.github.io/summitos/)** ·
[Install guide](docs/INSTALL.md) ·
[Releases](https://github.com/LeaseGeese/summitos/releases) ·
[Report a problem](https://github.com/LeaseGeese/summitos/issues)

## What you need

| | |
|---|---|
| Processor | Any 64-bit Intel or AMD processor |
| Memory | 2 GB at least, 4 GB or more recommended |
| Drive | 12 GB at least; an SSD makes the biggest difference on an older computer |
| Macs | Most Intel Macs made before 2018. Macs with Apple's T2 chip (most 2018–2020 models) and Apple Silicon Macs can't run Summit |
| PCs | UEFI or BIOS, with Secure Boot on or off |

Not sure? Start Summit from a USB stick without installing anything: its Welcome window checks the computer
and says in plain words what works and what doesn't (it's also in Apps, as **Check This Computer**).

## What's in it

- **Make it yours.** Your picture and name on the sign-in screen, Light, Dark or Auto at sunset, an accent
  colour that can follow your wallpaper, and night versions of your own photos (Settings → Personalize).
- **Smooth, unhurried motion.** Windows, menus and the Dock glide in and settle. Calm, Balanced, Brisk or Reduced.
- **Made for the computer you have.** Compressed memory first, then the drive for what is used least, so a
  few gigabytes go further. Summit runs only what it uses.
- **Search, Apps and Control Center** with the keys you know (⌘ is the Windows key on a PC keyboard).
- **The Summit Store** for apps from Flathub, each in its own sandbox.
- **Works with your Mac.** File Sharing in Finder, AirPlay to Summit's screen, Time Machine backups to
  Summit, Screen Sharing and keyboard sharing (Settings → Sharing).
- **Private and secure by default.** A firewall that refuses incoming connections, home folders encrypted
  with your password if you choose, Debian's security fixes installed every day, and Summit updates that are
  signed and checked before anything is installed. Summit collects nothing about you.
- **Updates that can be undone.** Summit looks for updates by itself and tells you when one is ready (or
  installs it for you, if you switch that on). Any update can be rolled back in Settings → Software Update.

## Good to know

- Summit's own apps are in English for now. The installer offers other keyboard layouts and time zones.
- NVIDIA graphics use the open-source driver: fine for the desktop on older cards, slower on recent ones.
- A few Broadcom Wi-Fi cards (common in Macs and some older laptops) need Secure Boot switched off on PCs.
- The FaceTime HD camera in 2013–2015 Macs has no driver yet; USB webcams work.
- Installing erases the drive you choose. Keep Windows or macOS by installing Summit on a second drive.

## How Summit is made

| Path | What it is |
|---|---|
| `overlay/` | Every Summit file, laid out like the system (`overlay/usr/local/bin/…` → `/usr/local/bin/…`) |
| `build/v2/` | Builds the USB image from Debian 13: `packages.txt` lists every package and why it is there |
| `hooks/` | Run after each update: `post-install.sh` as the administrator, `user.sh` once in each account |
| `update.json` | The current version, build number and release notes |
| `SIGNED`, `SIGNED.sig` | The signed list of every file in an update |
| `tools/` | Signing, publishing and releasing (see [docs/RELEASING.md](docs/RELEASING.md)) |
| `design/` | Generators for the icons, wallpapers and window buttons |
| `docs/` | [Install guide](docs/INSTALL.md), [Security](docs/SECURITY.md), [Releasing](docs/RELEASING.md) |

This repository is also Summit's update server. Installed computers check it every few hours: the
`summit-2` branch is what everyone gets, `summit-2-beta` gets each version first. An update is installed only
when its files match a list signed with Summit's Ed25519 key, whose public half is
[`overlay/etc/summit/update-keys/summit-2026.pem`](overlay/etc/summit/update-keys/summit-2026.pem).

To build the USB image yourself on Debian or Ubuntu (as root, about 15 GB free):

```
sudo apt install debootstrap squashfs-tools xorriso dosfstools mtools
sudo build/v2/build-live.sh /var/tmp/summit-build
```

## Helping out

Found something that doesn't work? Open **Check This Computer**, press **Copy Details**, and paste it into a
[new issue](https://github.com/LeaseGeese/summitos/issues/new) with what you expected to happen.

## Licence

Summit OS's own code, settings and artwork are free software under the
[GNU General Public License, version 3 or later](LICENSE). Everything else in the system comes from Debian
packages under their own licences; the wallpapers' photographers and licences are listed in
[CREDITS](overlay/usr/share/backgrounds/summitos/CREDITS).

Summit OS is an independent project, built from Debian packages but not made or endorsed by Debian, and not
affiliated with Apple Inc. Mac, iMac, MacBook, AirPlay, Time Machine and Finder are trademarks of Apple Inc.,
named here only to say what Summit works with.
