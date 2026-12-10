"""Builds Data/Recipes.lua for CraftRank: which item teaches which craft, and what trainers charge.

Sources:
  1. cMaNGOS classic-db (GPL v3): the recipe items (item_template class 9) and their names.
  2. TylesserData (WoW Forever player data, MIT): craft spell IDs and names (recipes.lua) and trainer
     services with costs (trainers.lua).

The classic database names a recipe item's *learning* spell, which is not the craft spell the client
uses as recipeID. Items are therefore matched to crafts by name ("Pattern: Fine Leather Boots" teaches
"Fine Leather Boots"), using the item's required skill to break ties between professions.

Skill thresholds: TylesserData's recipes carry the skill at which a craft turns yellow, green and gray
(mediumAt, easyAt, trivialAt, or a colour-by-skill table). They are written as ns.recipeDB.skill[id] = { y, g, t }
(0 = that edge unknown); the Leveling tab estimates what is missing.

Classic crafts that TylesserData lacks (0.22.1): TylesserData only knows what Forever players opened, so it has no Alchemy
at all. tools/classic_crafts.py finds every craft of the classic database (trainer rows, recipe items, a few starters) and the
ones missing here are added: spell, product, yield and reagents from spell_template, the learn skill from the trainers (an
estimate, negative: Forever may differ), the recipe items through the exact learn-spell route. Crafts that TylesserData has keep
its values (it is Forever's own data); the classic data only fills what it lacks: crafts, recipe items (exact, not by name) and
the learn skill of crafts with no exact one.

Usage: python3 make_recipe_data.py <ClassicDB_*.sql.gz> <TylesserData folder> <output Recipes.lua>
Rerun together with make_vendor_data.py when TylesserData updates.
"""
import collections, re, sys
import lupa
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_vendor_data as base
import classic_crafts

# Profession name in TylesserData -> skill line ID (what GetProfessionInfo returns as skillLine, the
# same in every language).
PROFESSION_LINE = {"Alchemy": 171, "Blacksmithing": 164, "Enchanting": 333, "Engineering": 202, "Leatherworking": 165,
                   "Mining": 186, "Tailoring": 197, "Cooking": 185, "First Aid": 129, "Fishing": 356,
                   "Skinning": 393, "Herbalism": 182, "Poisons": 40}
SKILL_PROFESSION = {165: "Leatherworking", 164: "Blacksmithing", 197: "Tailoring", 202: "Engineering",
                    333: "Enchanting", 185: "Cooking", 129: "First Aid", 171: "Alchemy", 186: "Mining",
                    40: "Poisons", 356: "Fishing", 393: "Skinning"}


def load_tylesser_recipes(folder):
    L = lupa.LuaRuntime()
    ns = L.eval("{data={}}")
    run = L.eval('function(src, ns) local f = assert(load(src)); f("TylesserData", ns) end')
    for name in ("built", "npcs", "recipes", "trainers"):
        run(open(f"{folder}/Data/{name}.lua", encoding="utf-8").read(), ns)
    def lowest_optimal(colors):
        """Lowest skill at which the recipe was seen as orange: close to the skill needed to learn it."""
        if colors is None:
            return 0
        keys = sorted(colors.keys())
        return keys[0] if keys and colors[keys[0]] == "optimal" else 0
    def color_edges(v):
        """(yellow, green, gray) skill thresholds: the explicit mediumAt / easyAt / trivialAt where TylesserData has
        them, else the skill at which the observed colour changed (only when the previous skill was seen in the
        colour before, so a gap in the observations never counts as an edge). 0 = unknown."""
        edges = [v["mediumAt"], v["easyAt"], v["trivialAt"]]
        colors = v["colors"]
        if colors is not None:
            seen = {k: colors[k] for k in colors.keys()}
            before = {"medium": ("optimal",), "easy": ("medium", "optimal"), "trivial": ("easy", "medium", "optimal")}
            for i, col in enumerate(("medium", "easy", "trivial")):
                if edges[i]:
                    continue
                for k in sorted(seen):
                    if seen[k] == col and seen.get(k - 1) in before[col]:
                        edges[i] = k
                        break
        edges = [int(e) if e else 0 for e in edges]
        known = [e for e in edges if e]
        if known != sorted(set(known)):  # not strictly rising: do not trust any of it
            return (0, 0, 0)
        return tuple(edges)

    recipes = {}
    for k, v in ns.data.recipes.items():
        reagents = []
        for r in (v["reagents"] or {}).values():
            reagents.append((r["item"], r["count"]))
        recipes[k] = {"name": v["name"], "profession": v["profession"], "product": v["product"] or 0,
                      "min": v["makesMin"] or 1, "max": v["makesMax"] or 1, "reagents": reagents,
                      "orange": lowest_optimal(v["colors"]), "edges": color_edges(v)}
    names = {k: v["name"] for k, v in ns.data.npcs.items()}
    trainer = {}  # spellID -> (cost, skillRank, npcID, npc name), cheapest trainer
    for npc, t in ns.data.trainers.items():
        for sid, s in dict(t["services"].items()).items():
            if sid not in recipes or not s["cost"]:
                continue
            cur = trainer.get(sid)
            if not cur or s["cost"] < cur[0]:
                trainer[sid] = (s["cost"], s["skillRank"] or 0, npc, (names.get(npc) or "?"))
    return recipes, trainer, ns.data.built["date"]


def learn_skill(sid, recipe, trainer, items_skill):
    """Skill needed to learn a craft: positive when exact (a trainer Forever players saw, or the recipe item), negative when
    estimated (the classic trainers' skill, else the lowest skill the recipe was seen orange at), 0 when unknown."""
    if sid in trainer and trainer[sid][1] > 0:
        return trainer[sid][1]
    if items_skill.get(sid, 0) > 0:
        return items_skill[sid]
    if recipe.get("classic_skill"):
        return -recipe["classic_skill"]
    return -recipe["orange"] if recipe["orange"] else 0


def lua_str(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def main(classic_path, tyl_folder, out_path):
    rows = base.load_classic(classic_path, {"item_template", "spell_template", "npc_trainer", "npc_trainer_template"})
    items = [r for r in rows["item_template"] if r["class"] == 9]
    recipes, trainer, date = load_tylesser_recipes(tyl_folder)
    # classic crafts: the learn skill of the ones TylesserData has, and the ones it lacks (Alchemy)
    classic = classic_crafts.find_crafts(rows)
    added = collections.Counter()
    for sid, c in classic.items():
        if sid in recipes:
            recipes[sid]["classic_skill"] = classic_crafts.most_common(c["skills"]) or classic_crafts.most_common(c["recipe_skills"])
            continue
        if c["enchant"]:
            continue  # no item and the addon cannot price them: not worth the bytes until a view uses them
        recipes[sid] = {"name": c["name"], "profession": classic_crafts.LINES[c["line"]], "product": c["product"], "min": c["min"],
                        "max": c["max"], "reagents": c["reagents"], "orange": 0, "edges": (0, 0, 0),
                        "classic_skill": classic_crafts.most_common(c["skills"]) or classic_crafts.most_common(c["recipe_skills"]),
                        "classic": True}
        added[classic_crafts.LINES[c["line"]]] += 1
    print("crafts added from classic-db:", dict(added))
    by_name = collections.defaultdict(list)
    for sid, r in recipes.items():
        by_name[r["name"].lower()].append(sid)

    teaches = collections.defaultdict(list)   # spellID -> [itemID]
    loose = collections.defaultdict(list)     # lowercase craft name -> [itemID] for crafts Forever data lacks
    exact_items = set()
    for sid, c in classic.items():
        if sid in recipes and c["items"]:
            teaches[sid] = list(c["items"])  # the exact route: item -> learn spell -> craft spell
            exact_items.update(c["items"])
    for it in sorted(items, key=lambda r: r["entry"]):
        if ":" not in it["name"] or it["entry"] in exact_items:
            continue
        craft = it["name"].split(":", 1)[1].strip().lower()
        cands = by_name.get(craft, [])
        if len(cands) > 1:
            prof = SKILL_PROFESSION.get(it["RequiredSkill"])
            cands = [c for c in cands if recipes[c]["profession"] == prof]
        if len(cands) == 1:
            teaches[cands[0]].append(it["entry"])
        elif not cands and not by_name.get(craft):
            loose[craft].append(it["entry"])

    items_skill = {sid: next(it["RequiredSkillRank"] for it in items if it["entry"] == ids[0])
                   for sid, ids in teaches.items()}
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("-- Generated by tools/make_recipe_data.py. Don't edit: rebuild instead.\n")
        f.write(f"-- Sources: cMaNGOS classic-db (recipe items, GPL v3), TylesserData {date} (craft spell IDs, trainer costs, MIT).\n")
        f.write("-- items[spellID] = recipe item ID (the item that teaches the craft; spellID is what the client calls recipeID)\n")
        f.write("-- names[lowercase craft name] = recipe item ID, for crafts without a known spell ID (English names only)\n")
        f.write("-- trainer[spellID] = { copper cost, skill needed, npcID, npc name } (cheapest trainer seen in WoW Forever)\n")
        f.write("-- skill[spellID] = { yellow, green, gray }: the skill at which the craft turns yellow, green and gray (0 = not known, the addon estimates it; orange starts at the learn skill)\n")
        f.write("local _, ns = ...\nns.recipeDB = { built = %s, items = {}, names = {}, trainer = {}, all = {}, lines = {}, skill = {} }\n" % lua_str(date))
        f.write("local I, M, T, A, S = ns.recipeDB.items, ns.recipeDB.names, ns.recipeDB.trainer, ns.recipeDB.all, ns.recipeDB.skill\n")
        for sid in sorted(teaches):
            f.write("I[%d]=%d\n" % (sid, teaches[sid][0]))
        for name in sorted(loose):
            if len(loose[name]) == 1:
                f.write("M[%s]=%d\n" % (lua_str(name), loose[name][0]))
        f.write("-- lines[skillLineID] = English profession name\n")
        for name, line in sorted(PROFESSION_LINE.items(), key=lambda x: x[1]):
            if any(r["profession"] == name for r in recipes.values()):
                f.write("ns.recipeDB.lines[%d]=%s\n" % (line, lua_str(name)))
        f.write("-- all[recipeID] = { skillLineID, product item (0 = none), makesMin, makesMax, skill needed to learn (negative = estimate, 0 = unknown), English name, { reagent item, count, ... } }\n")
        for sid in sorted(recipes):
            r = recipes[sid]
            line = PROFESSION_LINE.get(r["profession"])
            if not line:
                continue
            flat = ",".join("%d,%d" % (i, c) for i, c in r["reagents"])
            f.write("A[%d]={%d,%d,%d,%d,%d,%s,{%s}}\n" % (sid, line, r["product"], r["min"], r["max"],
                    learn_skill(sid, r, trainer, items_skill), lua_str(r["name"]), flat))
        for sid in sorted(recipes):
            r = recipes[sid]
            if PROFESSION_LINE.get(r["profession"]) and any(r["edges"]):
                f.write("S[%d]={%d,%d,%d}\n" % ((sid,) + r["edges"]))
        for sid in sorted(trainer):
            c, rank, npc, nm = trainer[sid]
            f.write("T[%d]={%d,%d,%d,%s}\n" % (sid, c, rank, npc, lua_str(nm)))
    unique_loose = sum(1 for v in loose.values() if len(v) == 1)
    counts = collections.Counter()
    for sid, r in recipes.items():
        v = learn_skill(sid, r, trainer, items_skill)
        counts["exact" if v > 0 else "estimate" if v < 0 else "unknown"] += 1
    print(f"{len(recipes)} bundled recipes, learn skill: {dict(counts)}")
    cov = collections.Counter()
    for r in recipes.values():
        if PROFESSION_LINE.get(r["profession"]):
            n = sum(1 for e in r["edges"] if e)
            cov["all three thresholds" if n == 3 else "some thresholds" if n else "none (estimated by the addon)"] += 1
    print(f"skill colour thresholds: {dict(cov)}")
    print(f"{len(items)} recipe items: {len(teaches)} crafts matched to an item by spell ID, "
          f"{unique_loose} more by name only, {len(trainer)} trainer costs")


if __name__ == "__main__":
    main(*sys.argv[1:4])
