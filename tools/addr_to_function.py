"""Find the function (or data symbol) that lives at a RAM address.

    python tools/addr_to_function.py 0x80009E00
    python tools/addr_to_function.py 0x8063F370 --rel menus

Addresses in the DOL need no --rel. The game and menus RELs load into the same
memory, one at a time, so without --rel an address there is looked up in both.

The names, sizes and files come from config/GYQE01 and the REL addresses from
cvt_rel_addr_to_mapped_addr.py, so this covers the American version only.
debug.rel's load address isn't known, so it can't be looked up.
"""
import argparse
import re
import sys

from cvt_rel_addr_to_mapped_addr import BUILD, REL_LOAD, REPO, section_bases

SYMBOL_RE = re.compile(r"^(\S+) = \.(\w+):0x([0-9A-Fa-f]+);(.*)")
SIZE_RE = re.compile(r"size:0x([0-9A-Fa-f]+)")
SPLIT_RE = re.compile(r"^\s+\.(\w+)\s+start:0x([0-9A-Fa-f]+)\s+end:0x([0-9A-Fa-f]+)")
RELS = [rel for rel, load in REL_LOAD.items() if load["text"] is not None]


def read_config(module, name):
    folder = REPO / "config" / BUILD
    if module != "dol":
        folder = folder / module
    return (folder / name).read_text(encoding="utf-8").splitlines()


def find_file(module, section, offset):
    """The source file whose split holds the offset, or None if it isn't split."""
    current = None
    for line in read_config(module, "splits.txt"):
        if line and not line[0].isspace():
            current = line.rstrip().rstrip(":")
            continue
        m = SPLIT_RE.match(line)
        if m and m[1] == section and int(m[2], 16) <= offset < int(m[3], 16):
            return current
    return None


def look_up(address, module):
    """(name, kind, section, symbol start, size) for each symbol over the address.

    Symbols in the DOL have absolute addresses, and in a REL an offset into their section."""
    bases = {} if module == "dol" else section_bases(module)
    found = []
    for line in read_config(module, "symbols.txt"):
        m = SYMBOL_RE.match(line)
        size = SIZE_RE.search(line)
        if not m or not size:
            continue
        name, section, start, rest = m[1], m[2], int(m[3], 16), m[4]
        if module != "dol" and section not in bases:
            continue
        ram = bases.get(section, 0) + start
        if ram <= address < ram + int(size[1], 16):
            kind = "function" if "type:function" in rest else "data"
            found.append((name, kind, section, start, int(size[1], 16)))
    return found


def main():
    parser = argparse.ArgumentParser(
        description="Find the function that lives at a RAM address (American version).")
    parser.add_argument("address", help="RAM address in hex, such as 0x8063F370")
    parser.add_argument("--rel", choices=RELS, help="the REL that was loaded")
    args = parser.parse_args()
    try:
        address = int(args.address, 16)
    except ValueError:
        parser.error("%r is not a hex address" % args.address)

    matches = 0
    for module in ["dol"] + ([args.rel] if args.rel else RELS):
        for name, kind, section, start, size in look_up(address, module):
            matches += 1
            ram = start if module == "dol" else section_bases(module)[section] + start
            print("%s + 0x%X" % (name, address - ram) if address != ram else name)
            print("  %s in %s, .%s, 0x%08X-0x%08X" % (
                kind, "main.dol" if module == "dol" else module + ".rel",
                section, ram, ram + size))
            if module != "dol":
                print("  offset in the REL's .%s: 0x%X" % (section, address - ram + start))
            print("  file: %s" % (find_file(module, section, start) or "(not split yet)"))
    if not matches:
        sys.exit("No known symbol at 0x%08X%s." % (
            address, " in main.dol or %s.rel" % args.rel if args.rel else ""))


if __name__ == "__main__":
    main()
