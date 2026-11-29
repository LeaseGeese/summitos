"""summit_you: the person at the top of Settings → Personalize.

Your picture and your name live in the system's accounts service (AccountsService), the same place the sign-in
screen and the Summit menu read them from, so a change shows up everywhere at once. Changing your own picture
or name needs no administrator password. The picture can be one of your photos, a monogram of your initials in
a Summit colour, one of Summit's mountain pictures, or an emoji. Pictures are made at 512 × 512 pixels.
"""
import math, os, subprocess, threading
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf, Gio, Pango, PangoCairo
import cairo

HOME = os.path.expanduser("~")
USER = os.environ.get("USER") or os.getlogin()
ACCOUNTS = "org.freedesktop.Accounts"
FACE_FILE = os.path.join(HOME, ".local", "share", "summit", "picture.png")
WALLS = "/usr/share/backgrounds/summitos"
NO_HELLO = os.path.join(HOME, ".config", "summit", "no-hello")
SIZE = 512
COLOURS = {"blue": "#1A73E8", "purple": "#9C3FD1", "pink": "#E0306F", "orange": "#EF6C00",
           "yellow": "#F5B400", "green": "#2E9E4F", "silver": "#7A828E"}
PICTURES = ["summit", "peaks", "yosemite", "lake", "highlands", "desert", "dunes", "coast"]
EMOJI = ["🏔️", "🌲", "🌊", "🌅", "🌻", "🍀", "⭐", "🔥", "🐻", "🦊", "🐶", "🐱", "🦉", "🐢", "🎧", "☕", "🎨", "🚀"]

# ---------------------------------------------------------------- the accounts service
def _account():
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    path = bus.call_sync(ACCOUNTS, "/org/freedesktop/Accounts", ACCOUNTS, "FindUserByName", GLib.Variant("(s)", (USER,)),
                         GLib.VariantType("(o)"), Gio.DBusCallFlags.NONE, 4000, None).unpack()[0]
    return bus, path

def account():
    """{"name": full name, "picture": path of the picture file, or "" if there is none yet}"""
    import pwd
    try: gecos = pwd.getpwnam(USER).pw_gecos.split(",")[0].strip()
    except KeyError: gecos = ""
    try:
        bus, path = _account()
        p = bus.call_sync(ACCOUNTS, path, "org.freedesktop.DBus.Properties", "GetAll", GLib.Variant("(s)", (ACCOUNTS + ".User",)),
                          GLib.VariantType("(a{sv})"), Gio.DBusCallFlags.NONE, 4000, None).unpack()[0]
        icon = p.get("IconFile") or ""
        return {"name": p.get("RealName") or gecos or USER, "picture": icon if icon and os.path.isfile(icon) else ""}
    except GLib.Error:
        face = os.path.join(HOME, ".face")
        return {"name": gecos or USER, "picture": face if os.path.isfile(face) else ""}

def set_account(method, value):
    bus, path = _account()
    bus.call_sync(ACCOUNTS, path, ACCOUNTS + ".User", method, GLib.Variant("(s)", (value,)), None,
                  Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, 30000, None)

def save_picture(pb):
    """Make this the account picture (the sign-in screen, the Summit menu, Settings)."""
    os.makedirs(os.path.dirname(FACE_FILE), exist_ok=True)
    pb.savev(FACE_FILE + ".tmp", "png", [], []); os.replace(FACE_FILE + ".tmp", FACE_FILE)
    try:
        face = os.path.join(HOME, ".face")                 # older apps look here
        if os.path.islink(face) or not os.path.exists(face):
            if os.path.lexists(face): os.remove(face)
            os.symlink(FACE_FILE, face)
    except OSError: pass
    set_account("SetIconFile", FACE_FILE)

# ---------------------------------------------------------------- making pictures
def initials(name):
    parts = [p for p in name.replace("-", " ").split() if p[:1].isalpha()]
    return ((parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")) if parts else (USER[:1] or "?")).upper()

def _rgb(hexc):
    return tuple(int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5))

def _surface_to_pixbuf(surf):
    surf.flush()
    return Gdk.pixbuf_get_from_surface(surf, 0, 0, SIZE, SIZE)

def _text(cr, text, px, weight=Pango.Weight.SEMIBOLD, family="Inter Display", colour=(1, 1, 1)):
    layout = PangoCairo.create_layout(cr)
    fd = Pango.FontDescription.from_string(family); fd.set_weight(weight); fd.set_absolute_size(px * Pango.SCALE)
    layout.set_font_description(fd); layout.set_text(text, -1)
    _ink, logical = layout.get_pixel_extents()
    cr.set_source_rgb(*colour)
    cr.move_to((SIZE - logical.width) / 2 - logical.x, (SIZE - logical.height) / 2 - logical.y)
    PangoCairo.show_layout(cr, layout)

def monogram(name, colour="blue"):
    """Your initials on a soft gradient in a Summit colour."""
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, SIZE, SIZE); cr = cairo.Context(surf)
    r, g, b = _rgb(COLOURS.get(colour, colour if colour.startswith("#") else COLOURS["blue"]))
    grad = cairo.LinearGradient(0, 0, 0, SIZE)
    grad.add_color_stop_rgb(0, min(1, r * 0.72 + 0.38), min(1, g * 0.72 + 0.38), min(1, b * 0.72 + 0.38))
    grad.add_color_stop_rgb(1, r * 0.9, g * 0.9, b * 0.9)
    cr.set_source(grad); cr.paint()
    _text(cr, initials(name), 210)
    return _surface_to_pixbuf(surf)

def emoji_picture(char, colour="blue"):
    """An emoji on a pale wash of a Summit colour."""
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, SIZE, SIZE); cr = cairo.Context(surf)
    r, g, b = _rgb(COLOURS.get(colour, COLOURS["blue"]))
    grad = cairo.RadialGradient(SIZE / 2, SIZE * 0.4, SIZE * 0.1, SIZE / 2, SIZE / 2, SIZE * 0.75)
    grad.add_color_stop_rgb(0, r * 0.25 + 0.75, g * 0.25 + 0.75, b * 0.25 + 0.75)
    grad.add_color_stop_rgb(1, r * 0.45 + 0.55, g * 0.45 + 0.55, b * 0.45 + 0.55)
    cr.set_source(grad); cr.paint()
    _text(cr, char, 250, Pango.Weight.NORMAL, "Noto Color Emoji")
    return _surface_to_pixbuf(surf)

def photo_picture(path, focus_y=0.4):
    """A square from the middle of a photo (a little above the middle for portraits, where faces usually are)."""
    pb = GdkPixbuf.Pixbuf.new_from_file(path)
    pb = pb.apply_embedded_orientation() or pb
    w, h = pb.get_width(), pb.get_height(); side = min(w, h)
    x = (w - side) // 2; y = int((h - side) * (focus_y if h > w else 0.5))
    sq = pb.new_subpixbuf(x, y, side, side)
    return sq.scale_simple(SIZE, SIZE, GdkPixbuf.InterpType.HYPER)

def summit_picture(name):
    return photo_picture(f"{WALLS}/summit-{name}-light.jpg")

def current_picture(name, colour):
    a = account()
    if a["picture"]:
        try: return GdkPixbuf.Pixbuf.new_from_file_at_scale(a["picture"], SIZE, SIZE, True)
        except GLib.Error: pass
    return monogram(name or a["name"], colour)

# ---------------------------------------------------------------- the round picture
class Face(Gtk.DrawingArea):
    """A picture in a circle, with a fine ring around it."""
    def __init__(self, size, pixbuf=None, clickable=False):
        super().__init__(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.size = size; self.pb = pixbuf; self._scaled = None; self.set_size_request(size, size)
        self.connect("draw", self.on_draw)
        if clickable:
            self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
            self.connect("realize", lambda w: w.get_window().set_cursor(Gdk.Cursor.new_from_name(w.get_display(), "pointer")))
    def set_pixbuf(self, pb):
        self.pb = pb; self._scaled = None; self.queue_draw()
    def on_draw(self, w, cr):
        s = self.size; scale = self.get_scale_factor()
        cr.arc(s / 2, s / 2, s / 2 - 1, 0, 2 * math.pi); cr.clip()
        if self.pb is not None:
            px = s * scale
            if self._scaled is None or self._scaled.get_width() != px:        # scaled once, not at every repaint
                self._scaled = self.pb if self.pb.get_width() == px else self.pb.scale_simple(px, px, GdkPixbuf.InterpType.HYPER)
            pb = self._scaled
            cr.save(); cr.scale(1 / scale, 1 / scale); Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0); cr.paint(); cr.restore()
        cr.reset_clip()
        cr.arc(s / 2, s / 2, s / 2 - 0.75, 0, 2 * math.pi)
        cr.set_source_rgba(0, 0, 0, 0.10); cr.set_line_width(1.5); cr.stroke()
        return False

# ---------------------------------------------------------------- choosing a picture
class PicturePicker(Gtk.Dialog):
    """Your photo, a monogram, a Summit picture or an emoji, with a large preview of how it will look."""
    def __init__(self, parent, name, colour):
        super().__init__(title="Your Picture", transient_for=parent, modal=True)
        self.name, self.colour = name, colour if colour in COLOURS else "blue"
        self.kind, self.value = "monogram", None
        self.add_button("Cancel", Gtk.ResponseType.CANCEL)
        ok = self.add_button("Use This Picture", Gtk.ResponseType.OK); ok.get_style_context().add_class("suggested-action")
        self.set_default_response(Gtk.ResponseType.OK); self.set_resizable(False)
        box = self.get_content_area(); box.set_spacing(14)
        for m in ("start", "end"): getattr(box, f"set_margin_{m}")(22)
        box.set_margin_top(18); box.set_margin_bottom(8)
        self.preview = Face(148, current_picture(name, self.colour))
        box.pack_start(self.preview, False, False, 4)
        photo = Gtk.Button(label="Choose a Photo…", halign=Gtk.Align.CENTER); photo.connect("clicked", self.on_photo)
        box.pack_start(photo, False, False, 0)
        box.pack_start(self.heading("Monogram"), False, False, 0)
        row = Gtk.Box(spacing=10)
        for key, hexc in COLOURS.items():
            b = Gtk.Button(); b.set_size_request(34, 34); b.set_tooltip_text(key.capitalize())
            b.get_style_context().add_class("summit-swatch")
            p = Gtk.CssProvider(); p.load_from_data(f"button {{ background-image: none; background-color: {hexc}; }}".encode())
            b.get_style_context().add_provider(p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            b.connect("clicked", lambda _b, k=key: self.pick_colour(k)); row.pack_start(b, False, False, 0)
        box.pack_start(row, False, False, 0)
        box.pack_start(self.heading("Summit pictures"), False, False, 0)
        row = Gtk.Box(spacing=10)
        for name_ in PICTURES:
            try: thumb = photo_picture(f"{WALLS}/thumbs/summit-{name_}-light.png").scale_simple(96, 96, GdkPixbuf.InterpType.BILINEAR)
            except GLib.Error: continue
            b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); b.add(Face(48, thumb)); b.set_tooltip_text(name_.capitalize())
            b.connect("clicked", lambda _b, n=name_: self.show("summit", n)); row.pack_start(b, False, False, 0)
        box.pack_start(row, False, False, 0)
        box.pack_start(self.heading("Emoji"), False, False, 0)
        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=9, min_children_per_line=9,
                           column_spacing=4, row_spacing=4, homogeneous=True)
        for e in EMOJI:
            b = Gtk.Button(relief=Gtk.ReliefStyle.NONE); lab = Gtk.Label(); lab.set_markup(f"<span size='x-large'>{e}</span>")
            b.add(lab); b.connect("clicked", lambda _b, c=e: self.show("emoji", c)); flow.add(b)
        box.pack_start(flow, False, False, 0)
        note = Gtk.Label(label="Monogram and emoji pictures use the colour you pick above.", xalign=0)
        note.get_style_context().add_class("summit-subtle"); box.pack_start(note, False, False, 0)
        self.show_all()

    def heading(self, text):
        l = Gtk.Label(xalign=0); l.set_markup(f"<b>{GLib.markup_escape_text(text)}</b>"); return l

    def pick_colour(self, key):
        self.colour = key
        self.show("emoji" if self.kind == "emoji" else "monogram", self.value if self.kind == "emoji" else None)

    def show(self, kind, value=None):
        self.kind, self.value = kind, value
        try:
            pb = {"monogram": lambda: monogram(self.name, self.colour), "emoji": lambda: emoji_picture(value, self.colour),
                  "summit": lambda: summit_picture(value), "photo": lambda: photo_picture(value)}[kind]()
        except GLib.Error:
            return
        self.result = pb; self.preview.set_pixbuf(pb)

    def on_photo(self, _b):
        d = Gtk.FileChooserDialog(title="Choose a Photo", transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Choose", Gtk.ResponseType.ACCEPT)
        f = Gtk.FileFilter(); f.set_name("Photos"); f.add_pixbuf_formats(); d.add_filter(f)
        pics = os.path.join(HOME, "Pictures"); d.set_current_folder(pics if os.path.isdir(pics) else HOME)
        if d.run() == Gtk.ResponseType.ACCEPT: self.show("photo", d.get_filename())
        d.destroy()

    def run_and_get(self):
        """The chosen picture, or None."""
        self.result = None
        r = self.run(); pb = self.result if r == Gtk.ResponseType.OK else None
        if r == Gtk.ResponseType.OK and pb is None: pb = self.preview.pb     # kept the one they had
        self.destroy(); return pb

# ---------------------------------------------------------------- the card at the top of Personalize
class YouCard(Gtk.Box):
    """Your picture and name, as the sign-in screen and the Summit menu show them, and the hello at sign-in."""
    def __init__(self, colour_of, on_change=None, wait_for=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.colour_of, self.on_change = colour_of, on_change
        self.wait_for = wait_for or (lambda fn, *a: fn(*a))
        a = account(); self.name = a["name"]
        top = Gtk.Box(spacing=20)
        self.face = Face(96, current_picture(self.name, colour_of()), clickable=True)
        ev = Gtk.EventBox(); ev.add(self.face); ev.connect("button-press-event", lambda *_: self.change_picture())
        ev.set_tooltip_text("Change your picture"); top.pack_start(ev, False, False, 0)
        txt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER)
        self.entry = Gtk.Entry(text=self.name, has_frame=True, width_chars=22, max_length=64)
        self.entry.get_style_context().add_class("summit-name-entry"); self.entry.set_tooltip_text("Click to change your name")
        self.entry.connect("activate", lambda e: (self.save_name(), e.get_toplevel().set_focus(None)))
        self.entry.connect("focus-out-event", lambda *_: (self.save_name(), False)[1])
        txt.pack_start(self.entry, False, False, 0)
        sub = Gtk.Label(label="This is you on Summit: on the sign-in screen, in the Summit menu and here.", xalign=0, wrap=True)
        sub.get_style_context().add_class("summit-subtle"); txt.pack_start(sub, False, False, 0)
        btn = Gtk.Button(label="Change Picture…", halign=Gtk.Align.START); btn.connect("clicked", lambda *_: self.change_picture())
        txt.pack_start(btn, False, False, 4)
        top.pack_start(txt, True, True, 0)
        self.pack_start(top, False, False, 0)
        self.pack_start(Gtk.Separator(), False, False, 0)
        hello = Gtk.Box(spacing=12)
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        l = Gtk.Label(xalign=0); l.set_markup("<b>Say hello when I sign in</b>"); t.pack_start(l, False, False, 0)
        first = (self.name.split() or [USER])[0]
        s = Gtk.Label(label=f"A quiet “Good evening, {first}.” floats in for a moment, then drifts away.", xalign=0, wrap=True)
        s.get_style_context().add_class("summit-subtle"); t.pack_start(s, False, False, 0)
        hello.pack_start(t, True, True, 0)
        prev = Gtk.Button(label="Preview", valign=Gtk.Align.CENTER); prev.connect("clicked", lambda *_: self.preview_hello())
        hello.pack_start(prev, False, False, 0)
        self.sw = Gtk.Switch(active=not os.path.exists(NO_HELLO), valign=Gtk.Align.CENTER)
        self.sw.connect("notify::active", self.toggle_hello); hello.pack_start(self.sw, False, False, 0)
        self.pack_start(hello, False, False, 0)

    def save_name(self):
        new = " ".join(self.entry.get_text().split())
        if not new or new == self.name: self.entry.set_text(self.name); return
        try: self.wait_for(set_account, "SetRealName", new)
        except GLib.Error: self.entry.set_text(self.name); return
        self.name = new
        if not account()["picture"]: self.face.set_pixbuf(monogram(new, self.colour_of()))
        if self.on_change: self.on_change()

    def change_picture(self):
        pb = PicturePicker(self.get_toplevel(), self.name, self.colour_of()).run_and_get()
        if pb is None: return
        self.face.set_pixbuf(pb)
        try: self.wait_for(save_picture, pb)
        except GLib.Error as e:
            m = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True, message_type=Gtk.MessageType.ERROR,
                                  buttons=Gtk.ButtonsType.OK, text="The picture couldn't be saved")
            m.format_secondary_text(e.message); m.run(); m.destroy(); return
        if self.on_change: self.on_change()

    def ensure_picture(self):
        """Give the account the monogram it is showing, if it has no picture of its own yet (new accounts)."""
        if not account()["picture"]:
            try: self.wait_for(save_picture, monogram(self.name, self.colour_of()))
            except GLib.Error: pass

    def toggle_hello(self, sw, _p):
        try:
            if sw.get_active():
                if os.path.exists(NO_HELLO): os.remove(NO_HELLO)
            else:
                os.makedirs(os.path.dirname(NO_HELLO), exist_ok=True); open(NO_HELLO, "w").close()
        except OSError: pass

    def preview_hello(self):
        try:
            Gio.bus_get_sync(Gio.BusType.SESSION, None).call("org.summitos.Shell", "/org/summitos/Shell", "org.gtk.Actions", "Activate",
                GLib.Variant("(sava{sv})", ("hello", [], {})), None, Gio.DBusCallFlags.NO_AUTO_START, 2000, None, None)
        except GLib.Error: pass
