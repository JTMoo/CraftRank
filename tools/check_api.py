#!/usr/bin/env python3
"""Checks the Blizzard API that CraftRank uses against the Forever UI source.

Usage:
    python3 tools/check_api.py <path to wow-ui-source Interface folder> [--strict] [--verbose]

The folder is the `Interface` directory of https://github.com/Gethe/wow-ui-source (branch `forever`),
the one that contains `AddOns/Blizzard_APIDocumentationGenerated`.

What it extracts from the addon's .lua files (Data/Vendors.lua and tests are skipped):
  - every C_Namespace.Function reference
  - every plain global function call (CreateFrame, GetMerchantItemLink, ...)
It ignores Lua builtins, the addon's own functions, and local names (variables, parameters).

Each name is reported as:
  docs     listed as a function in Blizzard_APIDocumentationGenerated
  used     not documented, but called by Blizzard's own Lua (counts as proof)
  defined  defined in Blizzard's Lua (a Lua-side helper such as FauxScrollFrame_Update)
  guarded  not confirmed, but the addon tests for it first (`if X then`, `X and ...`) and has a fallback
  MISSING  not confirmed and not guarded: add an existence check and a fallback
Exit code is 1 with --strict when something is MISSING.
"""
import os
import re
import sys
from collections import defaultdict

ADDON_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_FILES = {os.path.join("Data", "Vendors.lua"), os.path.join("Data", "VendorKinds.lua"), os.path.join("Data", "Training.lua"), os.path.join("Data", "Drops.lua")}

LUA_BUILTINS = set("""
assert collectgarbage dofile error getmetatable ipairs load loadfile loadstring next pairs pcall print rawequal
rawget rawset require select setmetatable tonumber tostring type unpack xpcall
""".split())
KEYWORDS = set("""
and break do else elseif end false for function goto if in local nil not or repeat return then true until while
""".split())


def strip_lua(src):
    """Removes comments and string contents so that code patterns only match real code."""
    out = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if src.startswith("--", i):
            m = re.match(r"--\[(=*)\[", src[i:])
            if m:
                end = src.find("]" + m.group(1) + "]", i)
                i = n if end < 0 else end + len(m.group(1)) + 2
            else:
                end = src.find("\n", i)
                i = n if end < 0 else end
            continue
        if c in "\"'":
            j = i + 1
            while j < n and src[j] != c and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
            out.append('""')
            i = j + 1
            continue
        m = re.match(r"\[(=*)\[", src[i:]) if c == "[" else None
        if m:
            end = src.find("]" + m.group(1) + "]", i)
            out.append('""')
            i = n if end < 0 else end + len(m.group(1)) + 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


CALL_RE = re.compile(r"(?<![\w.:])([A-Za-z_]\w*)\s*\(")
PCALL_RE = re.compile(r"\bpcall\(\s*([A-Za-z_]\w*)\s*[,)]")
NAME = r"(C_[A-Za-z0-9_]+\.[A-Za-z_]\w*|[A-Za-z_]\w*)"
GUARD_RES = [
    re.compile(r"\b(?:if|elseif|and|or|not)\s+" + NAME + r"\s*(?:then|and|or|\)|,|$)"),
    re.compile(NAME + r"\s+and\b"),
]
CNS_RE = re.compile(r"\b(C_[A-Za-z0-9_]+)\.([A-Za-z_]\w*)")


def addon_usage(addon_dir):
    """Returns (cfuncs, globals, guarded) as {name: [(file, line), ...]} and a set of names tested before use."""
    cfuncs, calls = defaultdict(list), defaultdict(list)
    guarded = set()
    locals_, own_globals = set(), set()
    for root, dirs, files in os.walk(addon_dir):
        dirs[:] = [d for d in dirs if d not in (".git", "tests", "tools", "licenses")]
        for fn in sorted(files):
            if not fn.endswith(".lua"):
                continue
            path = os.path.join(root, fn)
            rel = os.path.relpath(path, addon_dir)
            if rel in SKIP_FILES:
                continue
            with open(path, encoding="utf-8", errors="replace") as fh:
                code = strip_lua(fh.read())
            # Names the addon declares itself.
            for m in re.finditer(r"\blocal\s+function\s+(\w+)", code):
                locals_.add(m.group(1))
            for m in re.finditer(r"\blocal\s+([\w\s,]+?)\s*(?:=|$|\n)", code):
                locals_.update(re.findall(r"\w+", m.group(1)))
            for m in re.finditer(r"\bfunction\s*[\w.:]*\s*\(([^)]*)\)", code):
                locals_.update(re.findall(r"\w+", m.group(1)))
            for m in re.finditer(r"\bfor\s+([\w\s,]+?)\s+(?:in|=)\b", code):
                locals_.update(re.findall(r"\w+", m.group(1)))
            for m in re.finditer(r"^\s*function\s+([A-Za-z_]\w*)\s*\(", code, re.M):
                own_globals.add(m.group(1))
            for m in re.finditer(r"^([A-Za-z_]\w*)\s*=\s*function", code, re.M):
                own_globals.add(m.group(1))
            # Usage.
            for ln, line in enumerate(code.split("\n"), 1):
                for g in GUARD_RES:
                    for m in g.finditer(line):
                        guarded.add(m.group(1))
                for m in CNS_RE.finditer(line):
                    cfuncs[m.group(1) + "." + m.group(2)].append((rel, ln))
                for m in CALL_RE.finditer(line):
                    name = m.group(1)
                    before = line[: m.start()]
                    if re.search(r"\bfunction\s+$", before):
                        continue  # a definition
                    calls[name].append((rel, ln))
                for m in PCALL_RE.finditer(line):
                    calls[m.group(1)].append((rel, ln))
    globals_ = {
        k: v for k, v in calls.items()
        if k not in LUA_BUILTINS and k not in KEYWORDS and k not in locals_ and k not in own_globals
    }
    return dict(cfuncs), globals_, guarded


def blizzard_docs(interface):
    """Function names from the generated API docs: {namespace or None: set(names)}."""
    docs = defaultdict(set)
    folder = os.path.join(interface, "AddOns", "Blizzard_APIDocumentationGenerated")
    if not os.path.isdir(folder):
        sys.exit("Not found: %s\nPass the Interface folder of wow-ui-source." % folder)
    for fn in os.listdir(folder):
        if not fn.endswith(".lua"):
            continue
        with open(os.path.join(folder, fn), encoding="utf-8", errors="replace") as fh:
            lines = fh.read().split("\n")
        ns, in_system, pending = None, False, None
        for i, line in enumerate(lines):
            m = re.match(r'\s*Name = "(\w+)",\s*$', line)
            if m:
                pending = m.group(1)
                nxt = lines[i + 1] if i + 1 < len(lines) else ""
                t = re.match(r'\s*Type = "(\w+)"', nxt)
                if t and t.group(1) == "System":
                    ns, in_system = None, True
                elif t and t.group(1) == "Function" and in_system:
                    docs[ns].add(pending)
                continue
            m = re.match(r'\s*Namespace = "(\w+)"', line)
            if m and in_system:
                ns = m.group(1)
    return docs


def blizzard_lua(interface):
    """Scans Blizzard's Lua. Returns (called names, C_ functions seen, globals defined in Lua)."""
    called, cseen, defined = defaultdict(int), defaultdict(int), set()
    for root, dirs, files in os.walk(os.path.join(interface, "AddOns")):
        if "APIDocumentation" in os.path.basename(root) or "Blizzard_APIDocumentationGenerated" in root:
            continue
        for fn in files:
            if not fn.endswith((".lua", ".xml")):
                continue
            with open(os.path.join(root, fn), encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            for m in CNS_RE.finditer(text):
                cseen[m.group(1) + "." + m.group(2)] += 1
            if not fn.endswith(".lua"):
                continue
            for m in CALL_RE.finditer(text):
                called[m.group(1)] += 1
            for m in PCALL_RE.finditer(text):
                called[m.group(1)] += 1
            for m in re.finditer(r"^\s*function\s+([A-Za-z_]\w*)\s*\(", text, re.M):
                defined.add(m.group(1))
            for m in re.finditer(r"^([A-Za-z_]\w*)\s*=\s*function", text, re.M):
                defined.add(m.group(1))
    return called, cseen, defined


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    strict, verbose = "--strict" in argv, "--verbose" in argv
    if len(args) != 1:
        sys.exit(__doc__)
    interface = args[0]
    docs = blizzard_docs(interface)
    called, cseen, defined = blizzard_lua(interface)
    cfuncs, globals_, guarded = addon_usage(ADDON_DIR)

    rows = []  # (name, status, detail, uses)

    def missing(name):
        return "guarded" if name in guarded else "MISSING"

    for name in sorted(cfuncs):
        ns, fn = name.split(".", 1)
        if fn in docs.get(ns, ()):
            rows.append((name, "docs", "", cfuncs[name]))
        elif cseen.get(name):
            rows.append((name, "used", "%d uses in Blizzard UI" % cseen[name], cfuncs[name]))
        else:
            rows.append((name, missing(name), "", cfuncs[name]))
    for name in sorted(globals_):
        if name in docs.get(None, ()):
            rows.append((name, "docs", "", globals_[name]))
        elif called.get(name):
            rows.append((name, "used", "%d calls in Blizzard Lua" % called[name], globals_[name]))
        elif name in defined:
            rows.append((name, "defined", "defined in Blizzard Lua", globals_[name]))
        else:
            rows.append((name, missing(name), "", globals_[name]))

    width = max(len(r[0]) for r in rows) + 2
    for name, status, detail, uses in rows:
        if status in ("MISSING", "guarded") or verbose:
            where = ", ".join("%s:%d" % u for u in uses[:3]) + (" ..." if len(uses) > 3 else "")
        else:
            where = ""
        print("%-*s %-8s %-26s %s" % (width, name, status, detail, where))
    counts = defaultdict(int)
    for r in rows:
        counts[r[1]] += 1
    print()
    print("%d names: %d in docs, %d used by Blizzard Lua, %d defined in Blizzard Lua, %d guarded, %d MISSING" % (
        len(rows), counts["docs"], counts["used"], counts["defined"], counts["guarded"], counts["MISSING"]))
    if counts["MISSING"]:
        print("MISSING: add an existence check and a fallback for these.")
    return 1 if strict and counts["MISSING"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
