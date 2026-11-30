"""summit_device: what this computer is called in Summit's own words.

Summit started on a 2014 iMac and now runs on other computers too, so every "this iMac" in the interface
comes from here instead: the iMac stays "iMac", other Macs are named by family ("MacBook Pro", "Mac mini"),
and any other computer is "computer".
"""
def _read(path):
    try:
        with open(path) as f: return f.read().strip()
    except OSError:
        return ""

VENDOR = _read("/sys/class/dmi/id/sys_vendor")
PRODUCT = _read("/sys/class/dmi/id/product_name")
_FAMILIES = (("MacBookPro", "MacBook Pro"), ("MacBookAir", "MacBook Air"), ("MacBook", "MacBook"),
             ("iMacPro", "iMac Pro"), ("iMac", "iMac"), ("Macmini", "Mac mini"), ("MacPro", "Mac Pro"))

def _kind():
    if VENDOR.startswith("Apple"):
        return next((name for prefix, name in _FAMILIES if PRODUCT.startswith(prefix)), "Mac")
    return "computer"

KIND = _kind()                      # "iMac", "MacBook Pro", "Mac", … or "computer"
IS_MAC = KIND != "computer"
THIS = f"this {KIND}"               # "this iMac", "this computer"
# the iMac keeps the name it has always had here; other Macs get Apple's own label; anything else a plain one
ABOUT = "About This iMac" if KIND == "iMac" else ("About This Mac" if IS_MAC else "About This Computer")
# a second internal drive set up for files (Settings → Storage): "iMac HD" on the iMac, as it always was,
# "MacBook Pro HD" on other Macs, plain "Storage" on other computers (also its drive label: 16 characters at most)
HD_NAME = "iMac HD" if KIND == "iMac" else (f"{KIND} HD" if IS_MAC else "Storage")
HD_NAMES = ("iMac HD", HD_NAME)     # labels a drive set up by an earlier Summit may still have

def key(k):
    """How to write a keyboard shortcut for this keyboard: "⌘ Space" on a Mac, "Win + Space" elsewhere
    (Summit's ⌘ is the Windows key on a PC keyboard)."""
    return f"⌘ {k}" if IS_MAC else f"Win + {k}"

# ---------------------------------------------------------------- the model's name, in its maker's words
MODELS = {   # Intel Macs that Summit suits (the 2018 and later ones have a T2 chip and are not supported)
    "iMac10,1": "iMac (Late 2009)", "iMac11,2": "iMac (21.5-inch, Mid 2010)", "iMac11,3": "iMac (27-inch, Mid 2010)",
    "iMac12,1": "iMac (21.5-inch, Mid 2011)", "iMac12,2": "iMac (27-inch, Mid 2011)",
    "iMac13,1": "iMac (21.5-inch, Late 2012)", "iMac13,2": "iMac (27-inch, Late 2012)",
    "iMac14,1": "iMac (21.5-inch, Late 2013)", "iMac14,2": "iMac (27-inch, Late 2013)", "iMac14,4": "iMac (21.5-inch, Mid 2014)",
    "iMac15,1": "iMac (Retina 5K, 27-inch, Late 2014)", "iMac16,1": "iMac (21.5-inch, Late 2015)",
    "iMac16,2": "iMac (Retina 4K, 21.5-inch, Late 2015)", "iMac17,1": "iMac (Retina 5K, 27-inch, Late 2015)",
    "iMac18,1": "iMac (21.5-inch, 2017)", "iMac18,2": "iMac (Retina 4K, 21.5-inch, 2017)", "iMac18,3": "iMac (Retina 5K, 27-inch, 2017)",
    "MacBookAir3,1": "MacBook Air (11-inch, Late 2010)", "MacBookAir3,2": "MacBook Air (13-inch, Late 2010)",
    "MacBookAir4,1": "MacBook Air (11-inch, Mid 2011)", "MacBookAir4,2": "MacBook Air (13-inch, Mid 2011)",
    "MacBookAir5,1": "MacBook Air (11-inch, Mid 2012)", "MacBookAir5,2": "MacBook Air (13-inch, Mid 2012)",
    "MacBookAir6,1": "MacBook Air (11-inch, 2013–2014)", "MacBookAir6,2": "MacBook Air (13-inch, 2013–2014)",
    "MacBookAir7,1": "MacBook Air (11-inch, Early 2015)", "MacBookAir7,2": "MacBook Air (13-inch, 2015–2017)",
    "MacBookPro5,5": "MacBook Pro (13-inch, Mid 2009)", "MacBookPro6,1": "MacBook Pro (17-inch, Mid 2010)",
    "MacBookPro6,2": "MacBook Pro (15-inch, Mid 2010)", "MacBookPro7,1": "MacBook Pro (13-inch, Mid 2010)",
    "MacBookPro8,1": "MacBook Pro (13-inch, 2011)", "MacBookPro8,2": "MacBook Pro (15-inch, 2011)", "MacBookPro8,3": "MacBook Pro (17-inch, 2011)",
    "MacBookPro9,1": "MacBook Pro (15-inch, Mid 2012)", "MacBookPro9,2": "MacBook Pro (13-inch, Mid 2012)",
    "MacBookPro10,1": "MacBook Pro (Retina, 15-inch, 2012–2013)", "MacBookPro10,2": "MacBook Pro (Retina, 13-inch, 2012–2013)",
    "MacBookPro11,1": "MacBook Pro (Retina, 13-inch, 2013–2014)", "MacBookPro11,2": "MacBook Pro (Retina, 15-inch, 2013–2014)",
    "MacBookPro11,3": "MacBook Pro (Retina, 15-inch, 2013–2014)", "MacBookPro11,4": "MacBook Pro (Retina, 15-inch, Mid 2015)",
    "MacBookPro11,5": "MacBook Pro (Retina, 15-inch, Mid 2015)", "MacBookPro12,1": "MacBook Pro (Retina, 13-inch, Early 2015)",
    "MacBookPro13,1": "MacBook Pro (13-inch, 2016)", "MacBookPro13,2": "MacBook Pro (13-inch, 2016)", "MacBookPro13,3": "MacBook Pro (15-inch, 2016)",
    "MacBookPro14,1": "MacBook Pro (13-inch, 2017)", "MacBookPro14,2": "MacBook Pro (13-inch, 2017)", "MacBookPro14,3": "MacBook Pro (15-inch, 2017)",
    "MacBook7,1": "MacBook (13-inch, Mid 2010)", "MacBook8,1": "MacBook (Retina, 12-inch, Early 2015)",
    "MacBook9,1": "MacBook (Retina, 12-inch, Early 2016)", "MacBook10,1": "MacBook (Retina, 12-inch, 2017)",
    "Macmini4,1": "Mac mini (Mid 2010)", "Macmini5,1": "Mac mini (Mid 2011)", "Macmini5,2": "Mac mini (Mid 2011)",
    "Macmini5,3": "Mac mini (Mid 2011)", "Macmini6,1": "Mac mini (Late 2012)", "Macmini6,2": "Mac mini (Late 2012)",
    "Macmini7,1": "Mac mini (Late 2014)", "MacPro5,1": "Mac Pro (2010–2012)", "MacPro6,1": "Mac Pro (Late 2013)",
}
VENDOR_NAMES = {"dell inc.": "Dell", "hewlett-packard": "HP", "hp": "HP", "lenovo": "Lenovo", "asustek computer inc.": "ASUS",
                "acer": "Acer", "micro-star international co., ltd.": "MSI", "samsung electronics co., ltd.": "Samsung",
                "toshiba": "Toshiba", "fujitsu": "Fujitsu", "sony corporation": "Sony", "microsoft corporation": "Microsoft",
                "gigabyte technology co., ltd.": "Gigabyte", "intel corporation": "Intel", "google": "Google",
                "framework": "Framework", "system76": "System76", "medion": "Medion", "packard bell": "Packard Bell"}
PLACEHOLDERS = ("to be filled", "system product name", "default string", "not specified", "not applicable", "o.e.m", "system manufacturer")

def model_name():
    """The computer's model in the words its maker uses: the Mac's marketing name, or "Dell OptiPlex 7010"."""
    prod = PRODUCT
    if prod in MODELS: return MODELS[prod]
    if IS_MAC: return f"{KIND} ({prod})" if prod else "Mac"          # "MacBook Pro (MacBookPro11,1)"
    if VENDOR.lower() == "lenovo":                                     # Lenovo keeps the readable name (ThinkPad X250) here
        prod = _read("/sys/class/dmi/id/product_version") or prod
    junk = lambda s: not s or s.lower() in ("none", "type1", "system", "computer") or any(p in s.lower() for p in PLACEHOLDERS)
    if junk(prod): return "Computer"
    vendor = VENDOR_NAMES.get(VENDOR.lower(), "" if junk(VENDOR) else VENDOR)
    return prod if not vendor or prod.lower().startswith(vendor.lower()) else f"{vendor} {prod}"
