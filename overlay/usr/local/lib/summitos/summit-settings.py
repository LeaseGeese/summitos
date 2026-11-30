#!/usr/bin/python3
"""Summit Settings: Appearance, Storage, Sharing and About in one window.
   summit-settings [--page appearance|storage|mouse|sharing|bluetooth|update|about] [--welcome]"""
import os, sys, json, socket, subprocess, threading, shutil, re, time
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf, Pango, Gio

HOME = os.path.expanduser("~")
USER = os.environ.get("USER") or os.getlogin()
HOST = socket.gethostname()
WALLS = "/usr/share/backgrounds/summitos"
CFG = os.path.join(HOME, ".config", "summit")
AUTOSTART = os.path.join(HOME, ".config", "autostart")
LIVE = any(k in open("/proc/cmdline").read() for k in ("boot=live", "boot=casper"))
STORAGE_MNT = "/mnt/imac-hd"
ACCENT_HEX = {"blue": "#1A73E8", "purple": "#9C3FD1", "pink": "#E0306F", "orange": "#EF6C00",
              "yellow": "#F5C400", "green": "#2E9E4F", "silver": "#9AA3AE"}
ACCENT_ORDER = ["blue", "purple", "pink", "orange", "yellow", "green", "silver"]
NATURE_ORDER = ["summit", "peaks", "yosemite", "lake", "highlands", "desert", "dunes", "coast"]
NATURE_NAMES = {"summit": "Summit", "peaks": "Dolomites", "yosemite": "Yosemite", "lake": "Alpine Lake", "highlands": "Highlands",
                "desert": "Desert", "dunes": "Dunes", "coast": "Coast"}
WALL_ORDER = NATURE_ORDER + ["accent", "spectrum"] + ACCENT_ORDER

def sh(*a, **kw):
    kw.setdefault("timeout", 30)
    try: return subprocess.run(list(a), capture_output=True, text=True, **kw)
    except Exception as e:
        class R: returncode = 1; stdout = ""; stderr = str(e)
        return R()

import summit_look                      # /usr/local/lib/summitos/summit_look.py, next to this file
import summit_device                    # "this iMac", "this MacBook Pro", "this computer"
import summit_you                       # your picture and name (Personalize)
import summit_check                     # is this computer ready for Summit? (the USB system's welcome)
THIS = summit_device.THIS
HD_NAME = summit_device.HD_NAME          # the second drive set up for files: "iMac HD" on the iMac
SUMMIT_UPDATE = "/usr/local/sbin/summit-update"     # not on a normal user's PATH, so always by its full name
def appearance():
    return summit_look.get()

def wait_for(fn, *a, **kw):
    """Run a slow call that doesn't touch the window (an administrator password prompt, a status program)
    on its own thread while this window keeps drawing and answering, and return what it returned."""
    box = {}; loop = GLib.MainLoop()
    def work():
        try: box["r"] = fn(*a, **kw)
        except Exception as e: box["e"] = e
        GLib.idle_add(loop.quit)
    threading.Thread(target=work, daemon=True).start()
    loop.run()
    if "e" in box: raise box["e"]
    return box["r"]

def in_background(work, then):
    """work() on its own thread, then then(result) back in the window."""
    threading.Thread(target=lambda: GLib.idle_add(lambda r: (then(r), False)[1], work()), daemon=True).start()

_live_css = None
def reload_css():
    """Re-read the generated glass/accent CSS so this window follows changes immediately."""
    global _live_css
    scr = Gdk.Screen.get_default()
    if _live_css: Gtk.StyleContext.remove_provider_for_screen(scr, _live_css)
    _live_css = Gtk.CssProvider()
    try: _live_css.load_from_path(os.path.join(HOME, ".config", "gtk-3.0", "summit.css"))
    except GLib.Error: return False
    Gtk.StyleContext.add_provider_for_screen(scr, _live_css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    return False

def set_appearance(**kv):
    # summit-shell applies it (instantly, behind a crossfade); this window follows the new colours
    # when the generated stylesheet changes (see watch_css)
    summit_look.set(**kv)

_css_mon = None
LOOK_LISTENERS = []          # pages that show the current look and follow changes made elsewhere (Control Center, Dock menu)
def watch_css():
    global _css_mon
    f = Gio.File.new_for_path(os.path.join(HOME, ".config", "gtk-3.0", "summit.css"))
    _css_mon = f.monitor_file(Gio.FileMonitorFlags.NONE, None)
    def changed(*_):
        reload_css()
        for fn in LOOK_LISTENERS: fn()
        return False
    _css_mon.connect("changed", lambda *_: GLib.timeout_add(150, changed))

def human(n):
    for unit in ("bytes", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB": return f"{n:.0f} {unit}" if unit in ("bytes", "KB") else f"{n:.1f} {unit}".replace(".0 ", " ")
        n /= 1000

def label(text, cls=None, xalign=0, wrap=True, markup=False):
    l = Gtk.Label(xalign=xalign, wrap=wrap)
    l.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    (l.set_markup if markup else l.set_text)(text)
    if cls:
        for c in cls.split(): l.get_style_context().add_class(c)
    return l

def card(*children, spacing=10):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)
    b.get_style_context().add_class("summit-card")
    b.set_margin_bottom(14)
    inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing, margin=16)
    for c in children: inner.pack_start(c, False, False, 0)
    b.pack_start(inner, True, True, 0)
    return b

def section(title, subtitle=None):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    b.pack_start(label(f"<b>{GLib.markup_escape_text(title)}</b>", markup=True), False, False, 0)
    if subtitle: b.pack_start(label(subtitle, "summit-subtle"), False, False, 0)
    return b

def rounded_thumb(path, w, h, radius=12):
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, w, h, False)
    except GLib.Error:
        return Gtk.Image.new_from_icon_name("image-missing", Gtk.IconSize.DIALOG)
    # exactly w x h and centred in its tile: a wider allocation would draw the picture flush left
    da = Gtk.DrawingArea(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER); da.set_size_request(w, h)
    def draw(_w, cr):
        import math
        r = radius
        cr.new_sub_path()
        cr.arc(w - r, r, r, -math.pi / 2, 0); cr.arc(w - r, h - r, r, 0, math.pi / 2)
        cr.arc(r, h - r, r, math.pi / 2, math.pi); cr.arc(r, r, r, math.pi, 3 * math.pi / 2)
        cr.close_path(); cr.clip()
        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0); cr.paint()
    da.connect("draw", draw)
    return da

def add_css(widget, css):
    p = Gtk.CssProvider(); p.load_from_data(css.encode())
    widget.get_style_context().add_provider(p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

# ======================================================================= Appearance
class AppearancePage(Gtk.Box):
    def __init__(self, compact=False):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.state = appearance()
        self._lock = False
        self.compact = compact
        # mode
        modes = Gtk.Box(spacing=14, homogeneous=True)
        self.mode_btns = {}
        for key, name in (("light", "Light"), ("dark", "Dark"), ("auto", "Auto")):
            btn = Gtk.ToggleButton(relief=Gtk.ReliefStyle.NONE); btn.get_style_context().add_class("summit-pick")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            if key == "auto":
                pic = Gtk.Box(halign=Gtk.Align.CENTER); pic.pack_start(rounded_thumb(f"{WALLS}/thumbs/summit-summit-light.png", 70, 88, 10), False, False, 0)
                pic.pack_start(rounded_thumb(f"{WALLS}/thumbs/summit-summit-dark.png", 70, 88, 10), False, False, 0)
            else:
                pic = rounded_thumb(f"{WALLS}/thumbs/summit-summit-{key}.png", 140, 88, 10)
            v.pack_start(pic, False, False, 0)
            v.pack_start(label(name, xalign=0.5), False, False, 0)
            btn.add(v); btn.connect("toggled", self.on_mode, key)
            self.mode_btns[key] = btn; modes.pack_start(btn, True, True, 0)
        auto_note = label("Auto switches to Dark from 7:30 PM to 6:30 AM.", "summit-subtle")
        # accent
        acc = Gtk.Box(spacing=12)
        self.acc_btns = {}
        for a in ACCENT_ORDER:
            b = Gtk.Button(); b.set_size_request(34, 34); b.set_tooltip_text(a.capitalize())
            b.get_style_context().add_class("summit-swatch")
            add_css(b, f"button {{ background-image: none; background-color: {ACCENT_HEX[a]}; }}")
            b.connect("clicked", self.on_accent, a); self.acc_btns[a] = b
            acc.pack_start(b, False, False, 0)
        self.follow = Gtk.Button(); self.follow.set_size_request(34, 34); self.follow.set_tooltip_text("Match my wallpaper")
        for c in ("summit-swatch", "summit-follow"): self.follow.get_style_context().add_class(c)
        wheel = Gtk.DrawingArea(); wheel.set_size_request(28, 28)
        def paint_wheel(w, cr):              # every colour around the circle: "whichever suits the picture"
            import colorsys, math
            a = w.get_allocation(); r = min(a.width, a.height) / 2; cx, cy = a.width / 2, a.height / 2
            for i in range(90):
                cr.move_to(cx, cy); cr.arc(cx, cy, r, (i / 90 - 0.25) * 2 * math.pi, ((i + 1.2) / 90 - 0.25) * 2 * math.pi)
                cr.close_path(); cr.set_source_rgb(*colorsys.hsv_to_rgb(i / 90, 0.70, 0.94)); cr.fill()
            return False
        wheel.connect("draw", paint_wheel); self.follow.add(wheel)
        self.follow.connect("clicked", self.on_follow); acc.pack_start(self.follow, False, False, 0)
        self.acc_name = label("", "summit-subtle"); acc.pack_start(self.acc_name, False, False, 8)
        # wallpaper
        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=5, min_children_per_line=3,
                           column_spacing=10, row_spacing=10, homogeneous=True)
        self.wall_btns = {}
        for w in WALL_ORDER:
            name = {"accent": "Matches accent", "spectrum": "Spectrum", **NATURE_NAMES}.get(w, w.capitalize())
            thumbname = "blue" if w == "accent" else w
            b = Gtk.ToggleButton(relief=Gtk.ReliefStyle.NONE); b.get_style_context().add_class("summit-pick")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            self.wall_thumb_box = None
            v.pack_start(rounded_thumb(f"{WALLS}/thumbs/summit-{thumbname}-light.png", 120, 68, 9), False, False, 0)
            v.pack_start(label(name, "summit-subtle", xalign=0.5), False, False, 0)
            b.add(v); b.connect("toggled", self.on_wall, w); self.wall_btns[w] = b
            flow.add(b)
        self.flow = flow; self.photo_btn = None
        w0 = self.state.get("wallpaper", "")
        if os.path.isabs(w0) and os.path.exists(w0): self.set_photo_tile(w0)
        pick = Gtk.Button(label="Your Photo…", halign=Gtk.Align.START); pick.connect("clicked", self.on_pick)
        photo_note = label("Your own photo gets a night version of itself for Dark mode, so it dims with the rest of the screen.", "summit-subtle")
        # motion
        mot = Gtk.Box(spacing=0, homogeneous=True); mot.get_style_context().add_class("linked")
        self.motion_btns = {}
        for key, name in (("calm", "Calm"), ("balanced", "Balanced"), ("brisk", "Brisk"), ("reduced", "Reduced")):
            b = Gtk.ToggleButton(label=name); b.connect("toggled", self.on_motion, key)
            self.motion_btns[key] = b; mot.pack_start(b, True, True, 0)
        motion_note = label("How windows, menus, Apps and the Dock move: every movement glides in and settles softly. "
                            "Calm takes its time, Brisk is quicker, Reduced uses simple fades instead of movement.", "summit-subtle")
        # glass
        glass = Gtk.Box(spacing=0, homogeneous=True); glass.get_style_context().add_class("linked")
        self.glass_btns = {}
        for key, name in (("on", "Glass"), ("reduced", "Reduced"), ("off", "Solid")):
            b = Gtk.ToggleButton(label=name); b.connect("toggled", self.on_glass, key)
            self.glass_btns[key] = b; glass.pack_start(b, True, True, 0)
        glass_note = label("Glass blurs what's behind the menu bar, menus, Search and Apps. "
                           "Reduced and Solid use less graphics power and are easier to read.", "summit-subtle")
        # text size
        txt = Gtk.Box(spacing=0, homogeneous=True); txt.get_style_context().add_class("linked")
        self.text_btns = {}
        for key, name in (("small", "Small"), ("default", "Default"), ("large", "Large"), ("larger", "Larger")):
            b = Gtk.ToggleButton(label=name); b.connect("toggled", self.on_text, key)
            self.text_btns[key] = b; txt.pack_start(b, True, True, 0)
        # dock
        self.size = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 32, 80, 2)
        self.size.set_draw_value(False); self.size.get_style_context().add_class("summit")
        self.size.add_mark(32, Gtk.PositionType.BOTTOM, "Small"); self.size.add_mark(80, Gtk.PositionType.BOTTOM, "Large")
        self._size_timer = None
        self.size.connect("value-changed", self.on_size)
        self.zoom = Gtk.Switch(valign=Gtk.Align.CENTER); self.zoom.connect("notify::active", self.on_switch, "dock_zoom")
        self.hide = Gtk.Switch(valign=Gtk.Align.CENTER); self.hide.connect("notify::active", self.on_switch, "dock_autohide")

        def row(text, widget):
            b = Gtk.Box(spacing=12); b.pack_start(label(text), True, True, 0); b.pack_end(widget, False, False, 0); return b

        if not compact:
            self.you = summit_you.YouCard(lambda: self.state.get("accent", "blue"), on_change=self.on_you_changed, wait_for=wait_for)
            self.pack_start(card(self.you), False, False, 0)
        self.pack_start(card(section("Appearance"), modes, auto_note), False, False, 0)
        self.pack_start(card(section("Accent colour", "Inspired by the iMac colours. Sets highlights, folders and buttons. "
                                     "The rainbow picks the colour that suits your wallpaper."), acc), False, False, 0)
        if not compact:
            self.pack_start(card(section("Wallpaper"), flow, pick, photo_note), False, False, 0)
            self.pack_start(card(section("Motion"), mot, motion_note), False, False, 0)
            self.pack_start(card(section("Glass effects"), glass, glass_note), False, False, 0)
            self.pack_start(card(section("Text size"), txt), False, False, 0)
            dock = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            dock.pack_start(row("Size", self.size), False, False, 0)
            self.size.set_size_request(260, -1)
            dock.pack_start(row("Magnify icons on hover", self.zoom), False, False, 0)
            dock.pack_start(row("Hide the dock when a window covers it", self.hide), False, False, 0)
            tip = label("You can also drag either end of the Dock up or down to resize it, or right-click there for "
                        "quick options. With many apps open the icons shrink a little so the Dock always fits the screen.", "summit-subtle")
            tip.set_line_wrap(True); tip.set_xalign(0); dock.pack_start(tip, False, False, 0)
            self.pack_start(card(section("Dock"), dock), False, False, 0)
        self.refresh()
        LOOK_LISTENERS.append(self.reload_state)
        self.connect("destroy", lambda *_: self.reload_state in LOOK_LISTENERS and LOOK_LISTENERS.remove(self.reload_state))

    def refresh(self):
        s = self.state; self._lock = True
        for k, b in self.mode_btns.items(): b.set_active(s.get("mode") == k)
        for k, b in self.acc_btns.items():
            ctx = b.get_style_context()
            (ctx.add_class if s.get("accent") == k else ctx.remove_class)("selected")
        follow = bool(s.get("accent_follow"))
        if follow:
            for b in self.acc_btns.values(): b.get_style_context().remove_class("selected")
        (self.follow.get_style_context().add_class if follow else self.follow.get_style_context().remove_class)("selected")
        self.acc_name.set_text((s.get("accent") or "blue").capitalize() + (" · from your wallpaper" if follow else ""))
        for k, b in self.wall_btns.items(): b.set_active(s.get("wallpaper") == k)
        if self.photo_btn is not None: self.photo_btn.set_active(s.get("wallpaper") == self.photo_btn.path)
        for k, b in getattr(self, "motion_btns", {}).items(): b.set_active(s.get("motion", "balanced") == k)
        for k, b in self.glass_btns.items(): b.set_active(s.get("glass") == k)
        for k, b in self.text_btns.items(): b.set_active(s.get("text", "default") == k)
        self.size.set_value(int(s.get("dock_size", 52)))
        self.zoom.set_active(bool(s.get("dock_zoom", True))); self.hide.set_active(bool(s.get("dock_autohide", False)))
        self._lock = False

    def change(self, **kv):
        if self._lock: return
        self.state.update(kv); self.refresh(); set_appearance(**kv)

    def on_mode(self, b, key):
        if self._lock: return
        if not b.get_active(): self.refresh(); return
        self.change(mode=key)
    def on_accent(self, _b, a): self.change(accent=a, accent_follow=False)
    def on_follow(self, _b):
        self.change(accent_follow=True)
        GLib.timeout_add(1600, self.reload_state)          # the colour is worked out from the picture by summit-shell
    def reload_state(self):
        self.state = appearance(); self.refresh(); return False
    def on_motion(self, b, key):
        if self._lock: return
        if not b.get_active(): self.refresh(); return
        self.change(motion=key)
    def on_you_changed(self):
        top = self.get_toplevel()
        if hasattr(top, "refresh_face"): top.refresh_face()
    def set_photo_tile(self, path):
        """Your own photo, first in the wallpaper grid."""
        if self.photo_btn is None:
            b = Gtk.ToggleButton(relief=Gtk.ReliefStyle.NONE); b.get_style_context().add_class("summit-pick")
            b.connect("toggled", lambda b: None if self._lock else (self.change(wallpaper=b.path) if b.get_active() else self.refresh()))
            self.photo_btn = b; self.flow.insert(b, 0)
        b = self.photo_btn; b.path = path
        for c in b.get_children(): b.remove(c)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        v.pack_start(rounded_thumb(path, 120, 68, 9), False, False, 0)
        v.pack_start(label("Your photo", "summit-subtle", xalign=0.5), False, False, 0)
        b.add(v); b.get_parent().show_all() if b.get_parent() else None
    def on_wall(self, b, w):
        if self._lock: return
        if not b.get_active(): self.refresh(); return
        self.change(wallpaper=w)
    def on_glass(self, b, key):
        if self._lock: return
        if not b.get_active(): self.refresh(); return
        self.change(glass=key)
    def on_text(self, b, key):
        if self._lock: return
        if not b.get_active(): self.refresh(); return
        self.change(text=key)
    def on_switch(self, sw, _p, key):
        if self._lock: return
        self.change(**{key: "true" if sw.get_active() else "false"}); self.state[key] = sw.get_active()
    def on_size(self, sc):
        if self._lock: return
        if self._size_timer: GLib.source_remove(self._size_timer)
        def fire():
            self._size_timer = None; v = int(sc.get_value()); self.state["dock_size"] = v
            set_appearance(dock_size=v); return False
        self._size_timer = GLib.timeout_add(350, fire)
    def on_pick(self, _b):
        d = Gtk.FileChooserDialog(title="Choose a Picture", transient_for=self.get_toplevel(), action=Gtk.FileChooserAction.OPEN)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Choose", Gtk.ResponseType.ACCEPT)
        f = Gtk.FileFilter(); f.set_name("Pictures"); f.add_mime_type("image/*"); d.add_filter(f)
        d.set_current_folder(os.path.join(HOME, "Pictures") if os.path.isdir(os.path.join(HOME, "Pictures")) else HOME)
        if d.run() == Gtk.ResponseType.ACCEPT:
            self.change(wallpaper=d.get_filename()); self.set_photo_tile(d.get_filename()); self.refresh()
        d.destroy()

# ======================================================================= Storage
def disks():
    r = sh("lsblk", "-J", "-b", "-o", "NAME,PATH,MODEL,SIZE,ROTA,TYPE,TRAN,RM,MOUNTPOINTS,FSTYPE,LABEL")
    try: data = json.loads(r.stdout)["blockdevices"]
    except Exception: return []
    out = []
    for d in data:
        if d.get("type") != "disk" or (d.get("name") or "").startswith(("loop", "sr", "zram", "ram")): continue
        if int(d.get("size") or 0) < 8_000_000_000: continue
        mps, labels = [], []
        for c in [d] + (d.get("children") or []):
            mps += [m for m in (c.get("mountpoints") or []) if m]
            if c.get("label"): labels.append(c["label"])
        d["all_mounts"] = mps; d["labels"] = labels
        out.append(d)
    return out

def usage(path):
    try:
        st = os.statvfs(path); total = st.f_blocks * st.f_frsize; free = st.f_bavail * st.f_frsize
        return total, total - free
    except OSError: return None

class StoragePage(Gtk.Box):
    def __init__(self, header=True):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        if header:
            self.pack_start(card(section("Storage", "Your drives, how full they are and how healthy they look, and how Summit makes memory go further.")), False, False, 0)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.pack_start(self.list, False, False, 0)
        if header: self.pack_start(MemoryCard(), False, False, 0)
        self.health = {}
        self.reload()
        threading.Thread(target=self.load_health, daemon=True).start()

    def load_health(self):
        try: data = json.loads(sh("summit-disk-health", "--json", timeout=20).stdout or "[]")
        except ValueError: data = []
        self.health = {d["model"]: d for d in data}
        GLib.idle_add(self.reload)

    def reload(self):
        for c in self.list.get_children(): self.list.remove(c)
        for d in disks():
            self.list.pack_start(self.disk_card(d), False, False, 0)
        self.list.show_all(); return False

    def disk_card(self, d):
        system = "/" in d["all_mounts"]
        storage = STORAGE_MNT in d["all_mounts"] or any(n in d["labels"] for n in summit_device.HD_NAMES)
        ssd = str(d.get("rota")) in ("0", "False", "false")
        usb = d.get("tran") == "usb"
        model = (d.get("model") or "Drive").strip().replace("_", " ")
        kind = ("SSD" if ssd else "Hard drive") + (" · USB" if usb else " · internal")
        head = Gtk.Box(spacing=14)
        icon = Gtk.Image.new_from_icon_name("drive-harddisk-solidstate" if ssd else "drive-harddisk", Gtk.IconSize.DIALOG)
        icon.set_pixel_size(48); head.pack_start(icon, False, False, 0)
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        badge = " — <b>Startup disk</b>" if system else (f" — <b>{HD_NAME} storage</b>" if storage else "")
        t.pack_start(label(f"<b>{GLib.markup_escape_text(model)}</b>{badge}", markup=True), False, False, 0)
        t.pack_start(label(f"{human(int(d.get('size') or 0))} {kind}", "summit-subtle"), False, False, 0)
        h = self.health.get((d.get("model") or "").strip())
        if h:
            mark = {"ok": "✅", "warning": "⚠️", "critical": "⛔"}.get(h["status"], "")
            t.pack_start(label(f"{mark} {h['text']}", "summit-subtle"), False, False, 0)
        head.pack_start(t, True, True, 0)
        box = [head]
        mp = "/" if system else (STORAGE_MNT if STORAGE_MNT in d["all_mounts"] else (d["all_mounts"][0] if d["all_mounts"] else None))
        if mp:
            u = usage(mp)
            if u and u[0] > 0:
                bar = Gtk.LevelBar(); bar.set_min_value(0); bar.set_max_value(1); bar.set_value(u[1] / u[0])
                bar.set_size_request(-1, 10)
                box += [bar, label(f"{human(u[1])} used of {human(u[0])} · {human(u[0]-u[1])} free", "summit-subtle")]
        actions = Gtk.Box(spacing=8)
        if storage and STORAGE_MNT in d["all_mounts"]:
            o = Gtk.Button(label=f"Open {HD_NAME}"); o.connect("clicked", lambda *_: subprocess.Popen(["thunar", STORAGE_MNT])); actions.pack_start(o, False, False, 0)
        elif not system and not usb and not LIVE:
            b = Gtk.Button(label="Use This Drive for Storage…"); b.get_style_context().add_class("suggested-action")
            b.connect("clicked", self.setup, d); actions.pack_start(b, False, False, 0)
            box.append(label(f"Turns this drive into “{HD_NAME}”: extra space for your Documents, Downloads, Pictures, "
                             "Music, Videos and Time Machine backups, while Summit runs fast from the SSD.", "summit-subtle"))
        elif not system and LIVE:
            box.append(label("Install Summit first, then set this drive up for storage here.", "summit-subtle"))
        if actions.get_children(): box.append(actions)
        return card(*box)

    def setup(self, _b, d):
        model = (d.get("model") or "this drive").strip().replace("_", " ")
        dlg = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True, message_type=Gtk.MessageType.WARNING,
                                buttons=Gtk.ButtonsType.NONE, text=f"Erase “{model}” and use it for storage?")
        what = ", ".join(sorted(set(c.get("fstype") or "?" for c in (d.get("children") or [])))) or "no partitions"
        dlg.format_secondary_text(f"Everything on this {human(int(d.get('size') or 0))} drive will be erased (currently: {what}). "
                                  "This can't be undone. Back up anything you need first.")
        move = Gtk.CheckButton(label=f"Keep my Documents, Downloads, Pictures, Music and Videos on {HD_NAME}", active=True)
        move.set_margin_start(12); move.set_margin_end(12)
        dlg.get_message_area().pack_start(move, False, False, 6); move.show()
        dlg.add_button("Cancel", Gtk.ResponseType.CANCEL)
        er = dlg.add_button("Erase and Set Up", Gtk.ResponseType.OK); er.get_style_context().add_class("destructive-action")
        r = dlg.run(); move_folders = move.get_active(); dlg.destroy()
        if r != Gtk.ResponseType.OK: return
        spin = Gtk.Dialog(title=f"Setting up {HD_NAME}", transient_for=self.get_toplevel(), modal=True)
        spin.set_default_size(380, 140); spin.set_resizable(False)
        bx = spin.get_content_area(); bx.set_spacing(12); bx.set_margin_top(18); bx.set_margin_bottom(18); bx.set_margin_start(24); bx.set_margin_end(24)
        sp = Gtk.Spinner(); sp.start(); bx.add(sp); bx.add(label("Erasing and preparing the drive…", xalign=0.5)); spin.show_all()
        def work():
            r = sh("pkexec", "/usr/local/libexec/summit-storage-helper", "setup", d["path"], HD_NAME, timeout=600)
            msg = None
            if r.returncode == 0 and move_folders:
                msg = relocate_folders()
            GLib.idle_add(done, r, msg)
        def done(r, msg):
            spin.destroy()
            if r.returncode == 0:
                m = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True, message_type=Gtk.MessageType.INFO,
                                      buttons=Gtk.ButtonsType.OK, text=f"{HD_NAME} is ready")
                m.format_secondary_text("It appears in Files' sidebar. " + (msg or "")); m.run(); m.destroy()
            elif r.returncode not in (126, 127):
                m = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True, message_type=Gtk.MessageType.ERROR,
                                      buttons=Gtk.ButtonsType.OK, text="Couldn't set up the drive")
                m.format_secondary_text((r.stderr or "").strip()[-400:]); m.run(); m.destroy()
            self.reload(); return False
        threading.Thread(target=work, daemon=True).start()

def relocate_folders():
    base = os.path.join(STORAGE_MNT, USER)
    if not os.path.isdir(base): return "Your folders stayed on the SSD."
    moved = []
    for name in ("Documents", "Downloads", "Pictures", "Music", "Videos"):
        src = os.path.join(HOME, name); dst = os.path.join(base, name)
        os.makedirs(dst, exist_ok=True)
        if os.path.islink(src): continue
        if os.path.isdir(src):
            for item in os.listdir(src):
                target = os.path.join(dst, item)
                if not os.path.exists(target): shutil.move(os.path.join(src, item), target)
            try: os.rmdir(src)
            except OSError: continue
        os.symlink(dst, src); moved.append(name)
    return (", ".join(moved) + f" now live on {HD_NAME}.") if moved else ""

# ======================================================================= Sharing
def active(unit): return sh("systemctl", "is-active", "--quiet", unit).returncode == 0
def autostart_path(key): return os.path.join(AUTOSTART, f"summit-{key}.desktop")
def set_autostart(key, name, cmd, on):
    p = autostart_path(key)
    if on:
        os.makedirs(AUTOSTART, exist_ok=True)
        with open(p, "w") as f:
            f.write(f"[Desktop Entry]\nType=Application\nName={name}\nExec={cmd}\nNoDisplay=true\nX-XFCE-Autostart-Override=true\n")
    elif os.path.exists(p): os.remove(p)
def tm_enabled():
    try: return "fruit:time machine = yes" in open("/etc/samba/smb.conf").read()
    except OSError: return False

class SwitchRow(Gtk.Box):
    def __init__(self, icon, title, subtitle, on, toggled, extra=None):
        super().__init__(spacing=14)
        img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.DND); img.set_pixel_size(32)
        self.pack_start(img, False, False, 0)
        txt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        txt.pack_start(label(f"<b>{GLib.markup_escape_text(title)}</b>", markup=True), False, False, 0)
        self.sub = label(f"<small>{subtitle}</small>", "summit-subtle", markup=True); txt.pack_start(self.sub, False, False, 0)
        if extra: txt.pack_start(extra, False, False, 4)
        self.pack_start(txt, True, True, 0)
        self.switch = Gtk.Switch(active=on, valign=Gtk.Align.CENTER); self._state = bool(on)
        self.switch.connect("notify::active", self._flip, toggled)
        self.pack_end(self.switch, False, False, 0)
    def _flip(self, sw, _p, cb):
        want = sw.get_active()
        # Only a real change runs the action. Putting the switch back after a cancelled or failed change is not
        # one: GTK reports that move a moment later, after this handler has finished, and treating it as a new
        # change would ask again (for a password, or to turn the opposite way) in an endless loop.
        if want == self._state: return
        # the switch rests while its change is under way (a password prompt can take a while)
        sw.set_sensitive(False)
        try: ok = cb(want)
        finally: sw.set_sensitive(True)
        if ok is False: self.set_quietly(self._state)
        else: self._state = want
    def set_quietly(self, on):
        """Move the switch without running its action."""
        self._state = bool(on); self.switch.set_active(self._state)
    def set_subtitle(self, markup):
        self.sub.set_markup(f"<small>{markup}</small>")

class SharingPage(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.pack_start(card(section("Sharing", f"Your Mac finds {THIS} as {HOST}.local on the same Wi-Fi. Everything here is off until you turn it on.")), False, False, 0)
        self.pack_start(self.apple_card(), False, False, 0)
        self.tm_spin = Gtk.SpinButton.new_with_range(50, 4000, 50); self.tm_spin.set_value(300)
        tm = Gtk.Box(spacing=8)
        self.tm_check = Gtk.CheckButton(label="Also accept Time Machine backups, up to", active=tm_enabled())
        tm.pack_start(self.tm_check, False, False, 0); tm.pack_start(self.tm_spin, False, False, 0); tm.pack_start(Gtk.Label(label="GB"), False, False, 0)
        where = f"on {HD_NAME}" if os.path.ismount(STORAGE_MNT) else "on the startup disk"
        rows = [
            SwitchRow("folder-remote", "File Sharing", f"Your Mac: Finder → Network → <b>{HOST}</b>, or Go → Connect to Server → <tt>smb://{HOST}.local</tt>. Sign in as <b>{USER}</b>. Backups are stored {where}.", active("smbd"), self.toggle_files, tm),
            SwitchRow("preferences-desktop-remote-desktop", "Screen Sharing", f"Your Mac: Finder → Network → <b>{HOST}</b> → Share Screen.", os.path.exists(autostart_path("screen-sharing")), self.toggle_screen),
            SwitchRow("video-display", "AirPlay Receiver", f"Your Mac: Control Center → Screen Mirroring → pick {THIS}.", os.path.exists(autostart_path("airplay")), self.toggle_airplay),
            SwitchRow("input-keyboard", "Keyboard & Mouse Sharing", "Use your MacBook's keyboard and trackpad here, with a shared clipboard. Install <b>Deskflow</b> on the Mac and make it the server; here choose <i>Client</i>.", os.path.exists(autostart_path("barrier")), self.toggle_barrier),
            SwitchRow("utilities-terminal", "Remote Login (SSH)", f"From Terminal on your Mac: <tt>ssh {USER}@{HOST}.local</tt>", active("ssh"), self.toggle_ssh),
        ]
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        for i, r in enumerate(rows):
            if i: box.pack_start(Gtk.Separator(), False, False, 0)
            box.pack_start(r, False, False, 0)
        self.pack_start(card(box), False, False, 0)

    # ---- Apple devices and Apple Account
    def apple_card(self):
        def action_row(icon, title, subtitle, button, cb):
            r = Gtk.Box(spacing=14)
            img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.DND); img.set_pixel_size(32); r.pack_start(img, False, False, 0)
            txt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            txt.pack_start(label(f"<b>{GLib.markup_escape_text(title)}</b>", markup=True), False, False, 0)
            txt.pack_start(label(f"<small>{subtitle}</small>", "summit-subtle", markup=True), False, False, 0)
            r.pack_start(txt, True, True, 0)
            if button:
                b = Gtk.Button(label=button, valign=Gtk.Align.CENTER); b.connect("clicked", lambda *_: cb()); r.pack_end(b, False, False, 0)
            r.text_box = txt
            return r
        cable = ("Connect it with its cable and tap <b>Trust</b> on the device. It then appears in Files, with its photos and app documents."
                 if shutil.which("usbmuxd") or os.path.exists("/usr/sbin/usbmuxd") else
                 "Support for this is still being installed; it will be ready after the next restart.")
        self.macs_row = action_row("network-workgroup", "Macs on this network", "Looking…", None, None)
        self.macs_box = Gtk.Box(spacing=8); self.macs_row.text_box.pack_start(self.macs_box, False, False, 4)
        rows = [
            action_row("summit-icloud", "iCloud", "Mail, Photos, iCloud Drive, Notes, Reminders, Calendar, Find My, Pages, Numbers and Keynote from your Apple Account, "
                       "each in its own window. You sign in on Apple's own page.", "Open", lambda: subprocess.Popen(["summit-icloud"], start_new_session=True)),
            action_row("summit-drop", "Summit Drop", "Send photos and files to and from an iPhone, iPad or Mac on the same Wi-Fi. The Apple device only needs its "
                       "Camera and Safari.", "Open", lambda: subprocess.Popen(["summit-drop"], start_new_session=True)),
            action_row("phone", "iPhone and iPad by cable", cable, None, None),
            self.macs_row,
            SwitchRow("audio-speakers", "AirPlay Speakers", "Play this computer's sound on an Apple TV, HomePod or AirPlay speaker: when on, they are listed as outputs "
                      "in the sound menu.", os.path.exists(autostart_path("airplay-speakers")), self.toggle_airplay_speakers),
        ]
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.pack_start(label("<b>Apple devices and Apple Account</b>", markup=True), False, False, 0)
        for i, r in enumerate(rows):
            if i: box.pack_start(Gtk.Separator(), False, False, 0)
            box.pack_start(r, False, False, 0)
        threading.Thread(target=self.find_macs, daemon=True).start()
        return card(box)

    def find_macs(self):
        """Macs sharing files on this network (Bonjour), so their shared folders are one click away."""
        hosts = {}
        r = sh("avahi-browse", "-tpr", "_smb._tcp", timeout=12)
        me = HOST.lower()
        for line in (r.stdout or "").splitlines():
            f = line.split(";")
            if len(f) > 7 and f[0] == "=" and f[2] == "IPv4":
                host = f[6]
                if host.lower().split(".")[0] != me: hosts.setdefault(host, re.sub(r"\\(\d{3})", lambda m: chr(int(m.group(1))), f[3]))
        GLib.idle_add(self.show_macs, hosts)

    def show_macs(self, hosts):
        sub = self.macs_row.text_box.get_children()[1]
        if not hosts:
            sub.set_markup("<small>None found. On the Mac, turn on <b>System Settings → General → Sharing → File Sharing</b>, then reopen this page.</small>")
            return False
        sub.set_markup("<small>Open a Mac's shared folders in Files. Sign in with your name and password on that Mac.</small>")
        for host, name in sorted(hosts.items(), key=lambda kv: kv[1].lower())[:6]:
            b = Gtk.Button(label=name); b.set_tooltip_text(f"smb://{host}")
            b.connect("clicked", lambda _b, h=host: subprocess.Popen(["thunar", f"smb://{h}/"], start_new_session=True))
            self.macs_box.pack_start(b, False, False, 0)
        self.macs_box.show_all()
        return False

    def toggle_airplay_speakers(self, on):
        if on:
            r = sh("pactl", "load-module", "module-raop-discover")
            if r.returncode != 0:
                m = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True, message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.OK,
                                      text="AirPlay speakers couldn't be turned on")
                m.format_secondary_text((r.stderr or "The sound system didn't accept it.").strip()[-300:]); m.run(); m.destroy(); return False
            sh("summit-connect-agent", "fw-open-speakers")
            set_autostart("airplay-speakers", "AirPlay Speakers", "summit-connect-agent speakers", True)
        else:
            set_autostart("airplay-speakers", "", "", False); sh("summit-connect-agent", "stop-speakers")
        return True

    def ask_password(self, title, text, max_len=0):
        d = Gtk.Dialog(title=title, transient_for=self.get_toplevel(), modal=True)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK); d.set_default_response(Gtk.ResponseType.OK)
        b = d.get_content_area(); b.set_spacing(8); b.set_margin_start(16); b.set_margin_end(16); b.set_margin_top(12)
        lab = Gtk.Label(label=text, wrap=True, xalign=0, max_width_chars=48); b.add(lab)
        e1 = Gtk.Entry(visibility=False, activates_default=True, placeholder_text="Password")
        e2 = Gtk.Entry(visibility=False, activates_default=True, placeholder_text="Verify password")
        if max_len: e1.set_max_length(max_len); e2.set_max_length(max_len)
        b.add(e1); b.add(e2); d.show_all()
        while True:
            if d.run() != Gtk.ResponseType.OK: d.destroy(); return None
            if not e1.get_text(): continue
            if e1.get_text() != e2.get_text(): lab.set_text("The passwords don't match. Try again."); continue
            pw = e1.get_text(); d.destroy(); return pw

    def helper(self, *args, stdin=None):
        r = wait_for(sh, "pkexec", "/usr/local/libexec/summit-connect-helper", *args, input=stdin, timeout=120)
        if r.returncode in (126, 127): return False
        if r.returncode != 0:
            m = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True, message_type=Gtk.MessageType.ERROR,
                                  buttons=Gtk.ButtonsType.OK, text=(r.stderr or "Something went wrong.").strip()); m.run(); m.destroy(); return False
        return True

    def toggle_files(self, on):
        if not on: return self.helper("files-off")
        pw = self.ask_password("File Sharing", f"Choose the password your Mac will use to connect as “{USER}”. Your login password is fine.")
        if pw is None: return False
        tm = int(self.tm_spin.get_value()) if self.tm_check.get_active() else 0
        return self.helper("files-on", str(tm), stdin=pw + "\n")
    def toggle_screen(self, on):
        if not on:
            set_autostart("screen-sharing", "", "", False); sh("summit-connect-agent", "stop-screen"); return True
        pw = self.ask_password("Screen Sharing", "Choose a Screen Sharing password (up to 8 characters).", max_len=8)
        if pw is None: return False
        os.makedirs(os.path.join(HOME, ".vnc"), exist_ok=True)
        if sh("x11vnc", "-storepasswd", pw, os.path.join(HOME, ".vnc", "passwd")).returncode != 0: return False
        set_autostart("screen-sharing", "Screen Sharing", "summit-connect-agent screen", True)
        subprocess.Popen(["summit-connect-agent", "screen"], start_new_session=True); return True
    def toggle_airplay(self, on):
        if not on:
            set_autostart("airplay", "", "", False); sh("summit-connect-agent", "stop-airplay"); return True
        set_autostart("airplay", "AirPlay Receiver", "summit-connect-agent airplay", True)
        subprocess.Popen(["summit-connect-agent", "airplay"], start_new_session=True); return True
    def kvm_command(self):
        """Keyboard & Mouse Sharing: Barrier where the system has it, otherwise Deskflow from the Summit Store."""
        if shutil.which("barrier"): return ["barrier"]
        for base in (os.path.join(HOME, ".local/share/flatpak"), "/var/lib/flatpak"):
            if os.path.isdir(os.path.join(base, "app", "org.deskflow.deskflow")): return ["flatpak", "run", "org.deskflow.deskflow"]
        return None

    def toggle_barrier(self, on):
        if not on:
            set_autostart("barrier", "", "", False)
            for n in ("barrier", "barrierc", "deskflow", "deskflow-core"): sh("pkill", "-u", USER, "-x", n)
            return True
        cmd = self.kvm_command()
        if not cmd:
            m = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True, message_type=Gtk.MessageType.INFO,
                                  buttons=Gtk.ButtonsType.NONE, text="Install Deskflow first")
            m.format_secondary_text("Keyboard & Mouse Sharing uses the free app Deskflow, on this computer and on your Mac. "
                                    "Get it from the Summit Store (search for Deskflow), then turn this on again.")
            m.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Open Summit Store", Gtk.ResponseType.OK)
            if m.run() == Gtk.ResponseType.OK: subprocess.Popen(["summit-appstore"], start_new_session=True)
            m.destroy(); return False
        set_autostart("barrier", "Keyboard & Mouse Sharing", " ".join(cmd), True)
        subprocess.Popen(cmd, start_new_session=True); return True
    def toggle_ssh(self, on): return self.helper("ssh-on" if on else "ssh-off")

# ======================================================================= Mouse & Trackpad
# ======================================================================= Privacy & Security
FIREWALL = "/usr/local/sbin/summit-firewall"
ENCRYPT = "/usr/local/sbin/summit-encrypt-home"
SEC_HELPER = "/usr/local/libexec/summit-security-helper"
OPEN_NAMES = {"ssh": "Remote Login", "files": "File Sharing", "screen": "Screen Sharing", "airplay": "AirPlay Receiver",
              "drop": "Summit Drop", "speakers": "AirPlay Speakers"}

class SecurityPage(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.pack_start(card(section("Privacy & Security",
            "Summit blocks other devices from connecting to this computer, checks every Summit update before installing it, "
            "and installs Debian's security fixes by itself every day.")), False, False, 0)
        # Each reading below runs a small program, so the page shows at once and fills itself in a moment later.
        # --- firewall
        self.fw_row = SwitchRow("security-high", "Firewall", "Checking…", True, self.toggle_firewall)
        self.fw_row.switch.set_sensitive(False)
        self.pack_start(card(self.fw_row), False, False, 0)
        # --- home folder encryption
        self.enc_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.pack_start(card(self.enc_box), False, False, 0)
        self.show_encryption({"state": "checking"})
        # --- updates, security fixes, kernel
        self.status_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        # (a wrapping text from the start: GTK decides once how a card measures its height, and a card that starts
        # out empty would never grow to fit the rows that arrive later)
        self.status_box.pack_start(label("Checking…", "summit-subtle"), False, False, 0)
        self.pack_start(card(self.status_box), False, False, 0)
        def read():
            try: up = json.loads(sh(SUMMIT_UPDATE, "status").stdout or "{}")
            except ValueError: up = {}
            return self.firewall_state(), self.encryption_state(), up
        in_background(read, lambda r: self.fill(*r))

    def fill(self, fw, enc, up):
        self.fw_row.set_quietly(fw["state"] == "on"); self.fw_row.set_subtitle(self.firewall_text(fw))
        self.fw_row.switch.set_sensitive(True)
        self.show_encryption(enc)
        signed = bool(up.get("signed_updates"))
        auto = os.path.exists("/etc/apt/apt.conf.d/20summit-auto-upgrades") and os.path.exists("/usr/bin/unattended-upgrade")
        for c in self.status_box.get_children(): c.destroy()
        for ok, title, text in (
            (signed, "Signed Summit updates", "Every Summit update carries a digital signature. This computer checks it, and checks every file "
                     "against it, before anything is installed. An update that was altered on the way, or that did not come from Summit, is refused."
                     if signed else "Summit updates are not being checked yet. They will be after the next update."),
            (auto, "Automatic security fixes", "Debian's security fixes for the programs on this computer are downloaded and installed in the "
                   "background every day." if auto else "Turned off."),
            self.kernel_row()):
            r = Gtk.Box(spacing=14)
            # the same 32-pixel column as the rows above, so every title on the page lines up
            img = Gtk.Image.new_from_icon_name("emblem-ok-symbolic" if ok else "dialog-warning-symbolic", Gtk.IconSize.DND)
            img.set_pixel_size(22); img.set_size_request(32, -1)
            r.pack_start(img, False, False, 0)
            t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            t.pack_start(label(f"<b>{title}</b>", markup=True), False, False, 0)
            t.pack_start(label(f"<small>{GLib.markup_escape_text(text)}</small>", "summit-subtle", markup=True), False, False, 0)
            r.pack_start(t, True, True, 0); self.status_box.pack_start(r, False, False, 0)
        self.status_box.show_all()

    def kernel_row(self):
        """(ok, title, text) for the system kernel, from what summit-kernel last did."""
        running = os.uname().release
        try: last = open("/var/lib/summit-kernel/status").read().split()
        except OSError: last = []
        if last[:1] == ["ok"] and len(last) > 1 and last[1] != running and "restart" in last:
            return False, "System kernel", f"A newer kernel with security fixes ({last[1].split('+')[0]}) is installed. Restart the computer to start using it."
        if last[:1] == ["error"]:
            return False, "System kernel", "The newest kernel with security fixes could not be downloaded; Summit tries again with the next update. " \
                                           f"Running {running.split('+')[0]}."
        return True, "System kernel", f"Kernel {running.split('+')[0]}. Kernel security fixes arrive with Summit updates, together with the Wi-Fi and Magic Mouse drivers built for them."

    # ---- firewall
    def firewall_state(self):
        r = sh(FIREWALL, "status")
        out = {"state": "on", "loaded": "no", "open": ""}
        for part in (r.stdout or "").strip().split(" "):
            k, _, v = part.partition("=")
            if k in out: out[k] = v
        out["open"] = (r.stdout or "").split("open=", 1)[1].strip() if "open=" in (r.stdout or "") else ""
        return out

    def firewall_text(self, fw):
        if fw["state"] == "off":
            return "<b>Off.</b> Any device that can reach this computer may connect to anything that is listening."
        opened = [OPEN_NAMES.get(x, x) for x in fw["open"].split() if x]
        t = "Other devices cannot start a connection to this computer. Everything you start yourself (websites, updates, AirPlay to a TV) works as usual."
        if opened:
            t += " Open to devices on the same network only, because you switched them on: " + GLib.markup_escape_text(", ".join(opened)) + "."
        if fw["loaded"] == "no":
            t += " <b>The firewall is not running right now; restart the computer.</b>"
        return t

    def toggle_firewall(self, on):
        if not on:
            m = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True, message_type=Gtk.MessageType.WARNING,
                                  buttons=Gtk.ButtonsType.NONE, text="Turn the firewall off?")
            m.format_secondary_text("Any device that can reach this computer could then connect to it. "
                                    "Sharing features already open only what they need, so this is rarely necessary.")
            m.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Turn Off", Gtk.ResponseType.OK)
            go = m.run() == Gtk.ResponseType.OK; m.destroy()
            if not go: return False
        r = wait_for(sh, "pkexec", SEC_HELPER, "firewall-on" if on else "firewall-off", timeout=60)
        ok = r.returncode == 0
        GLib.timeout_add(300, self.update_firewall_text)
        if not ok and r.returncode not in (126, 127):
            self.error("The firewall setting could not be changed", r.stderr)
        return ok

    def update_firewall_text(self):
        in_background(self.firewall_state, lambda fw: self.fw_row.set_subtitle(self.firewall_text(fw)))
        return False

    # ---- home folder encryption
    def encryption_state(self):
        try: return json.loads(sh(ENCRYPT, "status").stdout)
        except ValueError: return {"state": "unavailable"}

    def refresh_encryption(self):
        in_background(self.encryption_state, self.show_encryption)

    def show_encryption(self, st):
        for c in self.enc_box.get_children(): c.destroy()
        state = st.get("state")
        head = Gtk.Box(spacing=14)
        img = Gtk.Image.new_from_icon_name("dialog-password", Gtk.IconSize.DND); img.set_pixel_size(32)
        head.pack_start(img, False, False, 0)
        txt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        txt.pack_start(label("<b>Home Folder Encryption</b>", markup=True), False, False, 0)
        if state == "on":
            msg = ("<b>On.</b> Your files are stored scrambled on the drive and are unlocked when you sign in with your password. "
                   "If the drive is removed, or before you have signed in, they cannot be read.")
            if not st.get("recovery_key"): msg += " This home folder has no recovery key."
        elif state == "waiting":
            msg = "<b>Almost done.</b> Your home folder is encrypted. The unencrypted copy is erased a moment after you sign in."
        elif state in ("prepared", "copying"):
            msg = "<b>In progress.</b> Encryption was started but has not finished."
        elif state == "off":
            msg = ("<b>Off.</b> Encrypt your home folder so your documents, photos, browser data and passwords cannot be read "
                   "if this computer or its drive is stolen. You will need your login password and a few minutes; you are signed out while your files are moved.")
        elif state == "checking":
            msg = "Checking…"
        else:
            msg = "Not available on this computer."
        if st.get("error"): msg += "\n<b>Last attempt:</b> " + GLib.markup_escape_text(st["error"])
        txt.pack_start(label(f"<small>{msg}</small>", "summit-subtle", markup=True), False, False, 0)
        head.pack_start(txt, True, True, 0)
        if state == "off":
            b = Gtk.Button(label="Encrypt…", valign=Gtk.Align.CENTER); b.connect("clicked", lambda *_: self.encrypt())
            head.pack_end(b, False, False, 0)
        elif state == "prepared":
            b = Gtk.Button(label="Cancel", valign=Gtk.Align.CENTER)
            b.connect("clicked", lambda b: (b.set_sensitive(False), wait_for(sh, "pkexec", SEC_HELPER, "encrypt-cancel", timeout=120),
                                            self.refresh_encryption()))
            head.pack_end(b, False, False, 0)
        self.enc_box.pack_start(head, False, False, 0); self.enc_box.show_all()
        return False

    def encrypt(self):
        top = self.get_toplevel()
        d = Gtk.Dialog(title="Encrypt Home Folder", transient_for=top, modal=True)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Continue", Gtk.ResponseType.OK); d.set_default_response(Gtk.ResponseType.OK)
        b = d.get_content_area(); b.set_spacing(10); b.set_margin_start(18); b.set_margin_end(18); b.set_margin_top(14); b.set_margin_bottom(6)
        b.add(label("<b>Encrypt your home folder</b>", markup=True))
        b.add(label("1. Type your login password. Summit then shows you a recovery key: write it down. It is the only way in if your "
                    "password is ever lost or reset.\n2. Save your work. Summit signs you out and moves your files into the encrypted "
                    "folder. This takes a few minutes, longer with many files.\n3. Sign in again with your password.\n\n"
                    "Your original files are kept untouched until you have signed in successfully, so nothing is lost if something goes wrong. "
                    "After that they are overwritten and erased. Files you deleted before today may still be recoverable from the drive; "
                    "encryption protects everything you keep from now on."))
        e = Gtk.Entry(visibility=False, activates_default=True, placeholder_text="Your login password"); b.add(e)
        err = label("", "summit-subtle"); b.add(err)
        d.show_all()
        while True:
            if d.run() != Gtk.ResponseType.OK: d.destroy(); return
            pw = e.get_text()
            if not pw: continue
            err.set_text("Checking… (Summit asks for an administrator's password next)")
            d.set_response_sensitive(Gtk.ResponseType.OK, False)
            r = wait_for(sh, "pkexec", SEC_HELPER, "encrypt-start", input=pw + "\n", timeout=600)
            d.set_response_sensitive(Gtk.ResponseType.OK, True)
            if r.returncode in (126, 127): err.set_text(""); continue
            if r.returncode == 2 and "not right" in (r.stderr or ""):
                err.set_text("That password is not right."); e.set_text(""); continue
            if r.returncode != 0:
                d.destroy(); self.error("Encryption could not be started", r.stderr); self.refresh_encryption(); return
            try: key = json.loads(r.stdout)["recovery_key"]
            except (ValueError, KeyError):
                d.destroy(); self.error("Encryption could not be started", "No recovery key came back."); self.refresh_encryption(); return
            break
        d.destroy(); pw = None
        self.show_recovery_key(key)

    def show_recovery_key(self, key):
        top = self.get_toplevel()
        d = Gtk.Dialog(title="Your Recovery Key", transient_for=top, modal=True)
        d.add_buttons("Cancel Encryption", Gtk.ResponseType.CANCEL, "Sign Out and Encrypt", Gtk.ResponseType.OK)
        go = d.get_widget_for_response(Gtk.ResponseType.OK); go.set_sensitive(False); go.get_style_context().add_class("suggested-action")
        b = d.get_content_area(); b.set_spacing(12); b.set_margin_start(18); b.set_margin_end(18); b.set_margin_top(14); b.set_margin_bottom(6)
        b.add(label("<b>Write this recovery key down and keep it somewhere safe, away from this computer.</b>", markup=True))
        k = Gtk.Label(label=key, selectable=True); k.get_style_context().add_class("summit-recovery-key")
        prov = Gtk.CssProvider(); prov.load_from_data(b".summit-recovery-key { font-family: 'JetBrains Mono', monospace; font-size: 20pt; font-weight: 700; letter-spacing: 2px; padding: 12px; }")
        k.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        b.add(k)
        b.add(label("It is shown only this once. If you forget your password, or someone resets it, this key is the only way to get to your files. "
                    "Summit cannot recover them without it.", "summit-subtle"))
        chk = Gtk.CheckButton(label="I have written down my recovery key"); b.add(chk)
        chk.connect("toggled", lambda c: go.set_sensitive(c.get_active()))
        b.add(label("Save your work in other apps first: you will be signed out.", "summit-subtle"))
        d.show_all()
        resp = d.run(); d.destroy()
        if resp != Gtk.ResponseType.OK:
            wait_for(sh, "pkexec", SEC_HELPER, "encrypt-cancel", timeout=120); self.refresh_encryption(); return
        r = wait_for(sh, "pkexec", SEC_HELPER, "encrypt-finish", timeout=120)
        if r.returncode != 0:
            self.error("Encryption could not be finished", r.stderr); self.refresh_encryption()

    def error(self, title, detail):
        m = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True, message_type=Gtk.MessageType.ERROR,
                              buttons=Gtk.ButtonsType.OK, text=title)
        m.format_secondary_text((detail or "Something went wrong.").strip()[-400:]); m.run(); m.destroy()


# ======================================================================= Memory (on the Storage page)
MEMORY = "/usr/local/sbin/summit-memory"
def gbytes(n):
    return f"{n / 1e9:.1f} GB".replace(".0 GB", " GB") if n >= 1e8 else f"{max(0, n) / 1e6:.0f} MB"

class MemoryCard(Gtk.Box):
    """Compressed memory, and the SSD for what is used least once that is full (see summit-memory)."""
    WHY_OFF = {"off": "Off. Only compressed memory is used; if memory runs out, apps may be closed to make room.",
               "encrypted": "Off while a home folder is encrypted: memory moved to the drive could hold readable pieces of your files.",
               "space": "Off: the startup drive needs more free space first.",
               "live": "Off while Summit runs from the USB installer.",
               "filesystem": "Not possible on this drive's file system.",
               "error": "This couldn't be set up, so Summit uses compressed memory only. Restart to try again."}
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        ram = 0
        try: ram = next(int(l.split()[1]) * 1024 for l in open("/proc/meminfo") if l.startswith("MemTotal"))
        except (OSError, StopIteration, ValueError): pass
        box.pack_start(section("Memory", f"{round(ram / 2 ** 30)} GB built in. Summit compresses memory that apps haven't used "
                               "for a while, so it holds a lot more. When even that fills up, the parts used least move to the SSD "
                               "instead of apps being closed, and come back by themselves when needed — the way a Mac does it."), False, False, 0)
        self.row = SwitchRow("drive-harddisk-solidstate", "Use the SSD when memory is full", "Checking…", True, self.toggle)
        self.row.switch.set_sensitive(False)
        box.pack_start(self.row, False, False, 0)
        self.now = label("", "summit-subtle"); box.pack_start(self.now, False, False, 0)
        self.pack_start(card(box), False, False, 0)
        self.refresh()
        self._timer = GLib.timeout_add_seconds(3, self.refresh)
        self.connect("destroy", lambda *_: GLib.source_remove(self._timer))

    def refresh(self):
        def read():
            try: return json.loads(sh(MEMORY, "status", timeout=10).stdout or "{}")
            except ValueError: return {}
        in_background(read, self.show)
        return True

    def show(self, st):
        if not st: self.row.set_subtitle("Not available."); return
        mode, reason, on = st.get("mode", ""), st.get("reason", ""), bool(st.get("setting", True))
        sw = st.get("swapfile") or {}
        if mode == "tiered":
            text = f"On. {gbytes(sw.get('size', 0))} of the SSD is set aside; nothing is written there until memory is really full."
        elif mode.endswith("-later") or not mode:
            text = "Changes at the next restart." if mode else "Starts at the next restart."
        else:
            text = self.WHY_OFF.get(reason, "Off.")
        self.row.set_quietly(on and reason != "encrypted")
        self.row.switch.set_sensitive(reason not in ("encrypted", "live", "filesystem"))
        self.row.set_subtitle(GLib.markup_escape_text(text))
        holds, pool = st.get("compressed_holds", 0), st.get("compressed_pool", 0)
        if "zram" in st: holds, pool = st["zram"].get("holds", 0), st["zram"].get("pool", 0)
        parts = [f"{gbytes(holds)} squeezed into {gbytes(pool)} of memory" if holds > 5e7 else "nothing needs squeezing"]
        if sw.get("on_drive", 0) > 5e7: parts.append(f"{gbytes(sw['on_drive'])} resting on the SSD")
        self.now.set_text("Right now: " + ", ".join(parts) + f". {gbytes(st.get('available', 0))} free.")

    def toggle(self, on):
        r = wait_for(sh, "pkexec", SEC_HELPER, "memory-ssd-on" if on else "memory-ssd-off", timeout=900)
        GLib.timeout_add(400, self.refresh)
        if r.returncode not in (0, 126, 127):
            m = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True, message_type=Gtk.MessageType.ERROR,
                                  buttons=Gtk.ButtonsType.OK, text="The memory setting couldn't be changed")
            m.format_secondary_text((r.stderr or "").strip()[-300:]); m.run(); m.destroy()
        return r.returncode == 0


class MousePage(Gtk.Box):
    """Scrolling and gestures. Each switch is a small file in ~/.config/summit that summit-gestures (scrolling,
    swipes) and summit-wm-helper (green button) read, so changes apply at once."""
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.pack_start(card(section("Mouse & Trackpad", "Scrolling and gestures for a Magic Mouse, a Magic Trackpad, or any other mouse.")), False, False, 0)
        flag = lambda name: os.path.exists(os.path.join(CFG, name))
        try: natural = open(os.path.join(CFG, "natural-scroll")).read().strip() == "on"
        except OSError: natural = False
        scroll = [
            SwitchRow("input-mouse", "Natural scrolling", "The page follows your finger: swipe up and the content moves up, as on a Mac.", natural, self.set_natural),
            SwitchRow("input-touchpad", "Momentum scrolling", "Flick on the Magic Mouse and the page glides on, slowing to a stop. Touch the mouse to stop it at once.",
                      not flag("no-momentum"), lambda on: self.set_flag("no-momentum", not on)),
        ]
        more = [
            SwitchRow("input-tablet", "Swipe gestures", "<b>Magic Mouse:</b> one finger left or right for back and forward, two fingers to switch apps, "
                      "double-tap with two fingers for Apps.\n<b>Trackpad:</b> two fingers for back and forward, three to switch apps, three up for Apps, three down for the desktop.",
                      not flag("no-gestures"), lambda on: self.set_flag("no-gestures", not on)),
            SwitchRow("view-fullscreen", "Green button fills the screen", "The green window button makes a window full screen, as on a Mac. "
                      "Off: the window fills the space below the menu bar instead.", not flag("classic-maximize"), lambda on: self.set_flag("classic-maximize", not on)),
        ]
        for title, rows in (("Scrolling", scroll), ("Gestures and windows", more)):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
            box.pack_start(label(f"<b>{title}</b>", markup=True), False, False, 0)
            for i, r in enumerate(rows):
                if i: box.pack_start(Gtk.Separator(), False, False, 0)
                box.pack_start(r, False, False, 0)
            self.pack_start(card(box), False, False, 0)
        b = Gtk.Button(label="Pointer Speed and Buttons…", halign=Gtk.Align.START)
        b.connect("clicked", lambda *_: subprocess.Popen(["xfce4-mouse-settings"]))
        self.pack_start(card(section("More options", "Tracking speed, double-click speed and left-handed buttons."), b), False, False, 0)

    def set_flag(self, name, on):
        p = os.path.join(CFG, name); os.makedirs(CFG, exist_ok=True)
        try:
            if on: open(p, "w").close()
            elif os.path.exists(p): os.remove(p)
        except OSError: return False

    def set_natural(self, on):
        os.makedirs(CFG, exist_ok=True)
        try:
            with open(os.path.join(CFG, "natural-scroll"), "w") as f: f.write("on" if on else "off")
        except OSError: return False

# ======================================================================= Software Update
UPD = "/var/lib/summit-update"
def upd_json(name):
    try: return json.load(open(os.path.join(UPD, name)))
    except (OSError, ValueError): return {}
def upd_conf():
    c = {"repo": "", "branch": "main", "auto_install": False, "live": False, "interval_minutes": 360}
    try: c.update(json.load(open("/etc/summit/update.json")))
    except (OSError, ValueError): pass
    return c
def ago(t):
    if not t: return "never"
    d = int(time.time() - t)
    if d < 60: return "just now"
    if d < 3600: return f"{d // 60} min ago"
    if d < 86400: return f"{d // 3600} h ago"
    return time.strftime("%b %-d", time.localtime(t))

class UpdatePage(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._lock = False
        # --- status card
        self.icon = Gtk.Image.new_from_icon_name("summitos", Gtk.IconSize.DIALOG); self.icon.set_pixel_size(72)
        self.title = label("", "summit-hero"); self.sub = label("", "summit-subtle")
        self.spin = Gtk.Spinner()
        head = Gtk.Box(spacing=16); txt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        txt.pack_start(self.title, False, False, 0); txt.pack_start(self.sub, False, False, 0)
        head.pack_start(self.icon, False, False, 0); head.pack_start(txt, True, True, 0); head.pack_end(self.spin, False, False, 0)
        self.notes = label("", markup=True)
        self.btn_check = Gtk.Button(label="Check Now"); self.btn_check.connect("clicked", self.on_check)
        self.btn_install = Gtk.Button(label="Install Now"); self.btn_install.get_style_context().add_class("suggested-action")
        self.btn_install.connect("clicked", self.on_install)
        btns = Gtk.Box(spacing=8); btns.pack_start(self.btn_check, False, False, 0); btns.pack_start(self.btn_install, False, False, 0)
        self.pack_start(card(section("Software Update", "Summit checks for new versions and installs them for you."), head, self.notes, btns), False, False, 0)
        # --- settings card
        self.sw_auto = Gtk.Switch(valign=Gtk.Align.CENTER); self.sw_auto.connect("notify::active", self.on_switch, "auto_install")
        self.sw_live = Gtk.Switch(valign=Gtk.Align.CENTER); self.sw_live.connect("notify::active", self.on_switch, "live")
        self.sw_beta = Gtk.Switch(valign=Gtk.Align.CENTER); self.sw_beta.connect("notify::active", self.on_beta)
        def row(title, sub, w):
            b = Gtk.Box(spacing=12); t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            t.pack_start(label(f"<b>{title}</b>", markup=True), False, False, 0); t.pack_start(label(sub, "summit-subtle"), False, False, 0)
            b.pack_start(t, True, True, 0); b.pack_end(w, False, False, 0); return b
        self.src = label("", "summit-subtle")
        self.pack_start(card(section("Automatic updates"),
            row("Install updates automatically", "Checks every 6 hours and installs Summit updates in the background.", self.sw_auto),
            Gtk.Separator(),
            row("Beta updates", "Get new versions of Summit first, before everyone else, to try them out. They have had less "
                "testing, so now and then something may not work yet.", self.sw_beta),
            Gtk.Separator(),
            row("Live testing", "Checks every 2 minutes and installs every new change right away, refreshing the desktop without signing out. "
                "For trying out work in progress.", self.sw_live),
            self.src), False, False, 0)
        # --- history + system updates card
        self.hist = label("", "summit-subtle", markup=True)
        self.btn_back = Gtk.Button(label="Roll Back…"); self.btn_back.connect("clicked", self.on_rollback)
        sysb = Gtk.Button(label="Debian Security Updates…")
        sysb.connect("clicked", lambda *_: subprocess.Popen(["xfce4-terminal", "--title=System Updates", "-x", "sh", "-c",
                      "echo 'Checking Debian for security updates…'; sudo apt update && sudo apt full-upgrade; echo; read -p 'Press Return to close.' x"]))
        logb = Gtk.Button(label="Show Log"); logb.connect("clicked", self.on_log)
        hb = Gtk.Box(spacing=8); hb.pack_start(self.btn_back, False, False, 0); hb.pack_start(sysb, False, False, 0); hb.pack_start(logb, False, False, 0)
        self.pack_start(card(section("History", "Undo the last update if something isn't right. Debian security updates are separate."),
                             self.hist, hb), False, False, 0)
        self.refresh()
        self._timer = GLib.timeout_add_seconds(2, self.refresh)
        self.connect("destroy", lambda *_: GLib.source_remove(self._timer))

    def refresh(self):
        st, stat, av, c = upd_json("state.json"), upd_json("status.json"), upd_json("available.json"), upd_conf()
        ver = st.get("version") or next((l.split('"')[1].split()[2] for l in open("/etc/os-release") if l.startswith("PRETTY_NAME=")), "")
        busy = stat.get("state") in ("checking", "installing")
        self.spin.start() if busy else self.spin.stop(); self.spin.set_visible(busy)
        if stat.get("state") == "installing":
            self.title.set_text(stat.get("message", "Installing…")); self.sub.set_text("You can keep working.")
        elif av:
            self.title.set_text(f"Summit OS {av.get('version')} is available")
            self.sub.set_text(f"You have Summit OS {ver}.")
        elif stat.get("state") == "error":
            # in plain words; the technical reason is in Show Log
            msg = stat.get("message") or "Something went wrong."
            if msg.startswith("Couldn't reach"):
                msg += f" Check that {THIS} is online. Summit tries again by itself."
            else:
                msg += " Show Log has the details."
            self.title.set_text(f"Summit OS {ver}"); self.sub.set_text(msg)
        else:
            self.title.set_text(f"Summit OS {ver}")
            self.sub.set_text(("Up to date · " if stat.get("state") in ("idle", "installed") else "") + f"Last checked {ago(stat.get('last_check'))}")
        notes = av.get("notes") if av else st.get("notes")
        hdr = "What's new" if av else ("Installed " + ago(st.get("installed_at")) if st.get("installed_at") else "")
        self.notes.set_markup((f"<b>{hdr}</b>\n" + "\n".join("• " + GLib.markup_escape_text(n) for n in notes[:6])) if notes else "")
        self.notes.set_visible(bool(notes))
        self.btn_install.set_visible(bool(av) and not busy); self.btn_check.set_sensitive(not busy and bool(c.get("repo")))
        self._lock = True; self.sw_auto.set_active(bool(c.get("auto_install"))); self.sw_live.set_active(bool(c.get("live")))
        self.sw_beta.set_active(str(c.get("branch", "")).endswith("-beta")); self._lock = False
        beta = str(c.get("branch", "")).endswith("-beta")
        self.src.set_text((f"Updates come from github.com/{c['repo']}, " + ("beta channel (new versions first)." if beta else
                           "for everyone (tested versions).")) if c.get("repo") else "No update source is set up yet.")
        backups = sorted(os.listdir(os.path.join(UPD, "backups"))) if os.path.isdir(os.path.join(UPD, "backups")) else []
        rb = st.get("rolled_back_from")
        lines = []
        if rb: lines.append(f"Rolled back from {GLib.markup_escape_text(str(rb.get('version')))}")
        lines.append(f"{len(backups)} earlier version{'s' if len(backups) != 1 else ''} saved for roll back")
        self.hist.set_markup("\n".join(lines))
        self.btn_back.set_sensitive(bool(backups) and not busy)
        return True

    def start_unit(self, unit):
        def work():
            r = sh("systemctl", "start", "--no-block", unit, timeout=20)
            if r.returncode != 0:
                sh("pkexec", "/usr/local/sbin/summit-update", "install" if "install" in unit else "check", timeout=900)
        threading.Thread(target=work, daemon=True).start()
    def on_check(self, _b): self.start_unit("summit-update-now.service")
    def on_install(self, _b): self.start_unit("summit-update-install.service")
    def on_switch(self, sw, _p, key):
        if self._lock: return
        def work():
            r = sh("pkexec", "/usr/local/sbin/summit-update", "set", f"{key}={'true' if sw.get_active() else 'false'}", timeout=120)
            if r.returncode == 0 and sw.get_active(): sh("systemctl", "start", "--no-block", "summit-update-now.service")
            GLib.idle_add(self.refresh)
        threading.Thread(target=work, daemon=True).start()
    def on_beta(self, sw, _p):
        """The beta channel is the same branch name with "-beta" at the end (summit-2-beta next to summit-2)."""
        if self._lock: return
        branch = str(upd_conf().get("branch") or "summit-2")
        base = branch[:-5] if branch.endswith("-beta") else branch
        want = base + "-beta" if sw.get_active() else base
        def work():
            r = sh("pkexec", SUMMIT_UPDATE, "set", f"branch={want}", timeout=120)
            if r.returncode == 0: sh("systemctl", "start", "--no-block", "summit-update-now.service")
            GLib.idle_add(self.refresh)
        threading.Thread(target=work, daemon=True).start()
    def on_rollback(self, _b):
        st = upd_json("state.json")
        d = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True, message_type=Gtk.MessageType.QUESTION,
                              buttons=Gtk.ButtonsType.NONE, text=f"Undo the last update?")
        d.format_secondary_text(f"Summit will go back to the version before {st.get('version', 'this one')}. Your files and settings aren't affected.")
        d.add_button("Cancel", Gtk.ResponseType.CANCEL); d.add_button("Roll Back", Gtk.ResponseType.OK)
        r = d.run(); d.destroy()
        if r == Gtk.ResponseType.OK:
            threading.Thread(target=lambda: sh("pkexec", "/usr/local/sbin/summit-update", "rollback", timeout=600), daemon=True).start()
    def on_log(self, _b):
        txt = sh(SUMMIT_UPDATE, "log").stdout or "No activity yet."
        d = Gtk.Dialog(title="Software Update Log", transient_for=self.get_toplevel(), modal=True); d.add_button("Close", Gtk.ResponseType.CLOSE)
        d.set_default_size(720, 420)
        tv = Gtk.TextView(editable=False, monospace=True); tv.get_buffer().set_text(txt)
        sc = Gtk.ScrolledWindow(); sc.add(tv); d.get_content_area().pack_start(sc, True, True, 0); d.show_all(); d.run(); d.destroy()

# ======================================================================= About
def read(p):
    try: return open(p).read().strip()
    except OSError: return ""

model_name = summit_device.model_name

class AboutPage(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        logo = Gtk.Image.new_from_icon_name("summitos", Gtk.IconSize.DIALOG); logo.set_pixel_size(112)
        model = model_name()
        cpu = next((l.split(":", 1)[1].strip() for l in read("/proc/cpuinfo").splitlines() if l.startswith("model name")), "")
        cpu = re.sub(r"\s+", " ", cpu.replace("(R)", "").replace("(TM)", "").replace("CPU ", ""))
        mem = next((int(l.split()[1]) for l in read("/proc/meminfo").splitlines() if l.startswith("MemTotal")), 0)
        gpu = ""
        r = sh("sh", "-c", "lspci 2>/dev/null | grep -iE 'vga|display' | head -1 | cut -d: -f3")
        gpu = (r.stdout or "").strip().replace("Intel Corporation ", "Intel ").replace("Corporation ", "")
        root = sh("findmnt", "-no", "SOURCE", "/").stdout.strip()
        disk = sh("sh", "-c", f"lsblk -no PKNAME {root} 2>/dev/null | head -1").stdout.strip()
        dmodel = sh("lsblk", "-dno", "MODEL", f"/dev/{disk}").stdout.strip() if disk else ""
        ver = next((l.split("=", 1)[1].strip('"') for l in read("/etc/os-release").splitlines() if l.startswith("PRETTY_NAME=")), "Summit OS")
        grid = Gtk.Grid(column_spacing=18, row_spacing=6, halign=Gtk.Align.CENTER)
        rows = [("Processor", cpu), ("Memory", f"{round(mem / 1048576)} GB"), ("Graphics", gpu or "Intel graphics"),
                ("Startup disk", dmodel or "—"), ("Name", f"{HOST}.local")]
        for i, (k, v) in enumerate(rows):
            grid.attach(label(k, "summit-subtle", xalign=1, wrap=False), 0, i, 1, 1)
            grid.attach(label(v, xalign=0), 1, i, 1, 1)
        top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, halign=Gtk.Align.CENTER)
        top.pack_start(logo, False, False, 6)
        top.pack_start(label(model, "summit-hero", xalign=0.5), False, False, 0)
        top.pack_start(label(ver, "summit-subtle", xalign=0.5), False, False, 0)
        btns = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        up = Gtk.Button(label="Software Update…")
        up.connect("clicked", lambda *_: self.get_toplevel().show_page("update"))
        mon = Gtk.Button(label="Activity…"); mon.connect("clicked", lambda *_: subprocess.Popen(["xfce4-taskmanager"]))
        chk = Gtk.Button(label="Check This Computer…"); chk.connect("clicked", lambda *_: subprocess.Popen(["summit-check"]))
        btns.pack_start(up, False, False, 0); btns.pack_start(mon, False, False, 0); btns.pack_start(chk, False, False, 0)
        self.pack_start(card(top, grid, btns, spacing=14), False, False, 0)

# ======================================================================= window
MORE = [("Displays", "preferences-desktop-display", ["xfce4-display-settings"]),
        ("Sound", "multimedia-volume-control", ["pavucontrol"]),
        ("Network", "preferences-system-network", ["nm-connection-editor"]),
        ("Keyboard", "preferences-desktop-keyboard", ["xfce4-keyboard-settings"]),
        ("Power & Screen Saver", "preferences-system-power", ["xfce4-power-manager-settings"]),
        ("All Settings", "preferences-system", ["xfce4-settings-manager"])]

class Settings(Gtk.Window):
    PAGES = [("appearance", "Personalize", "preferences-desktop-theme"), ("storage", "Storage", "drive-harddisk"),
             ("mouse", "Mouse & Trackpad", "preferences-desktop-peripherals"),
             ("sharing", "Sharing", "folder-remote"), ("security", "Privacy & Security", "security-high"),
             ("bluetooth", "Bluetooth", "bluetooth"),
             ("update", "Software Update", "summit-update"),
             ("about", summit_device.ABOUT, "summitos")]
    def __init__(self, page="appearance"):
        super().__init__(title="Settings")
        self.set_wmclass("summit-settings", "Summit-settings")
        self.set_default_size(940, 660); self.set_icon_name("summit-settings"); self.set_position(Gtk.WindowPosition.CENTER)
        hb = Gtk.Box()
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); side.get_style_context().add_class("summit-sidebar")
        side.set_size_request(230, -1)
        self.lb = Gtk.ListBox(); self.lb.get_style_context().add_class("summit-sidebar")
        self.lb.set_margin_top(14)
        for key, name, icon in self.PAGES:
            self.lb.add(self.side_row(name, icon, key))
        self.lb.connect("row-selected", self.on_row)
        side.pack_start(self.lb, False, False, 0)
        more_hdr = label("<small><b>MORE</b></small>", "summit-subtle", markup=True)
        more_hdr.set_margin_start(20); more_hdr.set_margin_top(16); more_hdr.set_margin_bottom(4)
        side.pack_start(more_hdr, False, False, 0)
        self.more = Gtk.ListBox(); self.more.get_style_context().add_class("summit-sidebar")
        for name, icon, cmd in MORE:
            r = self.side_row(name, icon, None); r.cmd = cmd; self.more.add(r)
        self.more.connect("row-activated", lambda lb, r: (subprocess.Popen(r.cmd), lb.unselect_all()))
        side.pack_start(self.more, False, False, 0)
        hb.pack_start(side, False, False, 0)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=220)
        self.built = {}
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); sc.add(self.stack)
        hb.pack_start(sc, True, True, 0); self.add(hb)
        keys = [p[0] for p in self.PAGES]
        self.lb.select_row(self.lb.get_row_at_index(keys.index(page) if page in keys else 0))

    def side_row(self, name, icon, key):
        r = Gtk.ListBoxRow(); r.key = key
        b = Gtk.Box(spacing=10)
        if key == "appearance":           # Personalize shows your own picture, the way a Mac shows your account at the top
            a = summit_you.account()
            img = self.side_face = summit_you.Face(22, summit_you.current_picture(a["name"], appearance().get("accent", "blue")))
        else:
            img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR); img.set_pixel_size(22)
        b.pack_start(img, False, False, 0); b.pack_start(label(name, wrap=False), False, False, 0)
        r.add(b); return r

    def refresh_face(self):
        a = summit_you.account()
        self.side_face.set_pixbuf(summit_you.current_picture(a["name"], appearance().get("accent", "blue")))

    def show_page(self, key):
        for r in self.lb.get_children():
            if getattr(r, "key", None) == key: self.lb.select_row(r); return

    def on_row(self, _lb, row):
        if not row: return
        k = row.key
        if k not in self.built:
            if k == "bluetooth":
                import summit_bluetooth; page = summit_bluetooth.BluetoothPage()      # loaded only when opened
            else:
                page = {"appearance": AppearancePage, "storage": StoragePage, "mouse": MousePage, "sharing": SharingPage, "security": SecurityPage, "update": UpdatePage, "about": AboutPage}[k]()
            wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); wrap.set_margin_start(28); wrap.set_margin_end(28); wrap.set_margin_top(22)
            wrap.pack_start(page, False, False, 0)
            self.stack.add_named(wrap, k); wrap.show_all(); self.built[k] = wrap
        self.stack.set_visible_child_name(k)

# ======================================================================= Welcome
class Welcome(Gtk.Window):
    def __init__(self):
        super().__init__(title="Welcome to Summit")
        self.set_wmclass("summit-settings", "Summit-settings")
        self.set_default_size(760, 600); self.set_position(Gtk.WindowPosition.CENTER); self.set_icon_name("summitos")
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT, transition_duration=420)
        if LIVE:
            # running from the USB stick: what works on this computer, a look to try, then the installer
            steps = [self.hello_live(), self.check(), self.look(), self.done_live()]
        else:
            steps = [self.hello(), self.you(), self.look()]
            hdd = [d for d in disks() if "/" not in d["all_mounts"] and d.get("tran") != "usb"
                   and not any(n in d["labels"] for n in summit_device.HD_NAMES)]
            if hdd: steps.append(self.storage())
            steps.append(self.done())
        self.steps = steps
        for i, s in enumerate(steps): self.stack.add_named(s, str(i))
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.pack_start(self.stack, True, True, 0)
        nav = Gtk.Box(spacing=8, margin=18)
        self.dots = label("", "summit-subtle", wrap=False)
        self.back = Gtk.Button(label="Back"); self.back.connect("clicked", lambda *_: self.go(-1))
        self.next = Gtk.Button(label="Continue"); self.next.get_style_context().add_class("suggested-action"); self.next.connect("clicked", lambda *_: self.go(1))
        nav.pack_start(self.dots, False, False, 0); nav.pack_end(self.next, False, False, 0); nav.pack_end(self.back, False, False, 0)
        outer.pack_end(nav, False, False, 0)
        self.add(outer); self.i = 0; self.update()
        # closing the window counts as finishing, so it doesn't come back at every login
        self.connect("delete-event", lambda *_: (self.mark_done(), False)[1])

    def page(self, *widgets):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=36, valign=Gtk.Align.CENTER)
        for w in widgets: b.pack_start(w, False, False, 0)
        return b
    def hello(self):
        logo = Gtk.Image.new_from_icon_name("summitos", Gtk.IconSize.DIALOG); logo.set_pixel_size(128)
        return self.page(logo, label("Welcome to Summit", "summit-hero", xalign=0.5),
                         label(f"Let's make {THIS} yours. It takes less than a minute.", "summit-subtle", xalign=0.5))
    def hello_live(self):
        logo = Gtk.Image.new_from_icon_name("summitos", Gtk.IconSize.DIALOG); logo.set_pixel_size(128)
        sub = label(f"Summit is running from your USB drive. Look around and try things out: nothing on {THIS} "
                    "changes until you choose to install.", "summit-subtle", xalign=0.5)
        sub.set_justify(Gtk.Justification.CENTER)
        return self.page(logo, label("Welcome to Summit", "summit-hero", xalign=0.5), sub)
    def check(self):
        """What works on this computer, checked while the first page is showing."""
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_start=36, margin_end=36, margin_top=28, margin_bottom=12)
        view = summit_check.CheckView()
        b.pack_start(view, False, False, 0)
        GLib.idle_add(lambda: (view.start(), False)[1])
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); sc.add(b); return sc
    def done_live(self):
        go = Gtk.Button(label="Install Summit OS…", halign=Gtk.Align.CENTER, margin_top=8)
        go.get_style_context().add_class("suggested-action")
        go.connect("clicked", self.install)
        sub = label("Install Summit to keep it. Or keep exploring: Install Summit OS is on the desktop "
                    "whenever you're ready.", "summit-subtle", xalign=0.5)
        sub.set_justify(Gtk.Justification.CENTER)
        return self.page(label("Like what you see?", "summit-hero", xalign=0.5), sub, go, self.tips())
    def install(self, _b):
        subprocess.Popen(["summit-install"], start_new_session=True)
        self.finish()
    def you(self):
        """Your picture and name: what the sign-in screen will show from now on."""
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        b.pack_start(label("This is you", "summit-hero"), False, False, 8)
        b.pack_start(label("Pick a picture and check your name. You'll see them on the sign-in screen and in the Summit menu.",
                           "summit-subtle"), False, False, 6)
        self.you_card = summit_you.YouCard(lambda: appearance().get("accent", "blue"), wait_for=wait_for)
        b.pack_start(card(self.you_card), False, False, 8)
        b.set_margin_start(36); b.set_margin_end(36); b.set_margin_top(28)
        self.you_page = b
        return b
    def look(self):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        b.pack_start(label("Choose your look", "summit-hero"), False, False, 8)
        b.pack_start(AppearancePage(compact=True), False, False, 0)
        b.set_margin_start(36); b.set_margin_end(36); b.set_margin_top(28)
        return b
    def storage(self):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        b.pack_start(label("Your internal hard drive", "summit-hero"), False, False, 8)
        b.pack_start(label(f"Summit runs from your SSD. Your {summit_device.KIND}'s internal hard drive can become “{HD_NAME}” for "
                           "Documents, Downloads, Pictures, Music, Videos and Time Machine backups. You can also do this later "
                           "in Settings → Storage.", "summit-subtle"), False, False, 6)
        b.pack_start(StoragePage(header=False), False, False, 0)
        b.set_margin_start(36); b.set_margin_end(36); b.set_margin_top(28)
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); sc.add(b); return sc
    def tips(self):
        # two neat columns: what to press on the right edge of the left column, what it does on the left of the right one
        tips = Gtk.Grid(column_spacing=16, row_spacing=10, halign=Gtk.Align.CENTER, margin_top=8)
        for i, (key, what) in enumerate(((summit_device.key("Space"), "Search: find apps, files and settings"),
                                         (summit_device.key("A"), "Apps: everything you have installed"),
                                         ("Control Center", "the switches icon in the menu bar"),
                                         ("Settings", "the gear in the Dock"))):
            tips.attach(label(f"<b>{GLib.markup_escape_text(key)}</b>", markup=True, xalign=1, wrap=False), 0, i, 1, 1)
            tips.attach(label(what, "summit-subtle", xalign=0, wrap=False), 1, i, 1, 1)
        return tips
    def done(self):
        return self.page(label("You're all set", "summit-hero", xalign=0.5), self.tips())
    def go(self, d):
        if d > 0 and self.steps[self.i] is getattr(self, "you_page", None):
            self.you_card.save_name(); self.you_card.ensure_picture()     # a new account gets its monogram on the sign-in screen
        if self.i + d >= len(self.steps): self.finish(); return
        self.i = max(0, self.i + d); self.update()
    def update(self):
        self.stack.set_visible_child_name(str(self.i))
        self.back.set_sensitive(self.i > 0)
        last = "Keep Exploring" if LIVE else "Get Started"
        self.next.set_label(last if self.i == len(self.steps) - 1 else "Continue")
        self.dots.set_text("  ".join("●" if k == self.i else "○" for k in range(len(self.steps))))
    def mark_done(self):
        os.makedirs(CFG, exist_ok=True); open(os.path.join(CFG, "welcome-done"), "w").close()
    def finish(self):
        self.mark_done(); self.destroy()

def main():
    args = sys.argv[1:]
    if "--welcome" in args:
        if os.path.exists(os.path.join(CFG, "welcome-done")) and "--force" not in args: return
        w = Welcome()
    else:
        page = args[args.index("--page") + 1] if "--page" in args and len(args) > args.index("--page") + 1 else "appearance"
        w = Settings(page)
    watch_css()
    w.connect("destroy", Gtk.main_quit); w.show_all(); Gtk.main()

if __name__ == "__main__":
    main()
