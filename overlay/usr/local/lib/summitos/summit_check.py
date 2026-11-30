"""summit_check: is this computer ready for Summit?

The first thing the USB (live) system shows, and Apps → Check This Computer on an installed one. It looks at
what decides how well Summit runs here: processor, memory, drives, graphics, Wi-Fi, sound, Bluetooth, camera,
battery and how the computer starts (UEFI, Secure Boot), and says in plain words what works and what won't.
It only reads: nothing is changed and nothing leaves the computer (Copy Details puts a text on the clipboard,
for a bug report the person writes themselves).
"""
import glob, json, math, os, re, shlex, subprocess, threading, time
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib, Gio, Pango
import summit_device

GOOD, NOTE, PROBLEM, INFO = "good", "note", "problem", "info"
GIB = 1024 ** 3
ISSUES_URL = "https://github.com/LeaseGeese/summitos/issues"

def read(path, default=""):
    try:
        with open(path) as f: return f.read().strip()
    except OSError: return default

def run(*args, timeout=6):
    try: return subprocess.run(list(args), capture_output=True, text=True, timeout=timeout).stdout
    except Exception: return ""

LIVE = any(k in read("/proc/cmdline") for k in ("boot=live", "boot=casper"))

# ---------------------------------------------------------------- hardware, as the system sees it
VENDORS = {"8086": "Intel", "1002": "AMD", "1022": "AMD", "10de": "NVIDIA", "14e4": "Broadcom", "10ec": "Realtek",
           "168c": "Qualcomm Atheros", "1969": "Qualcomm Atheros", "17cb": "Qualcomm", "14c3": "MediaTek", "1814": "Ralink",
           "106b": "Apple", "15ad": "VMware", "1af4": "Virtio", "1234": "QEMU", "80ee": "VirtualBox", "1b36": "QEMU",
           "11ab": "Marvell", "1b4b": "Marvell", "1217": "O2 Micro", "1180": "Ricoh"}

def pci_devices():
    """Every PCI device: {slot: {class, vendor, device, driver, vname, dname}}."""
    out = {}
    for d in glob.glob("/sys/bus/pci/devices/*"):
        drv = os.path.basename(os.path.realpath(d + "/driver")) if os.path.exists(d + "/driver") else ""
        out[os.path.basename(d)] = {"class": read(d + "/class")[2:6], "vendor": read(d + "/vendor")[2:],
                                    "device": read(d + "/device")[2:], "driver": drv, "vname": "", "dname": ""}
    for line in run("lspci", "-D", "-mm").splitlines():
        try: f = shlex.split(line)
        except ValueError: continue
        if len(f) >= 4 and f[0] in out: out[f[0]]["vname"], out[f[0]]["dname"] = f[2], f[3]
    return out

def nice(dev):
    """A readable name: "Intel HD Graphics 5000", "NVIDIA GeForce GT 750M", "Broadcom BCM4360 802.11ac Wi-Fi"."""
    vendor = VENDORS.get(dev.get("vendor", "")) or re.sub(
        r"\s*(Corporation|Corp\.|Inc\.|Co\.,? ?Ltd\.?|Semiconductor|Technology|Technologies|and subsidiaries|,).*$", "",
        dev.get("vname", "")).strip()
    name = dev.get("dname", "")
    m = re.search(r"\[([^\]]*(Radeon|GeForce|Quadro|FirePro|Iris|UHD|HD Graphics|Arc|Wi-Fi)[^\]]*)\]", name)
    if m: name = m.group(1)
    name = re.sub(r"\s*\(rev [0-9a-f]+\)", "", name)
    name = re.sub(r"\s*\[[^\]]*\]", "", name)
    name = re.sub(r"\s*(PCIe\s+)?Wireless (Network )?Adapter", " Wi-Fi", name)
    name = re.sub(r"\s*Integrated Graphics Controller", " graphics", name)
    name = re.sub(r"\s*PCI Express|\s*Controller$|\s*PCIe$", "", name).strip()
    if not name: return vendor or "Unknown device"
    return name if not vendor or name.lower().startswith(vendor.lower()) else f"{vendor} {name}"

def usb_name(sysdir):
    """Product name of the USB device a sysfs path belongs to ("Built-in iSight", "AX200 Bluetooth")."""
    d = os.path.realpath(sysdir)
    while d and d != "/":
        if os.path.exists(d + "/idVendor"):
            prod, maker = read(d + "/product"), read(d + "/manufacturer")
            if prod and maker and not prod.lower().startswith(maker.split()[0].lower()) and len(maker) < 20:
                return f"{maker} {prod}"
            return prod or maker
        d = os.path.dirname(d)
    return ""

PCI_SLOT = re.compile(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-9a-f]$")

def pci_slot(path):
    """The PCI address a sysfs device sits on ("0000:03:00.0"), looking through virtio and similar layers."""
    d = os.path.realpath(path)
    while d and d != "/":
        if PCI_SLOT.match(os.path.basename(d)): return os.path.basename(d)
        d = os.path.dirname(d)
    return None

def net_ifaces():
    out = []
    state = {}
    for line in run("nmcli", "-t", "-f", "DEVICE,STATE,CONNECTION", "device").splitlines():
        p = line.split(":")
        if len(p) >= 3: state[p[0]] = (p[1], ":".join(p[2:]))
    for n in sorted(os.listdir("/sys/class/net")):
        p = f"/sys/class/net/{n}"
        if n == "lo" or not os.path.exists(p + "/device") or read(p + "/type") != "1": continue
        dev = os.path.realpath(p + "/device")
        usb = "/usb" in dev
        drv = os.path.basename(os.path.realpath(p + "/device/driver")) if os.path.exists(p + "/device/driver") else ""
        out.append({"name": n, "wifi": os.path.exists(p + "/wireless") or os.path.exists(p + "/phy80211"), "usb": usb,
                    "driver": drv, "slot": None if usb else pci_slot(dev),
                    "label": usb_name(dev) if usb else "", "state": state.get(n, ("", ""))})
    return out

def secure_boot():
    """True, False, or None when the computer doesn't start with UEFI."""
    if not os.path.isdir("/sys/firmware/efi"): return None
    try:
        with open("/sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c", "rb") as f:
            return f.read()[-1:] == b"\x01"
    except OSError:
        return False                     # Macs and older firmware have no Secure Boot at all

def rfkill_blocked(kind):
    """'hard' when a key or switch turned it off, 'soft' when the system did, '' when it's on."""
    for d in glob.glob("/sys/class/rfkill/rfkill*"):
        if read(d + "/type") == kind:
            if read(d + "/hard") == "1": return "hard"
            if read(d + "/soft") == "1": return "soft"
    return ""

def human(n):
    for unit in ("bytes", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB": return f"{n:.0f} {unit}"
        n /= 1000

def with_and(items):
    items = [i for i in items if i]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1] if items else ""

# ---------------------------------------------------------------- the checks
def r(key, title, status, detail, icons):
    return {"key": key, "title": title, "status": status, "detail": detail, "icons": icons}

def check_processor():
    info = read("/proc/cpuinfo")
    model = next((l.split(":", 1)[1].strip() for l in info.splitlines() if l.startswith("model name")), "Processor")
    model = re.sub(r"\s+", " ", re.sub(r"\((R|TM|tm)\)|CPU\s|Processor|\s@.*$|\d+-Core", "", model)).strip()
    threads = os.cpu_count() or 1
    cores = int(next((l.split(":", 1)[1] for l in info.splitlines() if l.startswith("cpu cores")), threads) or threads)
    flags = next((l.split(":", 1)[1].split() for l in info.splitlines() if l.startswith("flags")), [])
    count = f"{cores} cores" if cores == threads else f"{cores} cores ({threads} threads)"
    if cores == 1: count = "1 core" if threads == 1 else f"1 core ({threads} threads)"
    if threads < 2 or "sse4_2" not in flags:
        return r("cpu", "Processor", NOTE, f"{model}, {count}. An older processor: Summit runs, but busy websites and "
                 "video calls will feel slow.", ["cpu", "processor", "computer"])
    return r("cpu", "Processor", GOOD, f"{model}, {count}.", ["cpu", "processor", "computer"])

def check_memory():
    total = next((int(l.split()[1]) * 1024 for l in read("/proc/meminfo").splitlines() if l.startswith("MemTotal")), 0)
    gb = max(1, math.ceil(total / GIB - 0.05))
    icons = ["memory", "media-flash", "drive-removable-media"]
    if total < 1.8 * GIB:
        return r("ram", "Memory", PROBLEM, f"{gb} GB. Summit needs at least 2 GB of memory to be installed.", icons)
    if total < 3.4 * GIB:
        return r("ram", "Memory", NOTE, f"{gb} GB. Enough for one or two apps at a time. Summit compresses memory and "
                 "borrows space on the drive to stretch it, and 4 GB or more makes a real difference.", icons)
    return r("ram", "Memory", GOOD, f"{gb} GB. Summit compresses memory and borrows space on the drive when it runs short, "
             "so it goes further than the number suggests.", icons)

SSD_NAME = re.compile(r"ssd|nvme|\bt[579]\b|_t[579]|extreme|solid", re.I)

def drives():
    data = run("lsblk", "-J", "-b", "-o", "NAME,PATH,MODEL,SIZE,ROTA,TRAN,RM,TYPE,FSTYPE,LABEL,PARTTYPENAME")
    try: devs = json.loads(data)["blockdevices"]
    except (ValueError, KeyError): return []
    medium = run("findmnt", "-no", "SOURCE", "/run/live/medium").strip()
    live = run("lsblk", "-no", "PKNAME", medium).strip().splitlines()[:1] if medium else []
    out = []
    for d in devs:
        if d.get("type") != "disk" or d["name"].startswith(("loop", "sr", "zram", "ram", "fd")) or d["name"] in live: continue
        size = int(d.get("size") or 0)
        if size < 4e9: continue
        tran = (d.get("tran") or "").lower()
        rota = str(d.get("rota")).lower() in ("1", "true")
        disc = read(f"/sys/block/{d['name']}/queue/discard_max_bytes", "0")
        model = (d.get("model") or "").strip().replace("_", " ") or "Drive"
        ssd = not rota or (tran == "usb" and disc != "0") or bool(SSD_NAME.search(model))
        kids = d.get("children") or []
        systems = []
        types = " ".join(((k.get("parttypename") or "") + " " + (k.get("fstype") or "") + " " + (k.get("label") or "")).lower() for k in kids)
        if "microsoft reserved" in types or "bitlocker" in types or "windows" in types: systems.append("Windows")
        if "apfs" in types or "apple hfs" in types or "hfsplus" in types: systems.append("macOS")
        if any((k.get("fstype") or "") in ("ext4", "btrfs", "xfs") for k in kids) and "Windows" not in systems: systems.append("Linux")
        internal = tran in ("sata", "ata", "sas", "nvme", "") and str(d.get("rm")).lower() not in ("1", "true")
        out.append({"model": model, "size": size, "ssd": ssd, "internal": internal, "usb": tran == "usb",
                    "nvme": tran == "nvme" or d["name"].startswith("nvme"), "systems": systems, "path": d.get("path")})
    return out

def check_storage():
    icons = ["drive-harddisk-solidstate", "drive-harddisk"]
    ds = drives()
    room = [d for d in ds if d["size"] >= 12e9]
    if not room:
        return r("disk", "Storage", PROBLEM, "No drive with room for Summit. It needs a drive of 12 GB or more "
                 "(not the USB stick it's running from).", icons)
    def kind(d): return "NVMe SSD" if d["nvme"] else ("SSD" if d["ssd"] else "hard drive")
    parts = []
    for d in sorted(room, key=lambda d: (not d["internal"], not d["ssd"], -d["size"]))[:3]:
        where = " (USB)" if d["usb"] else ""
        on = f", with {with_and(d['systems'])} on it" if d["systems"] else ""
        parts.append(f"{d['model']}: {human(d['size'])} {kind(d)}{where}{on}")
    text = "; ".join(parts) + "."
    if any(d["systems"] for d in room):
        text += " Installing on a drive erases it, so back up what you need first, or install on a second drive."
    if not any(d["ssd"] for d in room):
        return r("disk", "Storage", NOTE, text + " Summit works on a hard drive, but starts and opens apps much faster "
                 "from an SSD: for an older computer, it's the upgrade that makes the biggest difference.", icons)
    return r("disk", "Storage", GOOD, text, icons)

GOOD_GPU = {"i915": "", "xe": "", "amdgpu": "", "radeon": "", "nouveau": "nouveau"}
VIRTUAL_GPU = {"bochs-drm", "bochs", "virtio-pci", "virtio_gpu", "qxl", "vmwgfx", "cirrus", "cirrus-qemu", "vboxvideo", "hyperv_drm"}

def check_graphics(pci, screen):
    icons = ["video-display", "preferences-desktop-display", "display"]
    gpus = [d for d in pci.values() if d["class"].startswith("03")]
    names = with_and([nice(d) for d in gpus]) or "Graphics"
    res = f", {screen}" if screen else ""
    soft = read(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), f"summit-compositor-{os.getuid()}")) == "software"
    if "nomodeset" in read("/proc/cmdline"):
        return r("gpu", "Graphics", NOTE, f"{names}{res}. Started with safe graphics, so glass and animations are off. "
                 "Start normally to see whether the full graphics driver works.", icons)
    drivers = {d["driver"] for d in gpus}
    if drivers & VIRTUAL_GPU:
        return r("gpu", "Graphics", INFO, f"Virtual machine graphics{res}. Effects may be slower than on a real computer.", icons)
    if not drivers & set(GOOD_GPU):
        return r("gpu", "Graphics", NOTE, f"{names}{res}. Basic graphics only: there is no driver for this graphics chip, "
                 "so the screen works without smooth effects.", icons)
    extra = ""
    if "nouveau" in drivers:
        extra = " NVIDIA graphics use the open-source driver: fine for the desktop and video, slower in 3D games."
    if soft:
        return r("gpu", "Graphics", NOTE, f"{names}{res}. Window effects run in a lighter mode because the graphics chip "
                 "couldn't draw them smoothly." + extra, icons)
    return r("gpu", "Graphics", GOOD, f"{names}{res}, with full acceleration." + extra, icons)

def check_wifi(pci, ifs, sb):
    icons = ["network-wireless", "network-wireless-signal-excellent"]
    wifi = [i for i in ifs if i["wifi"]]
    cards = [d for d in pci.values() if d["class"] == "0280"]
    if wifi:
        i = wifi[0]
        name = i["label"] or (nice(pci[i["slot"]]) if i["slot"] in pci else "Wi-Fi")
        st, conn = i["state"]
        block = rfkill_blocked("wlan")
        if block == "hard":
            return r("wifi", "Wi-Fi", NOTE, f"{name}. Switched off with a key or switch on the computer.", icons)
        on = f" Connected to {conn}." if st.startswith("connected") and conn else ""
        return r("wifi", "Wi-Fi", GOOD, f"{name}.{on}", icons)
    if cards:
        card = cards[0]; name = nice(card)
        if card["vendor"] == "14e4" and sb:
            return r("wifi", "Wi-Fi", PROBLEM, f"{name}. This Broadcom card needs a driver that only loads with Secure Boot "
                     "switched off. Turn off Secure Boot in the computer's firmware settings, then Wi-Fi works.", icons)
        return r("wifi", "Wi-Fi", PROBLEM, f"{name}. Summit has no working driver for this Wi-Fi card. A cable, or a small "
                 "USB Wi-Fi adapter, gets the computer online.", icons)
    return r("wifi", "Wi-Fi", INFO, "No Wi-Fi found. Use a network cable, or a USB Wi-Fi adapter.", icons)

def check_ethernet(pci, ifs):
    wired = [i for i in ifs if not i["wifi"]]
    if not wired: return None
    i = wired[0]
    name = i["label"] or (nice(pci[i["slot"]]) if i["slot"] in pci else "Ethernet")
    st, _ = i["state"]
    plug = " Connected." if st.startswith("connected") else ""
    return r("eth", "Ethernet", GOOD, f"{name}.{plug}", ["network-wired"])

def check_sound():
    icons = ["audio-card", "audio-speakers", "multimedia-volume-control"]
    sinks = []
    try: sinks = [s.get("description", "") for s in json.loads(run("pactl", "-f", "json", "list", "sinks") or "[]")
                  if s.get("name") != "auto_null"]
    except ValueError:
        sinks = [l.split(":", 1)[1].strip() for l in run("pactl", "list", "sinks").splitlines()
                 if l.strip().startswith("Description:") and "Dummy" not in l]
    cards = [l for l in read("/proc/asound/cards").splitlines() if re.match(r"\s*\d+ \[", l)]
    if sinks:
        return r("sound", "Sound", GOOD, with_and(sinks[:3]) + ".", icons)
    if cards:
        return r("sound", "Sound", NOTE, "A sound card was found, but no speakers or headphones are available yet. "
                 "Plugging in headphones, or restarting, sometimes brings them up.", icons)
    return r("sound", "Sound", PROBLEM, "No sound card found. USB and Bluetooth speakers and headphones still work.", icons)

def check_bluetooth():
    icons = ["bluetooth", "preferences-system-bluetooth", "bluetooth-active"]
    hci = sorted(glob.glob("/sys/class/bluetooth/hci*"))
    if not hci:
        return r("bt", "Bluetooth", INFO, "No Bluetooth found. A small USB Bluetooth adapter adds it.", icons)
    name = usb_name(hci[0] + "/device")
    if rfkill_blocked("bluetooth") == "hard":
        return r("bt", "Bluetooth", NOTE, (f"{name}. " if name else "") + "Switched off with a key or switch on the computer.", icons)
    return r("bt", "Bluetooth", GOOD, (f"{name}. " if name else "") + "Keyboards, mice, headphones and speakers can connect.", icons)

def check_camera(pci):
    icons = ["camera-web", "camera", "camera-photo"]
    names = [read(d + "/name") for d in sorted(glob.glob("/sys/class/video4linux/video*")) if read(d + "/index", "0") == "0"]
    names = [re.sub(r":.*$", "", n).strip() for n in names if n]
    facetime = any(d["vendor"] == "14e4" and d["device"] in ("1570", "1571") for d in pci.values())
    if names:
        return r("cam", "Camera", GOOD, with_and(sorted(set(names))) + ".", icons)
    if facetime:
        return r("cam", "Camera", NOTE, "FaceTime HD camera. It needs a driver Summit doesn't include yet, so it won't "
                 "work. A USB webcam does.", icons)
    return None

def check_battery():
    for d in sorted(glob.glob("/sys/class/power_supply/*")):
        if read(d + "/type") != "Battery" or read(d + "/scope") == "Device": continue
        icons = ["battery", "battery-good", "battery-full"]
        cap = read(d + "/capacity")
        status = read(d + "/status").lower()
        now = {"charging": "charging", "discharging": "on battery", "full": "fully charged", "not charging": "plugged in"}.get(status, "")
        full = read(d + "/energy_full") or read(d + "/charge_full")
        design = read(d + "/energy_full_design") or read(d + "/charge_full_design")
        cycles = read(d + "/cycle_count")
        health = None
        try:
            if full and design and int(design) > 0: health = round(100 * int(full) / int(design))
        except ValueError: pass
        bits = [f"{cap}%" + (f", {now}" if now else "")] if cap else []
        if cycles and cycles != "0": bits.append(f"{cycles} charge cycles")
        if health is not None and health < 70:
            return r("bat", "Battery", NOTE, f"Holds {health}% of the charge it held when new" + (f" ({', '.join(bits)})" if bits else "") +
                     ". Expect less time away from a charger; a new battery restores it.", icons)
        lead = f"Health {min(health, 100)}%. " if health is not None else ""
        return r("bat", "Battery", GOOD, lead + (", ".join(bits) + "." if bits else ""), icons)
    return None

def check_startup(sb, wl_needed):
    icons = ["security-high", "system-lock-screen", "channel-secure"]
    if sb is None:
        return r("boot", "Startup", INFO, "Starts in legacy BIOS mode. Summit installs and starts this way too.", icons)
    if summit_device.IS_MAC:
        return r("boot", "Startup", INFO, "Mac firmware (EFI). Hold the Option key at startup to choose between Summit and macOS.", icons)
    if sb:
        extra = " Broadcom Wi-Fi and Magic Mouse scrolling need it switched off (see Wi-Fi)." if wl_needed else ""
        return r("boot", "Startup", GOOD, "UEFI with Secure Boot on. Summit starts with Secure Boot, using the same "
                 "Microsoft-signed boot loader as Debian." + extra, icons)
    return r("boot", "Startup", INFO, "UEFI, Secure Boot off. Summit starts either way.", icons)

def check_internet(ifs):
    icons = ["network-workgroup", "applications-internet", "web-browser"]
    up = run("nmcli", "-t", "-f", "STATE", "general").strip()
    if up.startswith("connected"):
        return r("net", "Internet", GOOD, "Connected.", icons)
    return r("net", "Internet", INFO, "Not connected. Summit installs without it; connect later for updates and the Summit Store.", icons)

def gather(screen=""):
    """Every check, in the order shown. Slow parts (lspci, nmcli, pactl) take a second or two in all."""
    pci = pci_devices(); ifs = net_ifaces(); sb = secure_boot()
    wl_needed = bool(sb) and any(d["vendor"] == "14e4" and d["class"] == "0280" for d in pci.values())
    checks = [check_processor, check_memory, check_storage, lambda: check_graphics(pci, screen),
              lambda: check_wifi(pci, ifs, sb), lambda: check_ethernet(pci, ifs), check_sound, check_bluetooth,
              lambda: check_camera(pci), check_battery, lambda: check_startup(sb, wl_needed), lambda: check_internet(ifs)]
    out = []
    for c in checks:
        try:
            res = c()
            if res: out.append(res)
        except Exception as e:                          # one odd reading never hides the others
            out.append(r("err", getattr(c, "__name__", "Check"), INFO, f"Couldn't be checked ({e.__class__.__name__}).", ["dialog-information"]))
    return {"results": out, "pci": pci, "sb": sb}

def verdict(results):
    st = {x["key"]: x["status"] for x in results}
    kind = summit_device.KIND
    if st.get("ram") == PROBLEM or st.get("disk") == PROBLEM:
        return PROBLEM, f"Summit can't be installed on this {kind} as it is", "See the red marks below for what's missing."
    if PROBLEM in st.values():
        return NOTE, f"Summit runs on this {kind}, but not everything works", "The red marks below say what won't, and what you can do."
    if NOTE in st.values():
        return GOOD, f"Summit runs well on this {kind}", "A few notes below are worth a look."
    return GOOD, f"Summit runs well on this {kind}", "Everything Summit uses works here."

def report(data):
    """Plain text for a bug report: the results and the hardware IDs that matter."""
    lines = [f"Summit check, {time.strftime('%Y-%m-%d %H:%M')}"]
    ver = next((l.split("=", 1)[1].strip('"') for l in read("/etc/os-release").splitlines() if l.startswith("PRETTY_NAME=")), "")
    lines += [f"{ver}{' (USB live system)' if LIVE else ''}, kernel {os.uname().release}",
              f"Model: {summit_device.model_name()} [{summit_device.VENDOR} {summit_device.PRODUCT}]".rstrip(" []"),
              f"Firmware: {'BIOS' if data['sb'] is None else 'UEFI'}, Secure Boot {'on' if data['sb'] else 'off'}", ""]
    mark = {GOOD: "ok  ", NOTE: "note", PROBLEM: "FAIL", INFO: "    "}
    for x in data["results"]:
        lines.append(f"[{mark[x['status']]}] {x['title']}: {x['detail']}")
    lines.append("")
    for slot, d in sorted(data["pci"].items()):
        if d["class"][:2] in ("02", "03") or d["class"] in ("0403", "0480"):
            lines.append(f"{slot} [{d['class']}] {d['vendor']}:{d['device']} {nice(d)} (driver: {d['driver'] or 'none'})")
    return "\n".join(lines) + "\n"

# ---------------------------------------------------------------- the view
CSS = b"""
.summit-check-good { color: #2f9e55; }
.summit-check-note { color: #d98e04; }
.summit-check-problem { color: #e0444b; }
.summit-check-row { padding: 10px 2px; }
.summit-check-verdict { font-size: 17pt; font-weight: 600; }
"""
_css_done = False
def _install_css():
    global _css_done
    if _css_done: return
    p = Gtk.CssProvider(); p.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    _css_done = True

def _label(text, cls=None, markup=False, xalign=0, wrap=True):
    l = Gtk.Label(xalign=xalign, wrap=wrap)
    l.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    (l.set_markup if markup else l.set_text)(text)
    for c in (cls or "").split(): l.get_style_context().add_class(c)
    return l

def _icon(names, size):
    img = Gtk.Image.new_from_gicon(Gio.ThemedIcon.new_from_names(names), Gtk.IconSize.DND)
    img.set_pixel_size(size)
    return img

STATUS_ICON = {GOOD: "emblem-ok-symbolic", NOTE: "dialog-warning-symbolic", PROBLEM: "dialog-error-symbolic"}

def screen_size(widget=None):
    """The main screen in real pixels ("2560 × 1440"), read in the window's own thread."""
    try:
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        g = mon.get_geometry(); s = mon.get_scale_factor()
        return f"{g.width * s} × {g.height * s}"
    except Exception:
        return ""

class CheckView(Gtk.Box):
    """The verdict and one row per part of the computer. Fills itself in a moment after it is shown."""
    def __init__(self, on_ready=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        _install_css()
        self.on_ready = on_ready; self.data = None
        head = Gtk.Box(spacing=16)
        self.big = _icon(["computer-laptop" if read("/sys/class/dmi/id/chassis_type") in ("8", "9", "10", "14") else "computer",
                          "computer"], 64)
        head.pack_start(self.big, False, False, 0)
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
        t.pack_start(_label(f"<b>{GLib.markup_escape_text(summit_device.model_name())}</b>", markup=True), False, False, 0)
        self.title = _label("Checking this computer…", "summit-check-verdict")
        self.sub = _label("This takes a few seconds. Nothing is changed.", "summit-subtle")
        t.pack_start(self.title, False, False, 0); t.pack_start(self.sub, False, False, 0)
        head.pack_start(t, True, True, 0)
        self.pack_start(head, False, False, 0)
        # the rows arrive later; a wrapping text is there from the start so the box measures them properly
        self.rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.rows.get_style_context().add_class("summit-card")
        self.inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0, margin_start=16, margin_end=16, margin_top=6, margin_bottom=6)
        sp = Gtk.Box(spacing=10, margin=10); spin = Gtk.Spinner(); spin.start()
        sp.pack_start(spin, False, False, 0); sp.pack_start(_label("Looking at the processor, memory, drives, graphics, Wi-Fi, "
                                                                   "sound and more…", "summit-subtle"), True, True, 0)
        self.inner.pack_start(sp, False, False, 0)
        self.rows.pack_start(self.inner, True, True, 0)
        self.pack_start(self.rows, False, False, 0)
        self.started = False
        self.connect("map", lambda *_: self.start())

    def start(self):
        if self.started: return
        self.started = True
        screen = screen_size()
        def work():
            data = gather(screen)
            GLib.idle_add(self.show_results, data)
        threading.Thread(target=work, daemon=True).start()

    def show_results(self, data):
        self.data = data
        for c in self.inner.get_children(): c.destroy()
        for i, x in enumerate(data["results"]):
            if i: self.inner.pack_start(Gtk.Separator(), False, False, 0)
            row = Gtk.Box(spacing=14); row.get_style_context().add_class("summit-check-row")
            ic = _icon(x["icons"], 32); ic.set_valign(Gtk.Align.START)
            row.pack_start(ic, False, False, 0)
            t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            t.pack_start(_label(f"<b>{GLib.markup_escape_text(x['title'])}</b>", markup=True), False, False, 0)
            t.pack_start(_label(x["detail"], "summit-subtle"), False, False, 0)
            row.pack_start(t, True, True, 0)
            if x["status"] in STATUS_ICON:
                s = Gtk.Image.new_from_icon_name(STATUS_ICON[x["status"]], Gtk.IconSize.LARGE_TOOLBAR)
                s.set_pixel_size(20); s.set_valign(Gtk.Align.START); s.set_margin_top(2)
                s.get_style_context().add_class(f"summit-check-{x['status']}")
                s.set_tooltip_text({GOOD: "Works", NOTE: "Works, with a note", PROBLEM: "Doesn't work"}[x["status"]])
                row.pack_end(s, False, False, 0)
            self.inner.pack_start(row, False, False, 0)
        level, title, sub = verdict(data["results"])
        self.title.set_text(title); self.sub.set_text(sub)
        self.inner.show_all()
        if self.on_ready: self.on_ready(data)
        return False

    def copy_report(self):
        if not self.data: return False
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(report(self.data), -1)
        return True
