"""Builds Data/Gathering.lua for CraftRank: the herbs and ores that can be gathered, the skill each node needs and where the nodes are.

Source: cMaNGOS classic-db (GPL v3): gameobject_template, gameobject_loot_template (and reference_loot_template), gameobject and
item_template. Nothing from TylesserData is needed.

  * A node is a chest-type game object (type 3) whose loot gives a herb (item class 7, subclass 9) or an ore (class 7, name ends with
    " Ore", only the veins and deposits) with a chance of at least 90% (the same loot rules as make_drop_data.py, references resolved).
    Treasure chests that only sometimes hold a herb are no nodes.
  * The skill a node needs is in Lock.dbc, which the classic data does not have, so it is a table here (HERB_SKILL, ORE_SKILL: the
    values the client shows, as on every classic database). It is checked against the data: every node that shares a lock ID shares its
    skill, and every node found must be in the table (the run stops otherwise). Swiftthistle is only picked up next to other herbs and
    has no node. Nodes only inside dungeons (Dark Iron Deposit, Zul'Gurub Dreamfoil nodes count with their open-world twins) have no
    continent spawn and are left out.
  * Where: every spawn point (table gameobject) on the two continents (map 0 and 1), grouped into at most MAX_SPOTS hotspots of radius
    SPOT_RADIUS yards (greedy: the densest circle first). The addon turns each hotspot into a zone with the client's map functions and
    adds the counts per zone, so zone names are the client's own (localized) and faction free. A spawn point is not a live node (the
    server rotates pools), so the counts say where a herb is common, not how many stand there at once.

What it writes (ns.gatherDB, loaded by Gathering.lua):
  built = date, lines = { [skillLine] = "English name" }
  nodes[skillLine] = { { itemID, skill, spawnPoints, { continent, worldX, worldY, count, ... } }, ... }
      sorted by skill; the hotspots are sorted by count; worldX / worldY are classic world coordinates (the ones Data/Drops.lua uses).

Usage: python3 make_gather_data.py <ClassicDB_*.sql.gz> <output Gathering.lua>
"""
import collections, datetime, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_vendor_data as base
import make_drop_data as drops

WANT = {"gameobject_template", "gameobject", "gameobject_loot_template", "reference_loot_template", "item_template"}
HERBALISM, MINING = 182, 186
CONTINENTS = (0, 1)
SPOT_RADIUS = 800.0   # yards: a zone is 2000 to 4000 yards wide
MAX_SPOTS = 8
MIN_SPOT_SHARE = 0.03  # a hotspot with less than 3% of the spawn points is dropped (and at least 2 points)

# Skill needed to pick the node (Lock.dbc, as the client shows it). Keyed by the item the node gives.
HERB_SKILL = {
    "Peacebloom": 1, "Silverleaf": 1, "Earthroot": 15, "Mageroyal": 50, "Briarthorn": 70, "Stranglekelp": 85, "Bruiseweed": 100,
    "Wild Steelbloom": 115, "Grave Moss": 120, "Kingsblood": 125, "Liferoot": 150, "Fadeleaf": 160, "Goldthorn": 170,
    "Khadgar's Whisker": 185, "Wintersbite": 195, "Firebloom": 205, "Purple Lotus": 210, "Arthas' Tears": 220, "Sungrass": 230,
    "Blindweed": 235, "Ghost Mushroom": 245, "Gromsblood": 250, "Golden Sansam": 260, "Dreamfoil": 270,
    "Mountain Silversage": 280, "Plaguebloom": 285, "Icecap": 290, "Black Lotus": 300,
}
# Keyed by the node name (Small and Rich Thorium Veins both give Thorium Ore; the lower skill is kept for the ore).
ORE_SKILL = {
    "Copper Vein": 1, "Tin Vein": 65, "Incendicite Mineral Vein": 65, "Silver Vein": 75, "Lesser Bloodstone Deposit": 75,
    "Iron Deposit": 125, "Indurium Mineral Vein": 150, "Gold Vein": 155, "Mithril Deposit": 175, "Truesilver Deposit": 230,
    "Dark Iron Deposit": 230, "Small Thorium Vein": 245, "Rich Thorium Vein": 275, "Hakkari Thorium Vein": 275,
    "Ooze Covered Silver Vein": 75, "Ooze Covered Gold Vein": 155, "Ooze Covered Iron Deposit": 125,
    "Ooze Covered Mithril Deposit": 175, "Ooze Covered Truesilver Deposit": 230, "Ooze Covered Thorium Vein": 245,
    "Ooze Covered Rich Thorium Vein": 275,
}


def lua_str(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def hotspots(points):
    """Greedy circles of SPOT_RADIUS: [(continent, x, y, count)], densest first; (x, y) is the spawn point nearest to the circle's centre."""
    out = []
    total = len(points)
    for cont in CONTINENTS:
        pts = [(x, y) for c, x, y in points if c == cont]
        # the dense end first: for each point, how many points lie within the radius (O(n^2), n is under 2000)
        while pts:
            best, best_n = None, 0
            for p in pts[::max(1, len(pts) // 400)]:
                n = sum(1 for q in pts if (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 <= SPOT_RADIUS ** 2)
                if n > best_n:
                    best, best_n = p, n
            inside = [q for q in pts if (best[0] - q[0]) ** 2 + (best[1] - q[1]) ** 2 <= SPOT_RADIUS ** 2]
            cx = sum(q[0] for q in inside) / len(inside)
            cy = sum(q[1] for q in inside) / len(inside)
            pin = min(inside, key=lambda q: (q[0] - cx) ** 2 + (q[1] - cy) ** 2)
            out.append((cont, pin[0], pin[1], len(inside)))
            gone = set(inside)
            pts = [q for q in pts if q not in gone]
            if len(out) > 400:
                break
    out.sort(key=lambda s: -s[3])
    keep = [s for s in out if s[3] >= max(2, MIN_SPOT_SHARE * total)][:MAX_SPOTS]
    return keep or out[:1]


def main(classic_path, out_path):
    rows = base.load_classic(classic_path, WANT)
    for name in ("creature_loot_template", "pickpocketing_loot_template", "item_loot_template", "fishing_loot_template"):
        rows.setdefault(name, [])
    loot = drops.Loot(rows)
    items = {r["entry"]: r for r in rows["item_template"]}
    spawns = collections.defaultdict(list)
    for r in rows["gameobject"]:
        if r["map"] in CONTINENTS:
            spawns[r["id"]].append((r["map"], round(r["position_x"], 1), round(r["position_y"], 1)))

    found = {HERBALISM: collections.defaultdict(lambda: {"skill": 0, "points": [], "locks": set(), "nodes": []}),
             MINING: collections.defaultdict(lambda: {"skill": 0, "points": [], "locks": set(), "nodes": []})}
    unknown = []
    for o in rows["gameobject_template"]:
        if o["type"] != 3 or not o["data1"]:
            continue
        table = loot.table("gameobject_loot_template", o["data1"])
        herb = [(p, i) for i, p in table.items() if i in items and items[i]["class"] == 7 and items[i]["subclass"] == 9 and p >= 0.9]
        ore = [(p, i) for i, p in table.items() if i in items and items[i]["class"] == 7 and items[i]["name"].endswith(" Ore")
               and ("Vein" in o["name"] or "Deposit" in o["name"]) and p >= 0.9]
        if herb:
            p, item = max(herb)
            line, skill = HERBALISM, HERB_SKILL.get(items[item]["name"])
        elif ore:
            p, item = max(ore)
            line, skill = MINING, ORE_SKILL.get(o["name"])
        else:
            continue
        if skill is None:
            unknown.append((o["entry"], o["name"], items[item]["name"]))
            continue
        e = found[line][item]
        e["skill"] = skill if not e["skill"] else min(e["skill"], skill)
        e["points"] += spawns.get(o["entry"], [])
        e["locks"].add((o["data0"], skill))
        e["nodes"].append(o["name"])
    if unknown:
        sys.exit("nodes without a skill in the table: %s" % unknown)

    # check: nodes sharing a lock ID share the skill (Mining: by node, not item)
    by_lock = collections.defaultdict(set)
    for line in found:
        for item, e in found[line].items():
            for lock, skill in e["locks"]:
                by_lock[(line, lock)].add(skill)
    bad = {k: v for k, v in by_lock.items() if len(v) > 1}
    assert not bad, bad

    out = ["-- Generated by tools/make_gather_data.py. Don't edit: rebuild instead.",
           "-- Source: cMaNGOS classic-db (gameobject_template, gameobject_loot_template, gameobject spawns, item_template).",
           "-- nodes[skillLine] = { { itemID, skill needed to pick it, spawn points, { continent, worldX, worldY, count, ... } (hotspots, densest first) }, ... }",
           "-- The skill needs are the client's Lock values (a table in the generator, checked against the lock IDs of the nodes); the spawn points are the places a node can stand, not live nodes.",
           "local _, ns = ...",
           "ns.gatherDB = { built = %s, lines = { [%d] = \"Herbalism\", [%d] = \"Mining\" }, nodes = {} }" % (
               lua_str(datetime.date.today().isoformat()), HERBALISM, MINING)]
    summary = {}
    for line in (HERBALISM, MINING):
        out.append("ns.gatherDB.nodes[%d] = {" % line)
        count = 0
        for item, e in sorted(found[line].items(), key=lambda kv: (kv[1]["skill"], kv[0])):
            pts = list(dict.fromkeys(e["points"]))
            if not pts:
                continue  # no spawn on the continents (dungeon only)
            spots = hotspots(pts)
            flat = ",".join("%d,%.0f,%.0f,%d" % s for s in spots)
            out.append("{%d,%d,%d,{%s}}," % (item, e["skill"], len(pts), flat))
            count += 1
            summary[items[item]["name"]] = (e["skill"], len(pts), len(spots), sorted(set(e["nodes"]))[:3])
        out.append("}")
        print("skill line", line, count, "items")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    for name, v in sorted(summary.items(), key=lambda kv: kv[1][0]):
        print("  %-22s skill %3d  %5d spawn points  %d hotspots  %s" % ((name,) + v))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:3])
