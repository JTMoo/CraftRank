"""Builds Data/Cooldowns.lua for CraftRank: the classic profession cooldowns that earn money (Transmutes, Mooncloth,
the Salt Shaker).

Source: cMaNGOS classic-db (GPL v3), tables spell_template and item_template. Nothing from TylesserData is needed.

What counts as a profession cooldown (the rules below find every one in the classic data; the skipped ones are listed
with the reason in SKIPPED):
  * a craft spell (trade spell flag, Attributes & 0x20, effect "create item") whose RecoveryTime or
    CategoryRecoveryTime is at least MIN_SECONDS (one day, so a "cooldown you wait for", not a 10 minute delay), or
  * an item with an on-use spell that creates an item, has such a cooldown and requires a profession skill
    (the Salt Shaker: Leatherworking 250, Deeprock Salt into Refined Deeprock Salt, 3 days).
Spells with a Category cooldown share one timer: every Transmute (category 310) is one group, using one locks all the
others for the length of the one used. A spell with only its own RecoveryTime (Mooncloth) is a group of one.

What it writes (ns.cooldownDB, loaded by Cooldowns.lua):
  built = date
  groups[id] = { "English name", skillLine }
  entries[spellID] = { group, skillLine, skill, seconds, toolItem (0 = none), outItem, outCount, "English name",
                       { inputItem, count, ... }, recipeItem (0 = none), "spell focus" (nil = none) }
    skill = the skill that learns the recipe (the recipe item's RequiredSkillRank) or that uses the tool item
    toolItem = the item whose on-use spell is the craft (the Salt Shaker); the entry's key is then the item's spell
    recipeItem = the item that teaches the craft (Recipe: Transmute Arcanite)
    "spell focus" = a game object the spell needs near you (Mooncloth: Moonwell)

Usage: python3 make_cooldown_data.py <ClassicDB_*.sql.gz> <output Cooldowns.lua>
Rerun after Recipes (the Drops generator reads the recipe items from this file as well).
"""
import datetime, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_vendor_data as base

WANT = {"spell_template", "item_template", "gameobject_template"}

MIN_SECONDS = 20 * 3600  # a daily cooldown is 24 h; anything under 20 h is a delay, not something to plan a day around
TRADE_SPELL = 0x20       # SPELL_ATTR_TRADESPELL
EFFECT_CREATE_ITEM = 24
EFFECT_LEARN_SPELL = 36
PROFESSION_LINES = {171: "Alchemy", 164: "Blacksmithing", 333: "Enchanting", 202: "Engineering", 165: "Leatherworking",
                    197: "Tailoring", 185: "Cooking", 129: "First Aid", 186: "Mining", 40: "Poisons"}
# The profession of each craft spell. The classic data has no skill line table (SkillLineAbility), so a craft's profession is
# the profession of the item that teaches it (the recipe item's RequiredSkill) or of the tool item; this table only decides
# between the two for a spell without either.
SPELL_LINE = {}
# Found by the rules but left out on purpose.
SKIPPED = {
    21935: "SnowMaster 9000 (Winter Veil toy: a Snowball nobody buys)",
    22430: "Refined Scale of Onyxia (2 hours, no recipe or skill: a quest reward)",
    25146: "Transmute: Elemental Fire (10 minutes, not a daily)",
}


def lua_str(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def reagents(s):
    out = []
    for i in range(1, 9):
        if s[f"Reagent{i}"] and s[f"ReagentCount{i}"]:
            out.append((s[f"Reagent{i}"], s[f"ReagentCount{i}"]))
    return out


def out_count(s):
    """Items one cast makes: base points + 1 for a plain effect (no dice)."""
    return max(1, s["EffectBasePoints1"] + 1)


def seconds_of(s):
    return int(round(max(s["RecoveryTime"], s["CategoryRecoveryTime"]) / 1000))


def find(rows):
    spells = {s["Id"]: s for s in rows["spell_template"]}
    items = {i["entry"]: i for i in rows["item_template"]}
    focus = {}
    for g in rows["gameobject_template"]:
        if g["type"] == 8 and g["data0"] not in focus:
            focus[g["data0"]] = g["name"]
    # recipe item -> the craft spell it teaches (item spell -> learn effect -> craft spell)
    teaches = {}
    for it in items.values():
        if it["class"] != 9:
            continue
        for n in range(1, 6):
            sp = spells.get(it[f"spellid_{n}"])
            if not sp:
                continue
            for k in (1, 2, 3):
                if sp[f"Effect{k}"] == EFFECT_LEARN_SPELL and sp[f"EffectTriggerSpell{k}"]:
                    teaches.setdefault(sp[f"EffectTriggerSpell{k}"], []).append(it)
    entries = {}
    tool_spells = {it[f"spellid_{n}"] for it in items.values() if it["RequiredSkill"] in PROFESSION_LINES for n in range(1, 6)
                   if it[f"spellid_{n}"] and it[f"spelltrigger_{n}"] == 0}  # use spells of skill items: handled below
    for s in spells.values():
        if s["Effect1"] != EFFECT_CREATE_ITEM or not s["EffectItemType1"]:
            continue
        secs = seconds_of(s)
        if secs < MIN_SECONDS or not (s["Attributes"] & TRADE_SPELL):
            continue
        if s["Id"] in SKIPPED:
            continue
        recipe = sorted(teaches.get(s["Id"], []), key=lambda i: i["entry"])
        line = next((i["RequiredSkill"] for i in recipe if i["RequiredSkill"] in PROFESSION_LINES), SPELL_LINE.get(s["Id"]))
        if line is None and s["Id"] in tool_spells:
            continue
        if line is None:
            print("  no profession for", s["Id"], s["SpellName"], file=sys.stderr)
            continue
        skill = recipe[0]["RequiredSkillRank"] if recipe else 0
        entries[s["Id"]] = dict(spell=s["Id"], name=s["SpellName"], line=line, skill=skill, seconds=secs, tool=0,
                                out=s["EffectItemType1"], count=out_count(s), inputs=reagents(s),
                                recipe=recipe[0]["entry"] if recipe else 0, category=s["Category"],
                                focus=focus.get(s["RequiresSpellFocus"]) if s["RequiresSpellFocus"] else None)
    # items that carry the craft as their use spell
    for it in items.values():
        if not (it["RequiredSkill"] in PROFESSION_LINES):
            continue
        for n in range(1, 6):
            sp = spells.get(it[f"spellid_{n}"])
            if not sp or it[f"spelltrigger_{n}"] != 0 or sp["Effect1"] != EFFECT_CREATE_ITEM or not sp["EffectItemType1"]:
                continue
            secs = max(seconds_of(sp), int(round(max(it[f"spellcooldown_{n}"], it[f"spellcategorycooldown_{n}"], 0) / 1000)))
            if secs < MIN_SECONDS or sp["Id"] in SKIPPED:
                continue
            entries[sp["Id"]] = dict(spell=sp["Id"], name=sp["SpellName"], line=it["RequiredSkill"], skill=it["RequiredSkillRank"],
                                     seconds=secs, tool=it["entry"], out=sp["EffectItemType1"], count=out_count(sp),
                                     inputs=reagents(sp), recipe=0, category=sp["Category"] or 0, focus=None)
    return entries, items


def group_id(e, entries):
    """Entries that share a category share a timer: the group is named after what they have in common."""
    if e["category"]:
        mates = [x for x in entries.values() if x["category"] == e["category"]]
        if len(mates) > 1:
            names = {x["name"].split(":")[0] for x in mates}
            if len(names) == 1:
                return names.pop().lower().replace(" ", "")
    return e["name"].lower().replace(" ", "").replace(":", "")


def main(classic_path, out_path):
    rows = base.load_classic(classic_path, WANT)
    entries, items = find(rows)
    for sid, why in SKIPPED.items():
        print("  skipped", sid, why)
    for e in entries.values():
        e["group"] = group_id(e, entries)
    # sanity: a group lives in one profession, every item exists
    groups = {}
    for e in entries.values():
        g = groups.setdefault(e["group"], {"line": e["line"], "name": e["name"].split(":")[0] if ":" in e["name"] and
                                           sum(1 for x in entries.values() if x["group"] == e["group"]) > 1 else e["name"]})
        assert g["line"] == e["line"], e
        for item in [e["out"], e["tool"], e["recipe"]] + [i for i, _ in e["inputs"]]:
            assert item == 0 or item in items, (e["name"], item)
        assert e["inputs"], e
    out = ["-- Generated by tools/make_cooldown_data.py. Don't edit: rebuild instead.",
           "-- Source: cMaNGOS classic-db (spell_template, item_template).",
           "-- groups[id] = { name, skillLine }: crafts of one group share one cooldown (Transmutes).",
           "-- entries[spellID] = { group, skillLine, skill, seconds, toolItem (0 = none), outItem, outCount, name, { input, count, ... }, recipeItem (0 = none), spellFocus (nil) }",
           "local _, ns = ...",
           "ns.cooldownDB = { built = %s, groups = {}, entries = {} }" % lua_str(datetime.date.today().isoformat()),
           "local G, E = ns.cooldownDB.groups, ns.cooldownDB.entries"]
    for gid in sorted(groups):
        g = groups[gid]
        out.append("G[%s]={%s,%d}" % (lua_str(gid), lua_str(g["name"]), g["line"]))
    for sid in sorted(entries):
        e = entries[sid]
        flat = ",".join("%d,%d" % ic for ic in e["inputs"])
        extra = ",%s" % lua_str(e["focus"]) if e["focus"] else ""
        out.append("E[%d]={%s,%d,%d,%d,%d,%d,%d,%s,{%s},%d%s}" % (
            sid, lua_str(e["group"]), e["line"], e["skill"], e["seconds"], e["tool"], e["out"], e["count"],
            lua_str(e["name"]), flat, e["recipe"], extra))
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    print("wrote", out_path, len(entries), "cooldowns in", len(groups), "groups")
    for sid in sorted(entries, key=lambda k: (entries[k]["line"], entries[k]["group"], entries[k]["skill"])):
        e = entries[sid]
        print("  %-8d %-14s %-30s skill %-3d %5.1f days  tool %-6d recipe %-6d %s" % (
            sid, PROFESSION_LINES[e["line"]], e["name"], e["skill"], e["seconds"] / 86400, e["tool"], e["recipe"], e["group"]))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:3])
