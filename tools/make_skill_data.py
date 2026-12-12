"""Builds Data/SkillColors.lua for CraftRank: where each craft turns yellow, green and gray.

Source: TylesserData (WoW Forever player data, MIT), Data/recipes.lua: per craft a table colors[skill] = colour of the
recipe in the profession window of a player at that skill ("optimal", "medium", "easy", "trivial").

Why not mediumAt / easyAt / trivialAt: TylesserData writes the LOWEST skill each colour was seen at. That is only an upper
bound of the edge (the colour started at or before it): a recipe first seen green at 140 by players who were not looking
between 125 and 139 turned green somewhere in 126..140. 0.25.1 and older read them as exact edges, so recipes showed
green (and gray) later than in game; Spiced Wolf Meat, only seen at 300, was "gray from 300".

What this writes, per edge (yellow, green, gray), from the colours seen:
  hi = lowest skill seen in that colour or a later one  (the edge is at or below it)
  lo = highest skill seen in an earlier colour          (the edge is above it)
  skill[id]  = { yellow, green, gray }  exact edges only (lo + 1 == hi), 0 = not proven
  bounds[id] = { yLo, yHi, gLo, gHi, tLo, tHi }  0 = no bound; an edge whose lo >= hi (conflicting reports) has none
The addon estimates every edge from the learn skill and keeps it inside its bounds (LevelColors.lua ns.SkillColors).

With --db2, the game's own table SkillLineAbility of the WoW Forever client (a wago.tools CSV export) gives every edge
exactly: yellow = TrivialSkillLineRankLow, gray = TrivialSkillLineRankHigh, green = floor((yellow + gray) / 2). Checked
against every proven edge above (yellow 100/100, green 106/106 with floor, 88 with round, gray 104/104) and every range
(452/452 crafts). Those crafts get skill[] from the table and no bounds[]; bounds[] stays for crafts the table lacks.
MinSkillLineRank is not the learn skill (1 for almost every craft) and is not used.

Usage: python3 make_skill_data.py <TylesserData folder> <output SkillColors.lua> [--db2 <SkillLineAbility.csv> --build <version>]
Rerun when TylesserData updates (the same folder as make_recipe_data.py) or the Forever build changes; see docs/DATA.md.
"""
import csv
import sys
import lupa

# skill lines of the professions (Data/Recipes.lua lines plus Survival); other lines in the table are not crafts
PROFESSION_LINES = {40, 129, 164, 165, 171, 182, 185, 186, 197, 202, 333, 356, 393}

ORDER = {"optimal": 0, "medium": 1, "easy": 2, "trivial": 3}


def load(folder):
    L = lupa.LuaRuntime()
    ns = L.eval("{data={}}")
    run = L.eval('function(src, ns) local f = assert(load(src)); f("TylesserData", ns) end')
    for name in ("built", "recipes"):
        run(open(f"{folder}/Data/{name}.lua", encoding="utf-8").read(), ns)
    return ns


def edges(colors):
    """[(lo, hi)] for yellow, green, gray; None = unknown."""
    seen = {}
    for k in colors.keys():
        c = ORDER.get(colors[k])
        if c is not None:
            seen[int(k)] = c
    out = []
    for i in (1, 2, 3):
        hi = min((k for k, c in seen.items() if c >= i), default=None)
        lo = max((k for k, c in seen.items() if c < i), default=None)
        if lo is not None and hi is not None and lo >= hi:
            lo = hi = None  # reports disagree: no bound for this edge
        out.append((lo, hi))
    return out


def load_db2(path):
    """{spellID: (yellow, green, gray)} from a SkillLineAbility CSV; crafts with rows that disagree are left out."""
    found, bad = {}, set()
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if int(r["SkillLine"]) not in PROFESSION_LINES:
                continue
            y, t = int(r["TrivialSkillLineRankLow"]), int(r["TrivialSkillLineRankHigh"])
            if y <= 0 or t < y:
                continue
            sid = int(r["Spell"])
            e = (y, (y + t) // 2, t)
            if found.get(sid, e) != e:
                bad.add(sid)
            found[sid] = e
    for sid in bad:
        del found[sid]
    return found


def main(folder, out_path, db2=None, build="?"):
    ns = load(folder)
    built = ns.data.built
    date = built["date"] if built else "?"
    exact, bounds = {}, {}
    for rid in ns.data.recipes.keys():
        colors = ns.data.recipes[rid]["colors"]
        if colors is None:
            continue
        e = edges(colors)
        if all(lo is None and hi is None for lo, hi in e):
            continue
        ex = [lo + 1 if lo is not None and hi is not None and lo + 1 == hi else 0 for lo, hi in e]
        known = [x for x in ex if x]
        if known != sorted(set(known)):
            ex = [0, 0, 0]
        if any(ex):
            exact[int(rid)] = ex
        flat = []
        for lo, hi in e:
            flat += [lo or 0, hi or 0]
        bounds[int(rid)] = flat
    table = load_db2(db2) if db2 else {}
    tylesser = len(exact)
    for rid, e in table.items():
        exact[rid] = list(e)
        bounds.pop(rid, None)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("-- Generated by tools/make_skill_data.py. Don't edit: rebuild instead.\n")
        if table:
            f.write(f"-- Source: SkillLineAbility of WoW Forever build {build} (wago.tools DB2 export), and TylesserData {date}\n")
            f.write("--   (recipe colours seen by WoW Forever players, MIT) for the crafts the table lacks.\n")
            f.write("-- skill[spellID] = { yellow, green, gray }: exact edges (table: TrivialSkillLineRankLow, floor of the middle,\n")
            f.write("--   TrivialSkillLineRankHigh; else proven by sightings in the colour at that skill and the one before a point lower),\n")
            f.write("--   0 = not proven.\n")
        else:
            f.write(f"-- Source: TylesserData {date} (recipe colours seen by WoW Forever players, MIT).\n")
            f.write("-- skill[spellID] = { yellow, green, gray }: proven edges only (seen in the colour at that skill and in the colour before one\n")
            f.write("--   point lower), 0 = not proven.\n")
        f.write("-- bounds[spellID] = { yLo, yHi, gLo, gHi, tLo, tHi }: the edge is above Lo (an earlier colour was seen there) and at or\n")
        f.write("--   below Hi (that colour or a later one was seen there); 0 = no bound. Leveling.lua estimates inside them.\n")
        f.write("local _, ns = ...\n")
        f.write("ns.recipeDB = ns.recipeDB or {}\n")
        f.write(f'ns.recipeDB.skill, ns.recipeDB.bounds, ns.recipeDB.skillBuilt = {{}}, {{}}, "{date}"\n')
        if table:
            f.write(f'ns.recipeDB.skillBuild = "{build}"\n')
        f.write("local S, B = ns.recipeDB.skill, ns.recipeDB.bounds\n")
        for rid in sorted(exact):
            f.write("S[%d]={%d,%d,%d}\n" % (rid, *exact[rid]))
        for rid in sorted(bounds):
            f.write("B[%d]={%s}\n" % (rid, ",".join(str(x) for x in bounds[rid])))
    print(f"{len(bounds)} crafts with colour bounds, {len(exact)} with at least one proven edge "
          f"(yellow {sum(1 for v in exact.values() if v[0])}, green {sum(1 for v in exact.values() if v[1])}, "
          f"gray {sum(1 for v in exact.values() if v[2])})")
    if table:
        print(f"SkillLineAbility {build}: {len(table)} crafts with exact edges (sightings alone proved edges of {tylesser})")


if __name__ == "__main__":
    args = sys.argv[1:]
    opts = {}
    for flag in ("--db2", "--build"):
        if flag in args:
            i = args.index(flag)
            if i + 1 >= len(args):
                sys.exit(__doc__)
            opts[flag] = args[i + 1]
            del args[i:i + 2]
    if len(args) != 2 or ("--build" in opts and "--db2" not in opts):
        sys.exit(__doc__)
    main(args[0], args[1], opts.get("--db2"), opts.get("--build", "?"))
