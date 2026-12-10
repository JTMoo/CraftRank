"""Builds Data/Events.lua for CraftRank: which NPCs (and vendor items) only exist while a game event is on.

Why: Lunar Festival, Hallow's End, Winter Veil, Harvest Festival, Children's Week and the Darkmoon Faire have vendors
that are not there the rest of the year. A vendor flip that sends you to "Wagner Hammerstrike" in July is a bug: nothing
CraftRank suggests may be an NPC that is not there now.

Source: cMaNGOS classic-db (GPL v3), the same dump as the other generators.
  - game_event_creature: spawn guid -> event (positive: the spawn exists while the event is on; negative: only while it
    is off, never a vendor here). An NPC is "event only" when every one of its spawns (creature) has a positive event.
  - game_event, game_event_time: the schedule (start of one occurrence, occurrence and length in minutes, the client's
    holiday id). Events that only start another one (holiday 0, linkedTo) are replaced by the event they are linked to.
  - npc_vendor / npc_vendor_template rows with a condition of type 12 ("event N active"): the NPC is always there but
    sells that item only during the event (Love is in the Air items). Other conditions (reputation, quest) are not
    events and are left alone.
  TylesserData has no event field, so it is not used.
Only NPCs that Data/Vendors.lua, Data/VendorKinds.lua, Data/Training.lua or Data/Drops.lua can name are written
(vendors, trainers, quest givers, mobs): rebuild this file last.

Usage: python3 make_event_data.py <ClassicDB_*.sql.gz> <Data folder> <output Events.lua>   (run from tools/)

What it writes (ns.eventDB, used by Events.lua):
  events[id] = { name, holiday (client holiday id, 0 = none), start (UTC epoch of one occurrence, or nil when the
                 schedule cannot be worked out), occurrence (minutes), length (minutes) }
  npc[npcID] = { eventID, ... }       the NPC exists only while one of these events is on
  pair[itemID] = { [npcID] = eventID } that vendor sells that item only while the event is on
start is written only for yearly events (occurrence 525600 minutes) that have a start date in classic-db: those repeat on
the same calendar date. The Darkmoon Faire (every 60 days in classic-db, really the first week of the month), the
Lunar Festival (no date in classic-db), and scripted events (Scourge invasion, AQ war effort, elemental invasion) get
no start: they count as on only when the client's calendar says so or when the player saw the NPC this session.
"""
import calendar, collections, datetime, re, sys
import make_vendor_data as base

YEARLY = 525600
EVENT_CONDITION = 12  # classic-db conditions.type "CONDITION_ACTIVE_GAME_EVENT": value1 = event id


def known_npcs(data_dir):
    """NPC ids the other Data files can name."""
    ids = set()
    for fname, prefix in (("Vendors.lua", "N"), ("VendorKinds.lua", "N"), ("Training.lua", "N"), ("Drops.lua", "M")):
        with open(f"{data_dir}/{fname}", encoding="utf-8") as f:
            for m in re.finditer(r"^%s\[(-?\d+)\]=\{" % prefix, f.read(), re.M):
                ids.add(int(m.group(1)))
    return ids


def short_name(desc):
    """"Darkmoon Faire (Elwynn Forest) - July 2020 - Darkmoon Faire Open" -> "Darkmoon Faire"."""
    return re.split(r" \(| - ", desc or "")[0].strip() or "event"


def epoch(s):
    """classic-db datetimes are server time; treated as UTC (the runtime keeps a one day margin)."""
    return calendar.timegm(datetime.datetime.strptime(s, "%Y-%m-%d %H:%M:%S").timetuple())


def lua_str(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def main(classic_path, data_dir, out_path):
    want = {"game_event", "game_event_time", "game_event_creature", "creature", "creature_template", "npc_vendor",
            "npc_vendor_template", "conditions"}
    rows = base.load_classic(classic_path, want)
    events = {r["entry"]: r for r in rows["game_event"]}
    times = {r["entry"]: r["start_time"] for r in rows["game_event_time"]}
    ct = {r["Entry"]: r for r in rows["creature_template"]}

    def resolve(e, depth=0):
        """An event that only follows another one (Hallow's End: Wickerman) is that other event."""
        r = events.get(e)
        if r and not r["holiday"] and r["linkedTo"] and r["linkedTo"] in events and depth < 4:
            return resolve(r["linkedTo"], depth + 1)
        return e

    ev_of_guid = collections.defaultdict(set)
    for r in rows["game_event_creature"]:
        if r["event"] > 0:
            ev_of_guid[r["guid"]].add(r["event"])
    spawns = collections.defaultdict(list)
    for r in rows["creature"]:
        spawns[r["id"]].append(r["guid"])
    known = known_npcs(data_dir)
    npc_events = {}
    for npc, guids in spawns.items():
        if npc not in known or not guids or not all(ev_of_guid.get(g) for g in guids):
            continue
        evs = sorted({resolve(e) for g in guids for e in ev_of_guid[g]})
        npc_events[npc] = evs

    # Vendor items that exist only during an event: every row of (npc, item) carries an event condition.
    cond = {r["condition_entry"]: r for r in rows["conditions"]}
    tmpl = collections.defaultdict(list)
    for r in rows["npc_vendor_template"]:
        tmpl[r["entry"]].append(r)
    sold = collections.defaultdict(list)  # (npc, item) -> [event id or None per row]
    def add(npc, r):
        c = cond.get(r["condition_id"]) if r["condition_id"] else None
        sold[(npc, r["item"])].append(resolve(c["value1"]) if c and c["type"] == EVENT_CONDITION else None)
    for r in rows["npc_vendor"]:
        add(r["entry"], r)
    for npc, c in ct.items():
        if c.get("VendorTemplateId"):
            for r in tmpl[c["VendorTemplateId"]]:
                add(npc, r)
    pair = collections.defaultdict(dict)
    for (npc, item), evs in sold.items():
        if npc in known and all(e is not None for e in evs) and npc not in npc_events:
            pair[item][npc] = evs[0]

    used = {e for evs in npc_events.values() for e in evs} | {e for d in pair.values() for e in d.values()}
    out_events = {}
    for e in sorted(used):
        r = events.get(e)
        if not r:
            continue
        start = None
        if r["occurence"] == YEARLY and e in times and times[e] > "1971":
            start = epoch(times[e])
        out_events[e] = (short_name(r["description"]), r["holiday"] or 0, start, r["occurence"], r["length"])

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("-- Generated by tools/make_event_data.py. Don't edit: rebuild instead (last, after the other data files).\n")
        f.write("-- Source: cMaNGOS classic-db (game_event, game_event_time, game_event_creature, vendor conditions).\n")
        f.write("-- events[id] = { name, holiday (client holiday id, 0 none), start (UTC epoch of one yearly occurrence, nil = schedule unknown), occurrence (min), length (min) }\n")
        f.write("-- npc[npcID] = { eventID, ... }: the NPC exists only while one of these events is on\n")
        f.write("-- pair[itemID] = { [npcID] = eventID }: that vendor sells the item only while the event is on\n")
        f.write("local _, ns = ...\nns.eventDB = { events = {}, npc = {}, pair = {} }\n")
        f.write("local E, N, P = ns.eventDB.events, ns.eventDB.npc, ns.eventDB.pair\n")
        for e, (name, holiday, start, occ, length) in out_events.items():
            f.write("E[%d]={%s,%d,%s,%d,%d}\n" % (e, lua_str(name), holiday, start if start else "nil", occ, length))
        for npc in sorted(npc_events):
            f.write("N[%d]={%s}\n" % (npc, ",".join(str(e) for e in npc_events[npc])))
        for item in sorted(pair):
            f.write("P[%d]={%s}\n" % (item, ",".join("[%d]=%d" % (n, e) for n, e in sorted(pair[item].items()))))
    vendors = {n for n in npc_events if n in ct and ct[n]["NpcFlags"] & 4}
    print(f"{len(out_events)} events, {len(npc_events)} event NPCs ({len(vendors)} vendors), "
          f"{sum(len(d) for d in pair.values())} event vendor items ({len(pair)} items)")


if __name__ == "__main__":
    main(*sys.argv[1:4])
