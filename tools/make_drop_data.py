"""Builds Data/Drops.lua for CraftRank: where recipe items drop (mobs, chests, containers, fishing, pickpocketing).

Sources (same as the other generators):
  1. cMaNGOS classic-db: creature_loot_template / reference_loot_template / gameobject_loot_template / item_loot_template /
     pickpocketing_loot_template / fishing_loot_template (the loot), creature_template (names, levels, loot ids, faction templates),
     creature / creature_spawn_entry / gameobject / gameobject_template (spawn positions of the mobs and chests).
  2. TylesserData (MIT): the faction of an NPC (see factions.py) and the entrances of the dungeons (instances.lua, a uiMapID and a
     position, so a dungeon drop can be pinned at its entrance).

How the chance is worked out (cMaNGOS loot rules): an ungrouped row drops with its own chance; the rows of one group drop at most one
item, the explicit chances count as they are and the rows without a chance share what is left; a row with a negative mincountOrRef is a
reference to a reference_loot_template that is rolled `maxcount` times with the row's chance. The chance of an item is the chance that one
kill (or one opened chest or container) gives it, as a fraction, stored in hundredths of a percent.

What it writes (ns.dropDB, loaded by Drops.lua):
  items[itemID] = { class, n, lvlLo, lvlHi, { source, ... } }
      class "d": a few sources dominate (the sources are named), "w": a world drop (at least WORLD_MIN_MOBS mobs, none above
      WORLD_TOP1: no sources are kept, only the summary);
      n = how many different mobs and chests drop it, lvlLo / lvlHi = the levels the mobs are mostly (10th to 90th percentile weighted
      by chance; 0 when none), sources = the best ones by chance, at most 3 per side (Alliance and Horde each get their own top 3, a
      neutral source counts for both; a source under TAIL of the best one's chance is left out), best first.
  source = { kind, id, chance }, kind "c" creature (id = npcID, mobs[id]), "o" chest or other object (id = objectID, mobs[-id]),
      "p" pickpocketing (a creature), "i" container item (id = itemID of the bag or box), "f" fishing (no id).
  mobs[id] = { name, fac, uiMapID, x%, y%, continent, worldX, worldY, minLevel, maxLevel, "dungeon name" }
      the same first eight fields as the NPC rows of Data/Vendors.lua (VendorDB.Npc reads them); a dungeon mob has the dungeon's entrance
      as its position (uiMapID, x%, y%, Forever's instances.lua) when it is known, else none.

Usage: python3 make_drop_data.py <ClassicDB_*.sql.gz> <TylesserData folder> <Data/Recipes.lua> <output Drops.lua>
"""
import collections, os, re, sys
import lupa
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import factions
import make_vendor_data as base

WANT = {"creature_template", "creature", "creature_spawn_entry", "creature_loot_template", "reference_loot_template",
        "gameobject_loot_template", "gameobject_template", "gameobject", "item_loot_template", "pickpocketing_loot_template",
        "fishing_loot_template", "item_template", "creature_questrelation", "creature_involvedrelation", "quest_template"}

RECIPE_CLASS = 9
CONTINENTS = (0, 1)
PVP_MAPS = {30, 489, 529}      # battlegrounds: not somewhere to farm a recipe
OBJECT_TYPES = {3, 25}         # chest, fishing hole: data1 is the loot template
INSTANCES = {33: "Shadowfang Keep", 34: "The Stockade", 36: "The Deadmines", 43: "Wailing Caverns", 47: "Razorfen Kraul",
             48: "Blackfathom Deeps", 70: "Uldaman", 90: "Gnomeregan", 109: "Sunken Temple", 129: "Razorfen Downs",
             189: "Scarlet Monastery", 209: "Zul'Farrak", 229: "Blackrock Spire", 230: "Blackrock Depths", 249: "Onyxia's Lair",
             289: "Scholomance", 309: "Zul'Gurub", 329: "Stratholme", 349: "Maraudon", 369: "Deeprun Tram", 389: "Ragefire Chasm",
             409: "Molten Core", 429: "Dire Maul", 469: "Blackwing Lair", 509: "Ruins of Ahn'Qiraj", 531: "Temple of Ahn'Qiraj",
             533: "Naxxramas", 450: "Hall of Legends", 449: "Champions' Hall"}
WORLD_MIN_MOBS = 12     # at least this many mobs drop it ...
WORLD_TOP1 = 0.05       # ... and none of them more often than this: a world drop (nothing worth farming by name)
KEEP = 3                # sources kept per side
TAIL = 0.2              # a source under this share of the best one's chance is not worth naming
MAX_OBJECT_SPAWNS = 8   # a chest that spawns more often than this is part of the world, not a place to go to (Solid Chest ...)
MAX_CONTAINER_ITEMS = 12  # a bag or box that holds more recipes than this is generic loot (junk boxes, lockboxes)
MIN_CHANCE = 1          # hundredths of a percent: below 0.01% a source is noise


def lua_str(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def read_recipe_items(path):
    """Every recipe item the bundled recipe data knows (items and the English-name fallback)."""
    L = lupa.LuaRuntime()
    L.execute("NS = {}")
    L.execute("local src = ...; local f = assert(load(src)); f('CraftRank', NS)", open(path, encoding="utf-8").read())
    db = L.eval("NS.recipeDB")
    items = {int(v) for v in db["items"].values()} | {int(v) for v in db["names"].values()}
    return items


def read_instances(folder):
    """{ map id: (name, uiMapID, x%, y%) } for the dungeons Forever's collector entered."""
    L = lupa.LuaRuntime()
    ns = L.eval("{data={}}")
    L.eval('function(src, ns) local f = assert(load(src)); f("TylesserData", ns) end')(open(f"{folder}/Data/instances.lua", encoding="utf-8").read(), ns)
    out = {}
    for iid, e in ns.data.instances.items():
        ent = e["entrance"]
        if not ent:
            continue
        for ui, flat in ent.items():
            flat = list(flat.values())
            if len(flat) >= 2:
                out[int(iid)] = (e["name"], int(ui), float(flat[0]), float(flat[1]))
                break
    return out


class Loot:
    """cMaNGOS loot rules: the chance (0..1) of every item of a template, references resolved."""

    def __init__(self, rows):
        self.t = {}
        for name in ("creature_loot_template", "reference_loot_template", "gameobject_loot_template", "item_loot_template",
                     "pickpocketing_loot_template", "fishing_loot_template"):
            d = collections.defaultdict(list)
            for r in rows[name]:
                d[r["entry"]].append(r)
            self.t[name] = d
        self.memo = {}

    def table(self, kind, entry, depth=0):
        key = (kind, entry)
        if key not in self.memo:
            self.memo[key] = {}  # a reference cycle ends here
            self.memo[key] = self._compute(self.t[kind].get(entry, []), depth)
        return self.memo[key]

    def _compute(self, rows, depth):
        none = collections.defaultdict(lambda: 1.0)

        def add(item, p):
            if p > 0:
                none[item] *= 1 - min(1.0, p)

        groups = collections.defaultdict(list)
        for r in rows:
            if r["groupid"] == 0:
                self._row(r, abs(r["ChanceOrQuestChance"]), add, depth)
            else:
                groups[r["groupid"]].append(r)
        for rs in groups.values():
            explicit = sum(abs(r["ChanceOrQuestChance"]) for r in rs)
            zero = [r for r in rs if not r["ChanceOrQuestChance"]]
            share = max(0.0, 100 - explicit) / len(zero) if zero else 0
            for r in rs:
                self._row(r, abs(r["ChanceOrQuestChance"]) or share, add, depth)
        return {i: 1 - v for i, v in none.items()}

    def _row(self, r, chance, add, depth):
        p = chance / 100.0
        ref = r["mincountOrRef"]
        if ref < 0:
            if depth > 4:
                return
            sub = self.table("reference_loot_template", -ref, depth + 1)
            rolls = max(1, r["maxcount"] or 1)
            for item, q in sub.items():
                add(item, p * (1 - (1 - q) ** rolls))
        else:
            add(r["item"], p)


def medoid(points):
    """The point with the smallest summed distance to the others (at most 80 candidates, deterministic)."""
    if len(points) > 80:
        step = len(points) / 80.0
        points = [points[int(i * step)] for i in range(80)]
    best, bd = points[0], None
    for p in points:
        d = sum((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 for q in points)
        if bd is None or d < bd:
            best, bd = p, d
    return best


def weighted_percentile(pairs, q):
    """pairs = [(value, weight)], the value below which q of the weight lies."""
    pairs = sorted(pairs)
    total = sum(w for _, w in pairs)
    if not total:
        return 0
    acc = 0.0
    for v, w in pairs:
        acc += w
        if acc >= q * total - 1e-12:
            return v
    return pairs[-1][0]


def main(classic_path, tyl_folder, recipes_lua, out_path):
    rows = base.load_classic(classic_path, WANT)
    ct = {r["Entry"]: r for r in rows["creature_template"]}
    qt = {r["entry"]: r for r in rows["quest_template"]}
    items = {r["entry"]: r for r in rows["item_template"]}
    _, tn, tdate = base.load_tylesser(tyl_folder)
    inst = read_instances(tyl_folder)
    links = [(r["id"], r["quest"]) for r in rows["creature_questrelation"] + rows["creature_involvedrelation"]]
    fac_of = factions.Factions(ct, qt, links, tn)

    # which items: every recipe item the bundled data knows, and every other recipe-class item (tooltips of any recipe)
    wanted = read_recipe_items(recipes_lua)
    targets = set(wanted) | {e for e, r in items.items() if r["class"] == RECIPE_CLASS}

    # spawns of every creature entry (a spawn without an id rolls one of its creature_spawn_entry entries) and object
    spawn_entries = collections.defaultdict(list)
    for r in rows["creature_spawn_entry"]:
        spawn_entries[r["guid"]].append(r["entry"])
    cspawns = collections.defaultdict(list)  # npcID -> [(map, x, y)]
    for r in rows["creature"]:
        for e in ([r["id"]] if r["id"] else spawn_entries.get(r["guid"], [])):
            cspawns[e].append((r["map"], r["position_x"], r["position_y"]))
    ospawns = collections.defaultdict(list)
    for r in rows["gameobject"]:
        ospawns[r["id"]].append((r["map"], r["position_x"], r["position_y"]))
    objects = {r["entry"]: r for r in rows["gameobject_template"]}

    loot = Loot(rows)
    by_loot = collections.defaultdict(list)
    by_pick = collections.defaultdict(list)
    for e, c in ct.items():
        if c["LootId"]:
            by_loot[c["LootId"]].append(e)
        if c["PickpocketLootId"]:
            by_pick[c["PickpocketLootId"]].append(e)
    by_object = collections.defaultdict(list)
    for e, o in objects.items():
        if o["type"] in OBJECT_TYPES and o["data1"]:
            by_object[o["data1"]].append(e)

    # raw sources per item: (kind, id, probability)
    raw = collections.defaultdict(list)

    def collect(kind_table, owners, kind, spawns):
        for entry, who in owners.items():
            d = loot.table(kind_table, entry)
            for item in targets & d.keys():
                for npc in who:
                    if spawns.get(npc):
                        raw[item].append((kind, npc, d[item]))

    collect("creature_loot_template", by_loot, "c", cspawns)
    collect("pickpocketing_loot_template", by_pick, "p", cspawns)
    collect("gameobject_loot_template", by_object, "o", {k: v for k, v in ospawns.items() if len(v) <= MAX_OBJECT_SPAWNS})
    for entry in loot.t["item_loot_template"]:
        d = loot.table("item_loot_template", entry)
        held = targets & d.keys()
        if len(held) > MAX_CONTAINER_ITEMS:
            continue
        for item in held:
            if entry in items and entry != item:
                raw[item].append(("i", entry, d[item]))
    fishing = {}
    for entry in loot.t["fishing_loot_template"]:
        for item, p in loot.table("fishing_loot_template", entry).items():
            if item in targets:
                fishing[item] = max(fishing.get(item, 0), p)
    for item, p in fishing.items():
        raw[item].append(("f", 0, p))

    # a mob row: name, faction, entrance or spawn position, levels, dungeon name
    mob_rows = {}

    def mob(kind, npc):
        key = -npc if kind == "o" else npc
        if key in mob_rows:
            return mob_rows[key]
        spawns = (ospawns if kind == "o" else cspawns).get(npc, [])
        by_map = collections.Counter(m for m, _, _ in spawns)
        m = by_map.most_common(1)[0][0] if by_map else None
        pts = [(x, y) for mm, x, y in spawns if mm == m]
        x, y = medoid(pts) if pts else (None, None)
        if kind == "o":
            name, fac, lo, hi = objects[npc]["name"], None, 0, 0
        else:
            c = ct[npc]
            name, fac, lo, hi = c["Name"], fac_of.npc(npc), c["MinLevel"] or 0, c["MaxLevel"] or c["MinLevel"] or 0
        row = {"name": name, "fac": fac, "lo": lo, "hi": hi, "map": m, "ui": None, "continent": None, "wx": None, "wy": None, "dungeon": None}
        if m in CONTINENTS:
            row["continent"], row["wx"], row["wy"] = m, x, y
        elif m is not None:
            row["dungeon"] = INSTANCES.get(m) or (inst[m][0] if m in inst else "a dungeon")
            if m in inst:
                row["ui"], row["ux"], row["uy"] = inst[m][1], inst[m][2], inst[m][3]
        mob_rows[key] = row
        return row

    out_items = {}
    for item, srcs in raw.items():
        # merge by what the player sees: the same name (a mob with several level variants) counts once, the best chance wins
        merged = {}  # key -> [kind, id, chance, mob row, lowest level, highest level]
        for kind, npc, p in srcs:
            if kind in "cpo":
                m = mob(kind, npc)
                if kind in "cp" and m["map"] in PVP_MAPS:
                    continue
                key, label = (kind, m["name"]), [kind, npc, p, m, m["lo"], m["hi"]]
            elif kind == "i":
                key, label = (kind, npc), [kind, npc, p, None, 0, 0]
            else:
                key, label = (kind, 0), [kind, 0, p, None, 0, 0]
            old = merged.get(key)
            if old is None or p > old[2]:
                if old is not None:
                    label[4], label[5] = min(label[4], old[4]), max(label[5], old[5])
                merged[key] = label
            else:
                old[4], old[5] = min(old[4], label[4]), max(old[5], label[5])
        lst = [v for v in merged.values() if round(v[2] * 10000) >= MIN_CHANCE]
        if not lst:
            continue
        lst.sort(key=lambda v: (-v[2], v[0], v[1]))
        mobs = [v for v in lst if v[0] in "cpo"]
        n = len(mobs)
        cls = "w" if (n >= WORLD_MIN_MOBS and mobs[0][2] < WORLD_TOP1) else "d"
        lvl = [(v[4], v[2]) for v in mobs if v[0] == "c" and v[5]]
        lvh = [(v[5], v[2]) for v in mobs if v[0] == "c" and v[5]]
        lo = weighted_percentile(lvl, 0.10) if lvl else 0
        hi = weighted_percentile(lvh, 0.90) if lvh else 0

        def side(s):  # the best KEEP sources a player of that faction can use, the tail under TAIL of the best one left out
            mine = [v for v in lst if v[3] is None or v[3]["fac"] in (None, s)]
            return [v for v in mine[:KEEP] if v[2] >= TAIL * mine[0][2]]
        keep = {} if cls == "w" else {id(v): v for v in side("A") + side("H")}
        kept = sorted(keep.values(), key=lambda v: (-v[2], v[0], v[1]))
        out_items[item] = (cls, n, lo, hi, kept)

    used = set()
    for cls, n, lo, hi, kept in out_items.values():
        for kind, npc, p, m, *_ in kept:
            if kind in "cpo":
                used.add((kind, npc))

    stats = collections.Counter()
    for item, (cls, n, lo, hi, kept) in out_items.items():
        stats[cls] += 1
        stats["top_" + (kept[0][0] if kept else "world")] += 1
    print("%d items with a source (%d named drops, %d world drops); best source kind: %s" % (
        len(out_items), stats["d"], stats["w"], ", ".join("%s %d" % (k[4:], v) for k, v in sorted(stats.items()) if k.startswith("top_"))))
    print("%d of %d bundled recipe items have one" % (len(set(out_items) & wanted), len(wanted)))

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("-- Generated by tools/make_drop_data.py. Don't edit: rebuild instead.\n")
        f.write(f"-- Sources: cMaNGOS classic-db (loot tables, spawn positions), TylesserData {tdate} (MIT: factions, dungeon entrances).\n")
        f.write("-- items[itemID] = { class (d named drop, w world drop), n mobs, levelLo, levelHi, { { kind, id, chance } } }; chance in hundredths of a percent\n")
        f.write("--   kind c creature (mobs[id]), o object (mobs[-id]), p pickpocket (mobs[id]), i container item (id = itemID), f fishing\n")
        f.write("-- mobs[id] = { name, faction (A, H, nil), uiMapID, x%, y% (dungeon entrance), continent, worldX, worldY (open world spawn), minLevel, maxLevel, dungeon name or nil }\n")
        f.write("local _, ns = ...\n")
        f.write("ns.dropDB = { built = %s, items = {}, mobs = {} }\n" % lua_str(tdate))
        f.write("local D, M = ns.dropDB.items, ns.dropDB.mobs\n")
        for kind, npc in sorted(used, key=lambda k: (k[0] == "o", k[1])):
            key = -npc if kind == "o" else npc
            m = mob_rows[key]
            fac = {"A": '"A"', "H": '"H"'}.get(m["fac"], "nil")
            if m["ui"] is not None:
                pos = "%d,%.1f,%.1f,nil,nil,nil" % (m["ui"], m["ux"], m["uy"])
            elif m["continent"] is not None:
                pos = "nil,nil,nil,%d,%.1f,%.1f" % (m["continent"], m["wx"], m["wy"])
            else:
                pos = "nil,nil,nil,nil,nil,nil"
            f.write("M[%d]={%s,%s,%s,%d,%d,%s}\n" % (key, lua_str(m["name"]), fac, pos, m["lo"], m["hi"], lua_str(m["dungeon"]) if m["dungeon"] else "nil"))
        for item in sorted(out_items):
            cls, n, lo, hi, kept = out_items[item]
            srcs = []
            for kind, npc, p, m, *_ in kept:
                srcs.append("{%s,%s,%d}" % (lua_str(kind), npc if kind != "f" else "nil", max(MIN_CHANCE, round(p * 10000))))
            f.write("D[%d]={%s,%d,%d,%d,{%s}}\n" % (item, lua_str(cls), n, lo, hi, ",".join(srcs)))
    print("wrote %s: %d mobs/objects" % (out_path, len(used)))


if __name__ == "__main__":
    main(*sys.argv[1:5])
