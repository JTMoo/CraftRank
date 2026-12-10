"""Builds Data/Vendors.lua for CraftRank.

Sources:
  1. cMaNGOS classic-db (base vendor prices from item_template, who sells what from npc_vendor).
  2. TylesserData (WoW Forever vendor observations, MIT licensed) for Forever changes and new items.

Usage: python3 make_vendor_data.py <ClassicDB_*.sql.gz> <TylesserData folder> <output Vendors.lua>
Rerun when TylesserData updates (weekly) to refresh the snapshot.
"""
import collections, gzip, os, re, sys
import lupa
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import factions

# ---------- classic DB ----------
WANT = {"npc_vendor", "npc_vendor_template", "item_template", "creature_template", "creature",
        "creature_questrelation", "creature_involvedrelation", "quest_template"}  # the last three: faction templates (factions.py)

def parse_values(s, i):
    out, n = [], len(s)
    while i < n:
        while i < n and s[i] in " ,\n\r\t": i += 1
        if i >= n or s[i] != "(": break
        i += 1; tup = []
        while True:
            if s[i] == "'":
                i += 1; buf = []
                while True:
                    c = s[i]
                    if c == "\\": buf.append(s[i + 1]); i += 2; continue
                    if c == "'":
                        if i + 1 < n and s[i + 1] == "'": buf.append("'"); i += 2; continue
                        i += 1; break
                    buf.append(c); i += 1
                tup.append("".join(buf))
            else:
                j = i
                while s[j] not in ",)": j += 1
                tok = s[i:j].strip(); i = j
                if tok.upper() == "NULL": tup.append(None)
                else:
                    try: tup.append(int(tok))
                    except ValueError:
                        try: tup.append(float(tok))
                        except ValueError: tup.append(tok)
            if s[i] == ",": i += 1; continue
            if s[i] == ")": i += 1; break
        out.append(tup)
    return out

def load_classic(path, want=WANT):
    cols, rows, cur = {}, {t: [] for t in want}, None
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as f:
        for line in f:
            m = re.match(r"CREATE TABLE `(\w+)`", line)
            if m:
                cur = m.group(1) if m.group(1) in want else None
                if cur: cols[cur] = []
                continue
            if cur and line.startswith("  `"):
                cols[cur].append(re.match(r"\s*`(\w+)`", line).group(1)); continue
            m = re.match(r"INSERT INTO `(\w+)`(?: \(([^)]*)\))? VALUES\s*", line)
            if m and m.group(1) in want:
                t = m.group(1)
                c = [x.strip(" `") for x in m.group(2).split(",")] if m.group(2) else cols[t]
                rows[t].extend(dict(zip(c, tup)) for tup in parse_values(line, m.end()))
    return rows

def load_tylesser(folder):
    L = lupa.LuaRuntime()
    ns = L.eval("{data={}}")
    run = L.eval('function(src, ns) local f = assert(load(src)); f("TylesserData", ns) end')
    for name in ("built", "npcs", "vendors"):
        run(open(f"{folder}/Data/{name}.lua", encoding="utf-8").read(), ns)
    def tolist(x): return dict(x.items()) if x is not None else {}
    vendors = {}
    for npc, v in ns.data.vendors.items():
        items = {}
        for it, e in tolist(v["items"]).items():
            items[it] = {"price": e["price"], "stack": e["stack"] or 1, "limit": e["limit"],
                         "extended": bool(e["extended"])}
        vendors[npc] = items
    npcs = {}
    for npc, n in ns.data.npcs.items():
        best = None  # most often seen spot: (n, map, x, y)
        for m, flat in tolist(n["spots"]).items():
            flat = list(flat.values())
            for i in range(0, len(flat) - 1, 3):
                cnt = flat[i + 2] if i + 2 < len(flat) else 1
                if not best or cnt > best[0]: best = (cnt, m, flat[i], flat[i + 1])
        npcs[npc] = {"name": n["name"], "faction": n["faction"], "title": n["title"],
                     "map": best[1] if best else None, "x": best[2] if best else None, "y": best[3] if best else None}
    return vendors, npcs, ns.data.built["date"]

def lua_str(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'

def main(classic_path, tyl_folder, out_path):
    rows = load_classic(classic_path)
    items = {r["entry"]: r for r in rows["item_template"]}
    ct = {r["Entry"]: r for r in rows["creature_template"]}
    spawned = {r["id"] for r in rows["creature"]}
    world = {}  # npcID -> (continent 0/1, worldX, worldY) of its first spawn
    for r in rows["creature"]:
        if r["map"] in (0, 1) and r["id"] not in world:
            world[r["id"]] = (r["map"], r["position_x"], r["position_y"])
    tmpl = collections.defaultdict(list)
    for r in rows["npc_vendor_template"]: tmpl[r["entry"]].append(r)
    sells = collections.defaultdict(list)  # itemID -> [(npc, maxcount)]
    for r in rows["npc_vendor"]: sells[r["item"]].append((r["entry"], r["maxcount"] or 0))
    for npc, c in ct.items():
        if c.get("VendorTemplateId"):
            for r in tmpl[c["VendorTemplateId"]]: sells[r["item"]].append((npc, r["maxcount"] or 0))

    out = {}  # itemID -> dict(price, count, limited, npcs, forever, bound)
    for it, lst in sells.items():
        ci = items.get(it)
        lst = [(n, m) for n, m in lst if n in spawned and n in ct]
        if not ci or not ci["BuyPrice"] or not lst: continue
        out[it] = {"price": ci["BuyPrice"], "count": ci["BuyCount"] or 1,
                   "limited": all(m > 0 for _, m in lst), "npcs": [n for n, _ in lst],
                   "forever": False, "bound": ci["bonding"] in (1, 4)}

    tv, tn, tdate = load_tylesser(tyl_folder)
    qt = {r["entry"]: r for r in rows["quest_template"]}
    links = [(r["id"], r["quest"]) for r in rows["creature_questrelation"] + rows["creature_involvedrelation"]]
    fac_of = factions.Factions(ct, qt, links, tn)
    changed = new = 0
    by_item = collections.defaultdict(list)
    for npc, its in tv.items():
        for it, e in its.items():
            if not e["extended"] and e["price"]: by_item[it].append((npc, e))
    for it, lst in by_item.items():
        lst.sort(key=lambda x: x[1]["price"] / x[1]["stack"])
        npc, e = lst[0]
        npc_ids = [n for n, _ in lst]
        base = out.get(it)
        if base and base["count"] == e["stack"] and 0.79 <= e["price"] / base["price"] <= 1.0:
            # Same item, the observed price only carries the collector's reputation discount.
            base["npcs"] = npc_ids + [n for n in base["npcs"] if n not in npc_ids]
            continue
        if base: changed += 1
        else: new += 1
        out[it] = {"price": e["price"], "count": e["stack"], "limited": all(x["limit"] for _, x in lst),
                   "npcs": npc_ids + (base["npcs"] if base else []), "forever": True,
                   "bound": base["bound"] if base else False}

    all_vendor_npcs = {n for lst in sells.values() for n, _ in lst if n in spawned} | set(tv)
    used_npcs = set()
    for v in out.values():
        v["npcs"] = list(dict.fromkeys(v["npcs"]))[:4]
        used_npcs.update(v["npcs"])

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("-- Generated by tools/make_vendor_data.py. Don't edit: rebuild instead.\n")
        f.write(f"-- Sources: cMaNGOS classic-db (base prices), TylesserData {tdate} (WoW Forever changes, MIT).\n")
        f.write("-- items[itemID] = { price, count, limited, forever, bound, npc1, npc2, ... }\n")
        f.write("-- npcs[npcID] = { name, faction (A Alliance, H Horde, nil neutral or unknown), uiMapID, x%, y% (seen in Forever), continent, worldX, worldY (classic spawn) }; vendors = every known vendor npcID\n")
        f.write("local _, ns = ...\nns.vendorDB = { built = %s, items = {}, npcs = {} }\n" % lua_str(tdate))
        f.write("local I, N = ns.vendorDB.items, ns.vendorDB.npcs\n")
        for it in sorted(out):
            v = out[it]
            f.write("I[%d]={%d,%d,%s,%s,%s,%s}\n" % (it, v["price"], v["count"],
                    "1" if v["limited"] else "0", "1" if v["forever"] else "0", "1" if v["bound"] else "0",
                    ",".join(str(n) for n in v["npcs"])))
        # Every known vendor, so a live TylesserData can be asked about each one.
        f.write("ns.vendorDB.vendors = {%s}\n" % ",".join(str(n) for n in sorted(all_vendor_npcs)))
        for npc in sorted(used_npcs):
            t = tn.get(npc, {})
            name = t.get("name") or (ct[npc]["Name"] if npc in ct else "?")
            fac = {"A": '"A"', "H": '"H"'}.get(fac_of.npc(npc), "nil")  # nil = neutral or unknown, see factions.py
            seen = "%d,%.1f,%.1f" % (t["map"], t["x"], t["y"]) if t.get("map") else "nil,nil,nil"
            w = "%d,%.1f,%.1f" % world[npc] if npc in world else "nil,nil,nil"
            f.write("N[%d]={%s,%s,%s,%s}\n" % (npc, lua_str(name), fac, seen, w))
    print(f"{len(out)} vendor items ({changed} changed in Forever, {new} Forever-only), {len(used_npcs)} vendors")

if __name__ == "__main__":
    main(*sys.argv[1:4])
