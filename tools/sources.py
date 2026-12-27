"""Collect the source code of every package in the ISO into one tar file.

    python tools/sources.py out/yeon-0.1-amd64.iso --list   only check that all is there
    python tools/sources.py out/yeon-0.1-amd64.iso          download it and make the files

Makes NAME-sources.tar and NAME-packages.txt next to the ISO. Reads the package
list from the ISO, finds the exact same versions in the Debian archive and stops
if even one is missing. Run it on the same day as the
build: Debian removes old versions. The tar file belongs next to the ISO in the
release, because the GPL asks for the source in the same place.
"""
import argparse
import concurrent.futures
import hashlib
import io
import lzma
import os
import re
import shutil
import struct
import sys
import tarfile
import time
import urllib.error
import urllib.request

ARCHIVES = [("https://deb.debian.org/debian/", ["trixie", "trixie-updates"]),
            ("https://security.debian.org/debian-security/", ["trixie-security"])]
AREAS = ["main", "non-free-firmware"]
KEEP_FREE = 40 * 2 ** 30        # this much must stay free on the disk
MAX_TAR = 2 * 2 ** 30           # GitHub's limit for one release file


class Missing(Exception):
    """The collection would not be complete."""


# --- The ISO ---------------------------------------------------------------

def iso_file(f, path):
    """The contents of a file in an ISO image, found by its Rock Ridge name."""
    f.seek(16 * 2048)
    root = f.read(2048)[156:190]
    where, size = struct.unpack_from("<I", root, 2)[0], struct.unpack_from("<I", root, 10)[0]
    for part in path.split("/"):
        f.seek(where * 2048)
        data, pos, found = f.read(size), 0, None
        while pos < len(data):
            length = data[pos]
            if not length:                      # the rest of the block is empty
                pos = (pos // 2048 + 1) * 2048
                continue
            entry = data[pos:pos + length]
            pos += length
            extra = 33 + entry[32] + (entry[32] + 1) % 2
            while extra + 4 <= len(entry) and entry[extra + 2] >= 4:
                if entry[extra:extra + 2] == b"NM":
                    if entry[extra + 5:extra + entry[extra + 2]] == part.encode():
                        found = entry
                extra += entry[extra + 2]
        if not found:
            raise Missing("%s is not in the ISO" % path)
        where, size = struct.unpack_from("<I", found, 2)[0], struct.unpack_from("<I", found, 10)[0]
    f.seek(where * 2048)
    return f.read(size)


def installed(text):
    """{package: version} from live/filesystem.packages."""
    result = {}
    for line in text.splitlines():
        name, version = line.split("\t")[:2]
        result[name.split(":")[0]] = version
    return result


def boot_versions(f):
    """The versions that GRUB and shim carry inside their own files."""
    grub, shim, tail = set(), set(), b""
    f.seek(0)
    while True:
        block = f.read(2 ** 24)
        if not block:
            break
        data = tail + block
        grub.update(re.findall(rb"grub\.debian,\d+,Debian,grub2,([^,\s\0]+),", data))
        shim.update(re.findall(rb"shim\.debian,\d+,Debian,shim,([^,\s\0]+),", data))
        if b"isolinux.bin missing" in data:
            raise Missing("the ISO also has ISOLINUX, which this script does not know")
        tail = data[-300:]
    if len(grub) != 1 or len(shim) != 1:
        raise Missing("boot loader versions are unclear: GRUB %s, shim %s" % (grub, shim))
    return grub.pop().decode(), shim.pop().decode()


# --- The Debian archive ----------------------------------------------------

def get(url):
    for attempt in range(4):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "yeon-sources"})
            with urllib.request.urlopen(request, timeout=60) as answer:
                return answer.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise
            time.sleep(2 * attempt + 1)
        except OSError:
            time.sleep(2 * attempt + 1)
    raise Missing("could not download " + url)


def stanzas(text):
    """The entries of a Packages or Sources file as dictionaries."""
    for block in text.split("\n\n"):
        entry, key = {}, None
        for line in block.splitlines():
            if line[:1] in " \t":
                entry[key] += "\n" + line.strip()
            else:
                key, _, value = line.partition(":")
                entry[key] = value.strip()
        if entry:
            yield entry


def index(base, suite, area, name):
    """One index file, checked against the checksum in the suite's Release file."""
    release = get("%sdists/%s/Release" % (base, suite)).decode()
    path = "%s/%s" % (area, name)
    sums = release.split("\nSHA256:", 1)[1]
    m = re.search(r"\n ([0-9a-f]{64}) +\d+ %s\n" % re.escape(path), sums)
    if not m:
        return []                               # the suite has no such area
    data = get("%sdists/%s/%s" % (base, suite, path))
    if hashlib.sha256(data).hexdigest() != m.group(1):
        raise Missing("wrong checksum: %s %s, try again later" % (suite, path))
    return list(stanzas(lzma.decompress(data).decode("utf-8")))


def archive():
    """All binary and source packages: two dictionaries by (name, version)."""
    binary, source = {}, {}
    jobs = [(base, suite, area, name) for base, suites in ARCHIVES for suite in suites
            for area in AREAS for name in ("binary-amd64/Packages.xz", "source/Sources.xz")]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for job, entries in zip(jobs, pool.map(lambda j: index(*j), jobs)):
            for e in entries:
                if "Directory" in e:
                    e["Base"] = job[0]
                    source[e["Package"], e["Version"]] = e
                else:
                    binary[e["Package"], e["Version"]] = e
    return binary, source


# --- From binary packages to their sources ---------------------------------

def source_of(entry):
    m = re.match(r"(\S+)(?: \((\S+)\))?$", entry.get("Source") or entry["Package"])
    return m.group(1), m.group(2) or entry["Version"]


def only_one(binary, name, fits, what):
    versions = [v for n, v in binary if n == name and fits(v)]
    if len(versions) != 1:
        raise Missing("%s: found %s, expected exactly one version" % (what, versions or "nothing"))
    return versions[0]


def with_boot_loader(packages, grub, shim, binary):
    """The package list with the boot loader packages added."""
    packages = dict(packages)
    # The boot loader is copied into the ISO, so it is not on the package list.
    packages["grub-pc-bin"] = packages["grub-efi-amd64-unsigned"] = grub
    packages["grub-efi-amd64-signed"] = only_one(
        binary, "grub-efi-amd64-signed",
        lambda v: v.endswith("+" + grub.replace("-", "+")), "signed GRUB " + grub)
    packages["shim-signed"] = only_one(
        binary, "shim-signed", lambda v: "+%s-" % shim in v, "signed shim " + shim)
    packages["shim-unsigned"] = only_one(
        binary, "shim-unsigned", lambda v: v.startswith(shim + "-"), "shim " + shim)
    return packages


def needed(packages, binary):
    """{(source, version): set of reasons} for everything in the ISO."""
    lost = ["%s %s" % p for p in sorted(packages.items()) if p not in binary]
    if lost:
        raise Missing("not in the Debian archive any more:\n  " + "\n  ".join(lost))
    result = {}
    for name, version in packages.items():
        entry = binary[name, version]
        result.setdefault(source_of(entry), set()).add(name)
        # Code from other packages that was compiled into this one.
        for key in ("Built-Using", "Static-Built-Using"):
            for used in re.findall(r"(\S+) \(= ([^)\s]+)\)", entry.get(key, "")):
                result.setdefault(used, set()).add("inside " + name)
    return result


def files_of(entry):
    """[(name, size, sha256, url)] of a source package."""
    rows = [r.split() for r in entry["Checksums-Sha256"].splitlines() if r.strip()]
    if not any(r[2].endswith(".dsc") for r in rows):
        raise Missing("no .dsc file for " + entry["Package"])
    return [(r[2], int(r[1]), r[0], "%s%s/%s" % (entry["Base"], entry["Directory"], r[2]))
            for r in rows]


# --- Downloading and packing -----------------------------------------------

def good(path, size, digest):
    if not os.path.exists(path) or os.path.getsize(path) != size:
        return False
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == digest


def fetch(folder, job):
    path = os.path.join(folder, job[0], job[1])
    if not good(path, job[2], job[3]):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        for _ in range(3):
            try:
                request = urllib.request.Request(job[4], headers={"User-Agent": "yeon-sources"})
                with urllib.request.urlopen(request, timeout=60) as a, open(path + ".part", "wb") as f:
                    shutil.copyfileobj(a, f, 2 ** 20)
            except OSError:
                time.sleep(3)
                continue
            if good(path + ".part", job[2], job[3]):
                os.replace(path + ".part", path)
                break
        else:
            return "%s: download failed or wrong checksum" % job[1]
    return None


def manifest(iso, digest, want, source):
    lines = ["Source code of the Debian packages in Yeon OS.",
             "ISO: %s, sha256 %s" % (os.path.basename(iso), digest), "",
             "Every folder is one unchanged Debian source package. How to unpack one:",
             "    dpkg-source -x NAME.dsc", "",
             "source package, version, used by"]
    for (name, version), why in sorted(want.items()):
        lines.append("%s\t%s\t%s" % (name, version, ", ".join(sorted(why))))
    return "\n".join(lines) + "\n"


def package_list(iso, digest, packages, everything, binary):
    lines = ["Debian packages in Yeon OS.",
             "ISO: %s, sha256 %s" % (os.path.basename(iso), digest), "",
             "License of a package: /usr/share/doc/PACKAGE/copyright in the running system.",
             "Packages from non-free-firmware are not free software.",
             "Boot loader packages are not installed, but their files are in the ISO.", "",
             "package\tversion\tarea\tsource package\tsource version\tnote"]
    for name, version in sorted(everything.items()):
        entry = binary[name, version]
        section = entry.get("Section", "")
        area = section.split("/")[0] if "/" in section else "main"
        row = (name, version, area) + source_of(entry)
        lines.append("\t".join(row + (() if name in packages else ("boot loader",))))
    return "\n".join(lines) + "\n"


def main():
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("iso")
    options.add_argument("--list", action="store_true", help="only check, download nothing big")
    o = options.parse_args()
    out = os.path.dirname(os.path.abspath(o.iso))
    target = os.path.join(out, os.path.splitext(os.path.basename(o.iso))[0] + "-sources.tar")

    with open(o.iso, "rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
        packages = installed(iso_file(f, "live/filesystem.packages").decode())
        grub, shim = boot_versions(f)
    print("%d packages in the ISO, GRUB %s, shim %s" % (len(packages), grub, shim))

    binary, source = archive()
    everything = with_boot_loader(packages, grub, shim, binary)
    want = needed(everything, binary)
    lost = ["%s %s (%s)" % (n, v, ", ".join(sorted(why)))
            for (n, v), why in sorted(want.items()) if (n, v) not in source]
    if lost:
        raise Missing("no source code found for:\n  " + "\n  ".join(lost))
    jobs = [("%s_%s" % (n, v.replace(":", "%3a")),) + row
            for n, v in sorted(want) for row in files_of(source[n, v])]
    total = sum(j[2] for j in jobs)
    print("%d source packages, %d files, %.0f MB. Nothing is missing."
          % (len(want), len(jobs), total / 1e6))
    if total > MAX_TAR * 0.99:
        raise Missing("too big for one GitHub release file")
    if o.list:
        return

    with open(target.replace("-sources.tar", "-packages.txt"), "w", encoding="utf-8",
              newline="\n") as f:
        f.write(package_list(o.iso, digest, packages, everything, binary))
    folder = os.path.join(out, "sources")
    have = sum(j[2] for j in jobs if os.path.exists(os.path.join(folder, j[0], j[1])))
    if shutil.disk_usage(out).free - (2 * total - have) < KEEP_FREE:
        raise Missing("not enough disk space, 40 GB must stay free")
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        errors = [e for e in pool.map(lambda j: fetch(folder, j), jobs) if e]
    if errors:
        raise Missing("\n  ".join(["downloads failed:"] + errors))

    if os.path.exists(target):
        os.remove(target)
    with tarfile.open(target + ".part", "w") as tar:
        def add(name, size, data):
            info = tarfile.TarInfo("yeon-sources/" + name)
            info.size, info.mode, info.mtime = size, 0o644, 0
            tar.addfile(info, data)
        text = manifest(o.iso, digest, want, source).encode()
        add("SOURCES.txt", len(text), io.BytesIO(text))
        for j in jobs:
            with open(os.path.join(folder, j[0], j[1]), "rb") as f:
                add(j[0] + "/" + j[1], j[2], f)
    # Read it back: every file must be there and unchanged.
    with tarfile.open(target + ".part") as tar:
        packed = {m.name: hashlib.file_digest(tar.extractfile(m), "sha256").hexdigest() for m in tar}
    if any(packed.get("yeon-sources/%s/%s" % (j[0], j[1])) != j[3] for j in jobs):
        raise Missing("the tar file is damaged")
    if os.path.getsize(target + ".part") >= MAX_TAR:
        raise Missing("the tar file is too big for one GitHub release file")
    os.replace(target + ".part", target)
    print("Done: %s, %.0f MB" % (target, os.path.getsize(target) / 1e6))


if __name__ == "__main__":
    try:
        main()
    except Missing as e:
        sys.exit("STOPPED, the collection is not complete: %s" % e)
