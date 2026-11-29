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
