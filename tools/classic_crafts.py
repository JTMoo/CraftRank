"""Finds the profession crafts in the cMaNGOS classic-db (GPL v3), for make_recipe_data.py.

The classic data has no skill line table (SkillLineAbility), so a craft spell is tied to its profession through the
people and items that teach it:

  * trainers: npc_trainer / npc_trainer_template rows with reqskill = the profession. The spell of the row is a
    "learn" spell (Effect 36) whose EffectTriggerSpell is the craft;
  * recipe items: item_template class 9 (Recipe), subclass = profession (or RequiredSkill), whose use spell is such a learn
    spell (the exact route, no name matching);
  * the starter crafts that the apprentice rank gives away (STARTERS: no trainer and no item teach them).

A craft is a spell with the trade spell attribute (0x20) whose first effect creates an item (Effect 24) or enchants (53 permanent,
54 temporary: no item, product 0). Spells that only test data ("Test ...", "zzOLD ...", "Deprecated ...") are left out.

Result per craft spell: dict(spell, name, line, product, min, max, reagents [(item, count)], skills [reqskillvalue of the
trainers], costs [spellcost], items [recipe item ids], recipe_skill (RequiredSkillRank of the first recipe item), enchant (bool)).
"""
import collections

LINES = {171: "Alchemy", 164: "Blacksmithing", 333: "Enchanting", 202: "Engineering", 165: "Leatherworking", 197: "Tailoring",
         185: "Cooking", 129: "First Aid", 186: "Mining", 40: "Poisons", 356: "Fishing"}
# item_template.subclass of a recipe item -> profession skill line
SUBCLASS_LINE = {1: 165, 2: 197, 3: 202, 4: 164, 5: 185, 6: 171, 7: 129, 8: 333, 9: 356}
TRADE_SPELL = 0x20
CREATE_ITEM, LEARN_SPELL, ENCHANT_PERMANENT, ENCHANT_TEMPORARY = 24, 36, 53, 54

# Crafts that nothing teaches in the classic data. The Apprentice rank spell gives them away on the first day (Alchemy
# 2259 Apprentice: Minor Healing Potion, Elixir of Lion's Strength, Elixir of Minor Defense, checked: their spells have no
# trainer row, no recipe item and no quest); learn skill 1. spell -> (line, learn skill, why)
STARTERS = {
    2330: (171, 1, "Alchemy starter recipe"),
    2329: (171, 1, "Alchemy starter recipe"),
    7183: (171, 1, "Alchemy starter recipe"),
}
# Taught by a quest reward (RewSpell / RewSpellCast) and by nothing else in the data: spell -> (line, why)
QUEST_TAUGHT = {
    11452: (171, "Restorative Potion: quest Badlands Reagent Run II (2203), reward spell"),
    11447: (171, "Elixir of Water Walking: its learn spell (11482) has no trainer, item or quest in the data"),
}
# Spells that look like crafts but are not wanted: spell -> reason
SKIP = {
    17527: "Mighty Rage Potion: the old duplicate of 17552 (recipe item 13476 teaches 17552)",
    8296: "Mass Smelt Copper OLD",
    21160: "Eye of Sulfuras (quest item)",
    11923: "Repair the Blade of Heroes",
    22430: "Refined Scale of Onyxia (a quest reward, no recipe)",
    19566: "Salt Shaker (the item is the craft: Data/Cooldowns.lua)",
    21935: "SnowMaster 9000",
    24266: "Gurubashi Mojo Madness (event reward)",
}
UNWANTED_NAMES = ("Test ", "zzOLD", "Deprecated", "DIRGE TEST", "Copy of ", "Unused")
UNWANTED_PARTS = ("(NYI)", "UNUSED", "(OLD)")  # "Elixir of Tongues (NYI)": not implemented in the game


def unwanted(name):
    return name.startswith(UNWANTED_NAMES) or any(p in name for p in UNWANTED_PARTS)


def reagents(s):
    out = []
    for i in range(1, 9):
        if s[f"Reagent{i}"] and s[f"ReagentCount{i}"] > 0:
            out.append((s[f"Reagent{i}"], s[f"ReagentCount{i}"]))
    return out


def yield_range(s):
    """(min, max) items one cast makes: base points + dice (value = base + 1 .. base + sides for one die)."""
    base = s["EffectBasePoints1"]
    dice = max(1, s["EffectBaseDice1"] or 1)
    sides = s["EffectDieSides1"] or 0
    lo = base + dice
    hi = base + dice * max(1, sides) if sides > 1 else base + dice
    return max(1, lo), max(1, hi)


def learn_targets(s):
    return [s[f"EffectTriggerSpell{k}"] for k in (1, 2, 3) if s[f"Effect{k}"] == LEARN_SPELL and s[f"EffectTriggerSpell{k}"]]


def find_crafts(rows):
    spells = {s["Id"]: s for s in rows["spell_template"]}
    items = {i["entry"]: i for i in rows["item_template"]}
    src = collections.defaultdict(lambda: collections.defaultdict(lambda: {"skills": [], "costs": [], "items": [], "how": set()}))

    for r in rows["npc_trainer"] + rows["npc_trainer_template"]:
        line = r["reqskill"]
        if line not in LINES:
            continue
        s = spells.get(r["spell"])
        if not s:
            continue
        for craft in learn_targets(s) or [r["spell"]]:
            d = src[craft][line]
            d["skills"].append(r["reqskillvalue"])
            d["costs"].append(r["spellcost"])
            d["how"].add("trainer")
    for it in items.values():
        if it["class"] != 9:
            continue
        line = it["RequiredSkill"] if it["RequiredSkill"] in LINES else SUBCLASS_LINE.get(it["subclass"])
        if line not in LINES:
            continue
        for n in range(1, 6):
            s = spells.get(it[f"spellid_{n}"])
            if s and it[f"spelltrigger_{n}"] == 0:
                for craft in learn_targets(s):
                    d = src[craft][line]
                    d["items"].append(it["entry"])
                    d["how"].add("item")
                    if it["RequiredSkillRank"]:
                        d.setdefault("recipe_skills", []).append(it["RequiredSkillRank"])
    for spell, (line, skill, why) in STARTERS.items():
        d = src[spell][line]
        d["skills"].append(skill)
        d["how"].add("starter")
    for spell, (line, why) in QUEST_TAUGHT.items():
        src[spell][line]["how"].add("quest")

    crafts = {}
    for spell, per_line in src.items():
        s = spells.get(spell)
        if not s or spell in SKIP or not (s["Attributes"] & TRADE_SPELL):
            continue
        if unwanted(s["SpellName"]):
            continue
        enchant = s["Effect1"] in (ENCHANT_PERMANENT, ENCHANT_TEMPORARY)
        if not enchant and not (s["Effect1"] == CREATE_ITEM and s["EffectItemType1"]):
            continue
        product = 0 if enchant else s["EffectItemType1"]
        if product and (product not in items or unwanted(items[product]["name"])):
            continue
        # a craft taught by two professions (never in the data): the one with a trainer wins
        line = sorted(per_line, key=lambda l: (-len(per_line[l]["skills"]), l))[0]
        d = per_line[line]
        lo, hi = yield_range(s) if product else (0, 0)
        crafts[spell] = dict(spell=spell, name=s["SpellName"], line=line, product=product, min=lo, max=hi,
                             reagents=reagents(s), skills=d["skills"], costs=d["costs"], items=sorted(set(d["items"])),
                             recipe_skills=d.get("recipe_skills", []), enchant=enchant, how=sorted(d["how"]))
    return crafts


def most_common(values):
    values = [v for v in values if v]
    return collections.Counter(values).most_common(1)[0][0] if values else 0
