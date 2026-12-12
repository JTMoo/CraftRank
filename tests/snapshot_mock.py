"""Characterization snapshots: what the addon computes, as plain text (see CLAUDE.md, Testing).

The addon runs in fresh mock runtimes with fixed data (tests/bench_data.lua, tests/leveling_fixture.lua). The cases
in tests/snapshot_cases.lua dump rankings, flips, sort orders, shopping lists, colours, acquisition, tooltips, market
numbers, cooldowns and the Leveling plans. tests/snapshots/*.txt hold the expected text. pairs() is sorted in these
runtimes (tests/sorted_pairs.lua), so rows that tie keep the same order from one run to the next.

  python3 tests/snapshot_mock.py              compare; a difference prints a unified diff and exits 1
  python3 tests/snapshot_mock.py --out DIR    write what it generates to DIR (compare two runs)
  python3 tests/snapshot_mock.py --update     rewrite tests/snapshots (only for a change of behaviour that is meant)

test_mock.py calls check() as its last section, so CI compares too.
"""
import difflib, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mockenv

SNAP_DIR = os.path.join(HERE, "snapshots")
# (data loaded after the saved variables are reset to a new install, the case function, the files it writes)
RUNS = [
    (["bench_data.lua"], "RUN_DATA",
     ["rank.txt", "flips.txt", "sort.txt", "shopping.txt", "acquire.txt", "colors.txt", "cooldowns.txt",
      "tooltips.txt", "market.txt"]),
    (["bench_data.lua"], "RUN_LEVELING_TAILORING", ["leveling.txt"]),
    (["leveling_fixture.lua"], "RUN_LEVELING_FIXTURE", ["leveling_fixture.txt"]),
]


def read(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return f.read()


def generate():
    """Runs every case in its own runtime and returns { snapshot file name: text }."""
    out = {}
    for data, fn, files in RUNS:
        L = mockenv.load(read("sorted_pairs.lua"))
        L.execute(read("snapshot_cases.lua"))
        L.globals().CAPTURE_DEFAULTS()
        for name in data:
            L.execute(read(name))
        L.globals()[fn]()
        for name in files:
            text = L.globals().SNAP_TEXT(name)
            out[name] = text.decode("utf-8") if isinstance(text, bytes) else text
    return out


def generate_ui():
    """The frames of every tools/render_preview.py state: each shown frame with text or a button, and its rectangle."""
    sys.path.insert(0, os.path.join(mockenv.ROOT, "tools"))
    import render_preview as rp
    saved = mockenv.DEFAULT_PRE
    mockenv.DEFAULT_PRE = read("sorted_pairs.lua")
    lines = []
    # the version shown in the window and on the options page changes with every release: not part of the behaviour
    with open(os.path.join(mockenv.ROOT, "CraftRank.toc"), encoding="utf-8") as toc:
        version = next(l.split(":", 1)[1].strip() for l in toc if l.startswith("## Version:"))
    try:
        for name, doc, fn in rp.STATES:
            L = rp.new_fresh_world() if getattr(fn, "fresh", False) else rp.new_world()
            fn(L, {})
            L.execute("RunTimers()")
            nodes = rp.dump(L)
            lay = rp.Layout(nodes)
            lines.append("## " + name)
            for n in nodes:
                if not n.get("shown"):
                    continue
                text = n.get("text")
                kind = n.get("kind") or "?"
                if not (text or kind in ("Button", "CheckButton", "DropdownButton", "EditBox")):
                    continue
                r = lay.rect(n["id"])
                if text and version in text:
                    text = text.replace(version, "<version>")
                    r = r and r[1:2]  # left edge, width and height follow the length of the version (right-aligned text)
                where = "none" if not r else ",".join("%.1f" % v for v in r)
                lines.append("%s %s %s [%s] %s" % (kind, n.get("name") or "-", where, "" if text is None else text,
                                                   "" if n.get("justifyH") is None else n.get("justifyH")))
    finally:
        mockenv.DEFAULT_PRE = saved
    return {"ui.txt": "\n".join(lines) + "\n"}


def compare(generated):
    """Returns a list of problems (empty when every snapshot matches)."""
    problems = []
    for name in sorted(generated):
        path = os.path.join(SNAP_DIR, name)
        if not os.path.exists(path):
            problems.append("snapshots/%s is missing (run --update once, only when the change is meant)" % name)
            continue
        with open(path, encoding="utf-8") as f:
            expected = f.read()
        if expected != generated[name]:
            diff = list(difflib.unified_diff(expected.splitlines(True), generated[name].splitlines(True),
                                             "snapshots/" + name, "generated/" + name, n=2))
            shown = "".join(diff[:150])
            if len(diff) > 150:
                shown += "... %d more diff lines\n" % (len(diff) - 150)
            problems.append(shown)
    for name in sorted(os.listdir(SNAP_DIR)) if os.path.isdir(SNAP_DIR) else []:
        if name.endswith(".txt") and name not in generated:
            problems.append("snapshots/%s is not produced by any case any more" % name)
    return problems


def write(generated, directory):
    os.makedirs(directory, exist_ok=True)
    for name, text in generated.items():
        with open(os.path.join(directory, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


def check():
    """Compares with tests/snapshots; raises AssertionError with the diff on any difference."""
    generated = generate()
    generated.update(generate_ui())
    problems = compare(generated)
    if problems:
        raise AssertionError("snapshot differences (the code changed what the addon computes):\n" + "\n".join(problems))
    print("ok: %d snapshot files match (%s)" % (len(generated), ", ".join(sorted(generated))))


if __name__ == "__main__":
    args = sys.argv[1:]
    generated = generate()
    generated.update(generate_ui())
    if "--update" in args:
        write(generated, SNAP_DIR)
        print("snapshots written: %s" % ", ".join(sorted(generated)))
    elif "--out" in args:
        write(generated, args[args.index("--out") + 1])
        print("written to %s" % args[args.index("--out") + 1])
    else:
        problems = compare(generated)
        if problems:
            print("\n".join(problems))
            sys.exit(1)
        print("ok: %d snapshot files match" % len(generated))
