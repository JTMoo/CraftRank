"""NPC faction for CraftRank's generators: Alliance ("A"), Horde ("H") or neutral / unknown (None).

What the `fac` field of Data/Vendors.lua, Data/VendorKinds.lua and Data/Training.lua means:
  "A" / "H": the NPC belongs to that faction. A player of the other faction must never be sent to it (no pin, no
             route, no suggestion). nil: neutral (sells and trains for everyone) or unknown (treated as neutral).

Where it comes from, in this order:
  1. TylesserData's own faction field when it says Alliance or Horde (it is what WoW Forever's client reported for
     the NPC, so it also covers NPCs Forever changed).
  2. The creature's faction template (cMaNGOS classic-db creature_template.Faction). classic-db has no
     FactionTemplate table, so the template's side is worked out from facts that are in the data:
       - races: the player races' own templates (HARD below),
       - the quests of the NPCs that use the template: a quest limited to the Alliance races or to the Horde races is a vote for that side,
       - TylesserData's faction of the NPCs that use the template (no faction: a vote for neutral).
     A template is Alliance or Horde when at least MIN_VOTES votes agree and one side has at least SHARE of them;
     a template with mixed votes or many neutral NPCs (the Steamwheedle Cartel, Cenarion Circle, "friendly to all") is neutral.
     NEUTRAL below forces templates the votes get wrong (Ratchet's goblins give Horde quests but sell to everyone).
"""
import collections

ALLIANCE_RACES = 0x44D   # human 1, dwarf 4, night elf 8, gnome 64, draenei 1024
HORDE_RACES = 0x2B2      # orc 2, undead 16, tauren 32, troll 128, blood elf 512
MIN_VOTES = 3
SHARE = 0.9

HARD = {1: "A", 3: "A", 4: "A", 115: "A", 2: "H", 5: "H", 6: "H", 116: "H"}
NEUTRAL = {35, 69, 120, 474, 855, 994}


def template_sides(ct, qt, quest_links, tyl_npcs):
    """{faction template: "A" | "H"} for every template whose side the data decides."""
    votes = collections.defaultdict(collections.Counter)
    for npc, quest in quest_links:
        q, c = qt.get(quest), ct.get(npc)
        if not q or not c:
            continue
        m = q.get("RequiredRaces") or 0
        if m and m & ALLIANCE_RACES == m:
            votes[c["Faction"]]["A"] += 1
        elif m and m & HORDE_RACES == m:
            votes[c["Faction"]]["H"] += 1
    for npc, t in tyl_npcs.items():
        c = ct.get(npc)
        if c:  # an NPC Forever reported without a faction counts against the template being a faction's
            votes[c["Faction"]][t["faction"][0] if t.get("faction") in ("Alliance", "Horde") else "N"] += 1
    out = dict(HARD)
    for tpl, v in votes.items():
        if tpl in HARD or tpl in NEUTRAL:
            continue
        a, h = v["A"], v["H"]
        total = a + h + v["N"]
        if max(a, h) >= MIN_VOTES and max(a, h) / total >= SHARE:
            out[tpl] = "A" if a > h else "H"
    return out


class Factions:
    def __init__(self, ct, qt, quest_links, tyl_npcs):
        self.ct, self.tyl = ct, tyl_npcs
        self.sides = template_sides(ct, qt, quest_links, tyl_npcs)

    def npc(self, npc):
        """"A", "H" or None."""
        t = self.tyl.get(npc) or {}
        if t.get("faction") in ("Alliance", "Horde"):
            return t["faction"][0]
        c = self.ct.get(npc)
        return self.sides.get(c["Faction"]) if c else None


def quest_side(q):
    """"A", "H" or None from a quest's RequiredRaces."""
    m = (q or {}).get("RequiredRaces") or 0
    if m and m & ALLIANCE_RACES == m:
        return "A"
    if m and m & HORDE_RACES == m:
        return "H"
    return None
