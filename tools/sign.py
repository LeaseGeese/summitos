#!/usr/bin/env python3
"""Sign a Summit OS update (run by tools/publish.sh).

Writes SIGNED: one line per file an update can install or run (everything under overlay/ and hooks/, plus
update.json and removed.txt) with its SHA-256, headed by the build number, the signing time and the update channel (git branch), with each file's
kind (link, program or plain file). Then signs
SIGNED with the Ed25519 private key into SIGNED.sig. Computers running Summit check that signature against the
public keys in /etc/summit/update-keys before an update touches anything, and check every file against SIGNED.

  tools/sign.py [KEYFILE]        default key: ~/.summit-sign-key.pem (never stored in this repository)
"""
import base64, hashlib, json, os, subprocess, sys, tempfile, time

ROOTS = ("overlay", "hooks"); SINGLE = ("update.json", "removed.txt")

def entry(path):
    """Must match tree_entry() in overlay/usr/local/sbin/summit-update."""
    if os.path.islink(path): return hashlib.sha256(os.readlink(path).encode()).hexdigest(), "l"
    if not os.path.isfile(path): sys.exit(f"sign.py: {path} is not a file or link")
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 16), b""): h.update(b)
    return h.hexdigest(), ("x" if os.stat(path).st_mode & 0o100 else "-")

def listing(root):
    out = []
    for top in ROOTS:
        for d, dirs, files in os.walk(os.path.join(root, top)):
            for n in files + [x for x in dirs if os.path.islink(os.path.join(d, x))]:
                out.append(os.path.relpath(os.path.join(d, n), root))
    out += [f for f in SINGLE if os.path.lexists(os.path.join(root, f))]
    return sorted(out)

def manifest(root, when, branch):
    build = int(json.load(open(os.path.join(root, "update.json")))["build"])
    lines = ["summit-update-manifest 2", f"build {build}", f"signed {int(when)}", f"branch {branch}"]
    for rel in listing(root):
        h, kind = entry(os.path.join(root, rel))
        lines.append(f"{h} {kind}  {rel}")
    return "\n".join(lines) + "\n"

def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    key = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/.summit-sign-key.pem")
    if not os.path.isfile(key): sys.exit(f"sign.py: no signing key at {key}; the update would be refused by every computer")
    for rel in listing(root):
        if "\n" in rel or rel != rel.strip(): sys.exit(f"sign.py: unusable file name {rel!r}")
    branch = os.environ.get("SUMMIT_BRANCH") or subprocess.run(["git", "-C", root, "branch", "--show-current"],
                                                                 capture_output=True, text=True).stdout.strip()
    if not branch: sys.exit("sign.py: cannot tell which update channel (git branch) this is")
    text = manifest(root, time.time(), branch)
    with open(os.path.join(root, "SIGNED"), "w") as f: f.write(text)
    with tempfile.NamedTemporaryFile() as sig:
        subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", key, "-rawin", "-in", os.path.join(root, "SIGNED"), "-out", sig.name], check=True)
        raw = open(sig.name, "rb").read()
    with open(os.path.join(root, "SIGNED.sig"), "w") as f: f.write(base64.b64encode(raw).decode() + "\n")
    print(f"signed {len(text.splitlines()) - 4} files for {branch}")

if __name__ == "__main__":
    main()
