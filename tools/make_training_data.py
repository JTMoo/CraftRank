"""Builds Data/Training.lua for CraftRank: how to learn the next profession rank and quest recipes, with NPC positions and factions.

Sources (same as the other generators):
  1. cMaNGOS classic-db: npc_trainer / npc_trainer_template (who teaches what, at what level, skill and price),
     creature_template + creature (positions, faction templates), npc_vendor (book sellers), item_template (books),
     quest_template + creature_questrelation (quest rewards and who starts the quest), spell_template (names, and the
     "learn" spells that a trainer or a book casts to give the rank or the craft).
  2. TylesserData (MIT) for positions Forever players saw and for the Forever faction of an NPC (see factions.py).

What it writes (ns.trainDB):
  ranks[skillLine][rank]  rank 2 Journeyman, 3 Expert, 4 Artisan (Apprentice is learned with the profession):
      { spell, skill (needed to learn it), level (character level), cost (copper), trainers = { npcID }, books = { { item, price, npcs = { npcID } } },
        quests = { questID } }
  quests[questID]  = { title, level, fac ("A" / "H" / nil), { npcID that start the quest (the first quest of its chain) }, "first quest title" or nil }
  recipeQuest[craftSpellID] = { questID, ... }   crafts that a quest teaches (reward spell or recipe item)
  craft[craftSpellID] = { cost, skill, npcID, ... }  classic trainers of a craft (the craft is taught through a "learn" spell)
  npcs[npcID] = { name, fac, uiMapID, x%, y%, continent, worldX, worldY }  same fields as Data/Vendors.lua, only NPCs it lacks
  caps = { 75, 150, 225, 300 }  skill cap of Apprentice .. Artisan (Blizzard_ProfessionsBook PROFESSION_RANKS)

Usage: python3 make_training_data.py <ClassicDB_*.sql.gz> <TylesserData folder> <Data/Vendors.lua> <Data/VendorKinds.lua> <Data/Recipes.lua> <output Training.lua>
"""
import collections, os, re, sys
import lupa
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import factions
import make_vendor_data as base

PROFESSIONS = {"First Aid": 129, "Blacksmithing": 164, "Leatherworking": 165, "Alchemy": 171, "Herb Gathering": 182, "Cooking": 185,
               "Mining": 186, "Tailoring": 197, "Engineering": 202, "Enchanting": 333, "Fishing": 356, "Skinning": 393}
RANKS = {"Apprentice": 1, "Journeyman": 2, "Expert": 3, "Artisan": 4}
CAPS = [75, 150, 225, 300]
DEFAULT_SKILL = {2: 50, 3: 125, 4: 200}  # skill needed to learn Journeyman, Expert, Artisan (every trainer row says so)
WANT = {"creature_template", "creature", "npc_trainer", "npc_trainer_template", "npc_vendor", "npc_vendor_template", "item_template",
        "quest_template", "creature_questrelation", "creature_involvedrelation", "spell_template"}


def lua_str(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def read_recipes(path):
    """The craft spell IDs and the trainer NPC IDs of Data/Recipes.lua."""
    L = lupa.LuaRuntime()
    L.execute("NS = {}")
    L.execute("local src = ...; local f = assert(load(src)); f('CraftRank', NS)", open(path, encoding="utf-8").read())
    db = L.eval("NS.recipeDB")
    crafts = {int(k): v for k, v in db["all"].items()}
    items = {int(k): int(v) for k, v in db["items"].items()}
    trainers = {int(v[3]) for v in db["trainer"].values()}
    return set(crafts), items, trainers


def main(classic_path, tyl_folder, vendors_lua, kinds_lua, recipes_lua, out_path):
    rows = base.load_classic(classic_path, WANT)
    ct = {r["Entry"]: r for r in rows["creature_template"]}
    qt = {r["entry"]: r for r in rows["quest_template"]}
    spells = {r["Id"]: r for r in rows["spell_template"]}
    items = {r["entry"]: r for r in rows["item_template"]}
    spawned = {}
    for r in rows["creature"]:
        if r["id"] not in spawned and r["map"] in (0, 1):
            spawned[r["id"]] = (r["map"], r["position_x"], r["position_y"])
    tv, tn, tdate = base.load_tylesser(tyl_folder)
    links_start = collections.defaultdict(list)
    links_all = []
    for r in rows["creature_questrelation"]:
        links_start[r["quest"]].append(r["id"])
    for r in rows["creature_questrelation"] + rows["creature_involvedrelation"]:
        links_all.append((r["id"], r["quest"]))
    fac_of = factions.Factions(ct, qt, links_all, tn)
    crafts, recipe_item, recipe_trainer_npcs = read_recipes(recipes_lua)

    # rank spells and the "learn" spells that give them (a trainer or a book casts the learn spell)
    rank_spell = {}  # (line, rank) -> spell
    for sid, s in spells.items():
        name = s["SpellName"]
        if name not in PROFESSIONS:
            continue
        rk = RANKS.get(s["Rank1"] or "")
        if rk is None and name in ("Cooking", "Enchanting") and sid in (2550, 7411):
            rk = 1
        if rk is None or (s["Effect1"] not in (47, 50, 33, 95) and s["Effect2"] != 118):
            continue
        rank_spell[(PROFESSIONS[name], rk)] = sid
    learn_of = collections.defaultdict(list)  # spell -> learn spells that cast it
    for sid, s in spells.items():
        for i in (1, 2, 3):
            if s["Effect%d" % i] == 36 and s["EffectTriggerSpell%d" % i]:
                learn_of[s["EffectTriggerSpell%d" % i]].append(sid)

    # who teaches which spell: classic trainers and trainer templates
    by_template = collections.defaultdict(list)
    for npc, c in ct.items():
        if c.get("TrainerTemplateId"):
            by_template[c["TrainerTemplateId"]].append(npc)
    teaches = collections.defaultdict(list)  # spell -> [(npc, row)]
    for r in rows["npc_trainer"]:
        teaches[r["spell"]].append((r["entry"], r))
    for r in rows["npc_trainer_template"]:
        for npc in by_template.get(r["entry"], []):
            teaches[r["spell"]].append((npc, r))

    def trainers_of(spell):
        out = {}
        for ls in [spell] + learn_of.get(spell, []):
            for npc, r in teaches.get(ls, []):
                if npc in ct and npc in spawned:
                    out.setdefault(npc, r)
        return out

    # book sellers
    sells = collections.defaultdict(set)
    tmpl = collections.defaultdict(list)
    for r in rows["npc_vendor_template"]:
        tmpl[r["entry"]].append(r["item"])
    for r in rows["npc_vendor"]:
        sells[r["item"]].add(r["entry"])
    for npc, c in ct.items():
        for it in tmpl.get(c.get("VendorTemplateId") or 0, []):
            sells[it].add(npc)
    book_of = collections.defaultdict(list)  # spell -> items that teach it
    for it, r in items.items():
        if r["spellid_1"] and r["spelltrigger_1"] == 0:
            book_of[r["spellid_1"]].append(it)

    # quests that give a spell or a recipe item
    reward_items = collections.defaultdict(list)
    reward_spells = collections.defaultdict(list)
    for q in qt.values():
        for k in ("RewItemId1", "RewItemId2", "RewItemId3", "RewItemId4", "RewChoiceItemId1", "RewChoiceItemId2", "RewChoiceItemId3",
                  "RewChoiceItemId4", "RewChoiceItemId5", "RewChoiceItemId6"):
            if q[k]:
                reward_items[q[k]].append(q["entry"])
        for k in ("RewSpell", "RewSpellCast"):
            if q[k]:
                reward_spells[q[k]].append(q["entry"])

    def quests_for(spell, extra_items=()):
        found = set()
        for sp in [spell] + learn_of.get(spell, []):
            found.update(reward_spells.get(sp, []))
            for it in book_of.get(sp, []):
                found.update(reward_items.get(it, []))
        for it in extra_items:
            found.update(reward_items.get(it, []))
        return sorted(found)

    used_npcs, used_quests = set(), set()

    def first_quest(qid):
        seen = set()
        while True:
            q = qt[qid]
            prev = abs(q["PrevQuestId"] or 0)
            if not prev or prev in seen or prev not in qt:
                return qid
            seen.add(qid)
            qid = prev

    def add_quest(qid):
        used_quests.add(qid)
        root = first_quest(qid)
        used_quests.add(root)
        for n in links_start.get(root, []):
            if n in ct and n in spawned:
                used_npcs.add(n)

    ranks = {}
    for (line, rk), spell in sorted(rank_spell.items()):
        if rk < 2:
            continue
        tr = trainers_of(spell)
        facts = collections.Counter((r["reqskillvalue"], r["reqlevel"], r["spellcost"]) for r in tr.values())
        books = []
        for ls in [spell] + learn_of.get(spell, []):
            for it in book_of.get(ls, []):
                sellers = sorted(n for n in sells.get(it, ()) if n in ct and n in spawned)
                if sellers:
                    books.append((it, items[it]["BuyPrice"], sellers, items[it]["RequiredSkillRank"], items[it]["RequiredLevel"]))
        qs = quests_for(spell)
        if not (tr or books or qs):
            continue
        if facts:
            (skill, level, cost), _ = facts.most_common(1)[0]
        else:
            skill = max([b[3] for b in books] or [0])
            level = max([b[4] for b in books] or [0])
            cost = min([b[1] for b in books] or [0])
        if not skill:
            skill = DEFAULT_SKILL[rk]  # quest-only ranks: the usual requirement of the rank
        if not level and qs:
            level = min(qt[q]["MinLevel"] or 0 for q in qs)
        used_npcs.update(tr)
        for b in books:
            used_npcs.update(b[2])
        for qid in qs:
            add_quest(qid)
        ranks.setdefault(line, {})[rk] = {"spell": spell, "skill": skill, "level": level, "cost": cost, "trainers": sorted(tr),
                                           "books": books, "quests": qs}

    recipe_quest = {}
    for craft in sorted(crafts):
        qs = quests_for(craft, [recipe_item[craft]] if craft in recipe_item else [])
        if qs:
            recipe_quest[craft] = qs
            for qid in qs:
                add_quest(qid)

    craft_trainers = {}
    for craft in sorted(crafts):
        tr = trainers_of(craft)
        tr.pop(None, None)
        if tr:
            facts = collections.Counter((r["reqskillvalue"], r["spellcost"]) for r in tr.values())
            (skill, cost), _ = facts.most_common(1)[0]
            craft_trainers[craft] = (cost, skill, sorted(tr))
            used_npcs.update(tr)
    used_npcs |= {n for n in recipe_trainer_npcs}

    have = set()
    for path in (vendors_lua, kinds_lua):
        have |= {int(x) for x in re.findall(r"^N\[(\d+)\]=", open(path, encoding="utf-8").read(), re.M)}

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("-- Generated by tools/make_training_data.py. Don't edit: rebuild instead.\n")
        f.write(f"-- Sources: cMaNGOS classic-db (trainers, books, quests, positions), TylesserData {tdate} (MIT).\n")
        f.write("-- ranks[skillLine][rank] = { spell, skill, level, cost, trainers = { npcID }, books = { { item, price, npcs = { npcID } } }, quests = { questID } }; rank 2 Journeyman, 3 Expert, 4 Artisan\n")
        f.write("-- quests[questID] = { title, level, fac (A Alliance, H Horde, nil both), { npcID that start it (first quest of its chain) }, first quest title or nil }\n")
        f.write("-- recipeQuest[craftSpellID] = { questID }; craft[craftSpellID] = { cost, skill, npcID... } classic trainers of a craft\n")
        f.write("-- npcs[npcID] = { name, faction (A, H, nil neutral or unknown), uiMapID, x%, y% (seen in Forever), continent, worldX, worldY (classic spawn) }, only NPCs Vendors.lua and VendorKinds.lua lack\n")
        f.write("local _, ns = ...\n")
        f.write("ns.trainDB = { built = %s, caps = {%s}, ranks = {}, quests = {}, recipeQuest = {}, craft = {}, npcs = {} }\n" % (lua_str(tdate), ",".join(map(str, CAPS))))
        f.write("local R, Q, RQ, C, N = ns.trainDB.ranks, ns.trainDB.quests, ns.trainDB.recipeQuest, ns.trainDB.craft, ns.trainDB.npcs\n")
        for line in sorted(ranks):
            f.write("R[%d]={\n" % line)
            for rk in sorted(ranks[line]):
                e = ranks[line][rk]
                books = ",".join("{%d,%d,{%s}}" % (b[0], b[1], ",".join(map(str, b[2]))) for b in e["books"])
                f.write(" [%d]={spell=%d,skill=%d,level=%d,cost=%d,trainers={%s},books={%s},quests={%s}},\n" % (
                    rk, e["spell"], e["skill"], e["level"], e["cost"], ",".join(map(str, e["trainers"])), books, ",".join(map(str, e["quests"]))))
            f.write("}\n")
        for qid in sorted(used_quests):
            q = qt[qid]
            root = first_quest(qid)
            start = [n for n in links_start.get(root, []) if n in ct and n in spawned]
            fac = {"A": '"A"', "H": '"H"'}.get(factions.quest_side(q) or factions.quest_side(qt[root]), "nil")
            first = lua_str(qt[root]["Title"]) if root != qid else "nil"
            f.write("Q[%d]={%s,%d,%s,{%s},%s}\n" % (qid, lua_str(q["Title"]), q["QuestLevel"] or q["MinLevel"] or 0, fac,
                                                   ",".join(map(str, sorted(start))), first))
        for craft, qs in sorted(recipe_quest.items()):
            f.write("RQ[%d]={%s}\n" % (craft, ",".join(map(str, qs))))
        for craft, (cost, skill, npcs) in sorted(craft_trainers.items()):
            f.write("C[%d]={%d,%d,%s}\n" % (craft, cost, skill, ",".join(map(str, npcs))))
        missing = 0
        for npc in sorted(used_npcs):
            if npc in have:
                continue
            t = tn.get(npc, {})
            c = ct.get(npc, {})
            name = t.get("name") or c.get("Name") or "?"
            fac = {"A": '"A"', "H": '"H"'}.get(fac_of.npc(npc), "nil")
            seen = "%d,%.1f,%.1f" % (t["map"], t["x"], t["y"]) if t.get("map") else "nil,nil,nil"
            w = "%d,%.1f,%.1f" % spawned[npc] if npc in spawned else "nil,nil,nil"
            if seen == "nil,nil,nil" and w == "nil,nil,nil":
                missing += 1
            f.write("N[%d]={%s,%s,%s,%s}\n" % (npc, lua_str(name), fac, seen, w))
    print("%d professions with ranks, %d quests, %d craft quests, %d crafts with trainers, %d npcs (%d without a position)" % (
        len(ranks), len(used_quests), len(recipe_quest), len(craft_trainers), len([n for n in used_npcs if n not in have]), missing))


if __name__ == "__main__":
    main(*sys.argv[1:7])
