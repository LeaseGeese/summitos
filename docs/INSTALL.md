# Installing Summit OS

You need the computer you want to install on, a USB stick of 8 GB or more (it will be erased), and about
half an hour. You can try Summit from the stick first: nothing on the computer changes until you install.

## 1. Download

Get `SummitOS-<version>-amd64.iso` from the [download page](https://leasegeese.github.io/summitos/) or the
[latest release](https://github.com/LeaseGeese/summitos/releases/latest). It is about 1.2 GB.

Checking the download is optional, but it tells you the file arrived whole and really came from Summit.
Download `SHA256SUMS` and `SHA256SUMS.sig` from the same release, then:

| On | Run, in the folder with the downloads | You should see |
|---|---|---|
| Mac | `shasum -a 256 -c SHA256SUMS` | `SummitOS-…-amd64.iso: OK` |
| Windows (PowerShell) | `Get-FileHash .\SummitOS-*-amd64.iso` | the same long number as in `SHA256SUMS` |
| Linux | `sha256sum -c SHA256SUMS` | `SummitOS-…-amd64.iso: OK` |

To check the signature (OpenSSL 3, on a Mac with Homebrew's `openssl`, or any Linux), save
[Summit's public key](../overlay/etc/summit/update-keys/summit-2026.pem) as `summit-2026.pem` and run
`openssl pkeyutl -verify -pubin -inkey summit-2026.pem -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig`.
It answers `Signature Verified Successfully`.

## 2. Put it on a USB stick

Copying the file onto the stick is not enough: it has to be *written* to it, which erases the stick.

- **Any computer:** [balenaEtcher](https://etcher.balena.io/). Flash from file, pick the stick, Flash.
- **Windows:** [Rufus](https://rufus.ie/). Pick the stick and the file, press Start, and when Rufus asks how
  to write the image, choose **DD Image mode**.
- **Mac, in Terminal:** run `diskutil list` and find the stick (for example `/dev/disk4`, check the size), then
  `diskutil unmountDisk /dev/disk4` and `sudo dd if=SummitOS-2.1.1-amd64.iso of=/dev/rdisk4 bs=4m`.
  Using the wrong disk number erases that disk, so check twice.
- **Linux:** GNOME Disks → the stick → ⋮ → Restore Disk Image, or
  `sudo dd if=SummitOS-2.1.1-amd64.iso of=/dev/sdX bs=4M status=progress oflag=sync`.

## 3. Start the computer from the stick

**Mac:** plug the stick in, restart, and hold the **Option (⌥)** key until the startup disks appear. Choose
**EFI Boot**.

**PC:** plug the stick in, restart, and press the boot menu key while the maker's logo shows. Common keys:

| Maker | Key | | Maker | Key |
|---|---|---|---|---|
| Dell | F12 | | Acer | F12 |
| Lenovo | F12 (ThinkPad: F12 or Enter) | | ASUS | F8 or Esc |
| HP | Esc, then F9 | | MSI | F11 |
| Toshiba | F12 | | Samsung | F2 or Esc |

From Windows 10 or 11 you can also go to Settings → System → Recovery → Advanced startup → Restart now →
Use a device.

**Secure Boot:** Summit starts with Secure Boot on, using the Microsoft-signed boot loader that Debian uses.
If the computer still refuses the stick, look in its firmware settings for **Allow Microsoft 3rd Party UEFI
CA** (some laptops sold with Windows 11 have it off) and switch it on, or switch Secure Boot off.

The startup menu offers **Try Summit OS**, **safe graphics** (for a black or scrambled screen) and **run from
memory** (copies Summit into memory so the stick can be removed; needs 4 GB or more).

## 4. Try it

Summit runs from the stick. The first window, **Welcome to Summit**, checks the computer and tells you what
works here: graphics, Wi-Fi, sound, Bluetooth, the battery and the drives. Connect to Wi-Fi from the menu bar,
open a few apps, try Search (⌘ Space, or Windows key + Space on a PC keyboard). Anything you save is gone
when the computer restarts.

## 5. Install

Double-click **Install Summit OS** on the desktop (or choose it at the end of the Welcome window).

1. Summit shows the drives in this computer and recommends one, preferring an SSD. If the computer also has
   an internal hard drive, it can keep that drive out of the installer's reach while you install.
2. The installer asks for your location, keyboard, the drive (**Erase disk**: check that it is the drive you
   meant), and your name and password.
3. Installing takes 10 to 20 minutes. Restart when it says so, and take the stick out.

After you sign in, Settings → Privacy & Security can encrypt your home folder with your password, and
Settings → Software Update shows Summit's updates.

### Keeping Windows or macOS

Summit installs on a whole drive. To keep another system, install Summit on a second drive: a second internal
drive, or an external USB SSD (on an older iMac, a USB 3 SSD is much faster than its internal hard drive).
Then choose at startup: on a Mac, hold Option; to make Summit the Mac's default, hold **Control** while you
click **EFI Boot**. On a PC, use the boot menu key or the firmware's boot order.

## If something goes wrong

| What happens | Try |
|---|---|
| The stick isn't in the boot list | Write it again with Etcher, or Rufus in DD mode. Try another USB port. On a PC, switch off "Fast Boot" in the firmware settings |
| "Secure Boot violation" or similar | See Secure Boot above, or switch Secure Boot off |
| Black or scrambled screen | Choose **safe graphics** in the startup menu |
| No Wi-Fi on a PC with a Broadcom card | Switch Secure Boot off in the firmware settings (Check This Computer says so when this applies) |
| The computer starts its old system after installing | Choose the new drive in the boot menu (Mac: Option key, **EFI Boot**) |

Still stuck? Start from the stick, open **Check This Computer**, press **Copy Details**, and paste it into a
[new issue](https://github.com/LeaseGeese/summitos/issues/new) with what happened.

## What Summit can't run on

- 32-bit computers (Summit needs a 64-bit processor).
- Apple Silicon Macs (M1 and later), and Intel Macs with Apple's T2 chip (most 2018–2020 models).
- Computers with less than 2 GB of memory or a drive smaller than 12 GB.
