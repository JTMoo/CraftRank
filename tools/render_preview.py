#!/usr/bin/env python3
"""Renders CraftRank's UI states to PNG without the game (an approximation, see docs/DATA.md).

It loads the addon in the mock WoW runtime (tests/mockenv.py) with a sample data set, drives the UI like a
user, dumps the mock frame tree for each state, resolves the anchors to rectangles, writes one HTML file per
state (absolutely positioned divs imitating WoW) and screenshots them with Playwright (node).

    python3 tools/render_preview.py [--out previews] [--only shopping] [--branch NAME]

Output: <out>/<branch>/<state>.html and .png, index.html (a gallery) and a text report of layout problems:
  red outline     text wider than its box (the game would cut it off)
  orange outline  a frame or region outside its parent or the screen
  yellow outline  text overlapping other text of the same window
No Blizzard art or font is used: panels are flat colours, icons are grey squares with the item id, the
font is DejaVu Serif scaled to roughly the width of Friz Quadrata.
"""
import argparse, html, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import mockenv  # noqa: E402

SCREEN_W, SCREEN_H = 1920, 1080  # the UI space of a 1080p screen at UI scale 1 (--screen WxH)
FONT_FILE = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
FONT_FILE_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
FONT_SCALE = 0.86  # DejaVu Serif is wider than Friz Quadrata; scale both rendering and measuring


def check_environment():
    """Fail with a clear message when Pillow or the DejaVu fonts are missing (the text measuring needs both)."""
    try:
        from PIL import ImageFont  # noqa: F401
    except ImportError:
        sys.exit("render_preview needs Pillow: pip install pillow")
    for f in (FONT_FILE, FONT_FILE_BOLD):
        if not os.path.isfile(f):
            sys.exit("render_preview needs the DejaVu fonts, missing: %s (Debian/Ubuntu: apt-get install fonts-dejavu-core)" % f)


check_environment()

GOLD = (1.0, 0.82, 0.0)
WHITE = (1.0, 1.0, 1.0)
GREY = (0.5, 0.5, 0.5)
FONTS = {  # font object -> (size, color)
    "GameFontNormal": (12, GOLD), "GameFontNormalSmall": (10, GOLD), "GameFontNormalLarge": (16, GOLD),
    "GameFontHighlight": (12, WHITE), "GameFontHighlightSmall": (10, WHITE), "GameFontHighlightLarge": (16, WHITE),
    "GameFontDisable": (12, GREY), "GameFontDisableSmall": (10, GREY),
}
STRATA = {"BACKGROUND": 0, "LOW": 1, "MEDIUM": 2, "HIGH": 3, "DIALOG": 4, "FULLSCREEN": 5,
          "FULLSCREEN_DIALOG": 6, "TOOLTIP": 7}
LAYERS = {"BACKGROUND": 0, "BORDER": 1, "ARTWORK": 2, "OVERLAY": 3, "HIGHLIGHT": 4}

# ---------------------------------------------------------------------------------------------------------
# Sample data (Lua). Item ids 91xxx are made up; the unlearned Leatherworking craft uses the bundled data.

SAMPLE = r'''
CraftRankDB = nil -- the real defaults: your own professions (and unlearned recipes of them), Min listed 100
NAMES = { [2307] = "Fine Leather Boots", [2318] = "Light Leather", [2320] = "Coarse Thread", [2406] = "Pattern: Fine Leather Boots" }
local items = {
  [91001] = { "Linen Cloth", 40 }, [91002] = { "Wool Cloth", 120 }, [91003] = { "Silk Cloth", 650 },
  [91004] = { "Mageweave Cloth", 900 }, [91005] = { "Runecloth", 1800 },
  [91006] = { "Coarse Thread", 40 }, [91007] = { "Fine Thread", 320 }, [91008] = { "Silken Thread", 2000 },
  [91009] = { "Blue Dye", 250 }, [91010] = { "Bolt of Wool Cloth", 560 }, [91011] = { "Bolt of Silk Cloth", 3100 },
  [91012] = { "Bolt of Mageweave", 4200 }, [91013] = { "Bolt of Runecloth", 9500 },
  [91101] = { "Woolen Cape", 5400 }, [91102] = { "Silk Headband", 16500 }, [91103] = { "Mageweave Bag", 24800 },
  [91104] = { "Runecloth Robe with a Very Long Name Indeed", 61000 }, [91105] = { "Bolt of Wool Cloth", 560 },
  [91106] = { "Mooncloth", 52000 },
  [91210] = { "Copper Bar", 90 }, [91211] = { "Tin Bar", 210 }, [91201] = { "Bronze Bar", 380 },
  [91202] = { "Bronze Axe", 2900 }, [91203] = { "Heavy Bronze Mace", 5100 }, [91212] = { "Weak Flux", 100 },
  [91301] = { "Minor Healing Potion", 700 }, [91302] = { "Flask of Petrification", 120000 },
  [91303] = { "Rune Thread", 420 },
  [91401] = { "Pattern: Red Woolen Bag", 3200 }, [91402] = { "Elven Wine", 210 }, [91403] = { "Imported Zhevra Hide", 2400 },
  [91404] = { "Moonwell Water", 700 }, [91405] = { "Recipe: Goblin Rocket Fuel", 5200 }, [91406] = { "Smoked Sagefish", 35 },
  [91407] = { "Handful of Copper Bolts", 330 },
}
AH = {}; SEEN = {}
for id, e in pairs(items) do NAMES[id] = e[1]; AH[id] = e[2]; SEEN[id] = 12 + id % 40 end
AH[91006] = nil; AH[91007] = nil; AH[91008] = nil; AH[91009] = nil; AH[91212] = nil; AH[91303] = nil -- vendor goods have no AH price
AH[2307] = 21000; AH[2318] = 150; AH[2320] = 40; SEEN[2307] = 9
SEEN[91103] = 3; SEEN[91104] = 2; SEEN[91407] = 3
AH[91104] = 61000
C_Item.GetItemIconByID = function(id) return id end -- the preview draws the id on the icon square
local origInfo = C_Item.GetItemInfo
C_Item.GetItemInfo = function(id)
  local name, _, q, a, b, c, d, e, f, g, price, h, i, bind = origInfo(id)
  if not NAMES[id] then return end
  return NAMES[id], "|cff1eff00|Hitem:" .. id .. "::::::::60:::::|h[" .. NAMES[id] .. "]|h|r", 2, 1, 1, "", "", "", 1, "", 10 + id % 7, 1, 1, 0
end
setmetatable(AH, nil)

RECIPES = {
  [5101] = { name = "Bolt of Wool Cloth", out = 91010, r = { { 91002, 3 } } },
  [5102] = { name = "Bolt of Silk Cloth", out = 91011, r = { { 91003, 4 } } },
  [5103] = { name = "Bolt of Mageweave", out = 91012, r = { { 91004, 4 } } },
  [5111] = { name = "Woolen Cape", out = 91101, r = { { 91010, 5 }, { 91007, 2 } } },
  [5112] = { name = "Silk Headband", out = 91102, r = { { 91011, 3 }, { 91008, 2 }, { 91009, 1 } } },
  [5113] = { name = "Mageweave Bag", out = 91103, r = { { 91012, 3 }, { 91008, 3 } } },
  [5114] = { name = "Runecloth Robe", out = 91104, r = { { 91013, 4 }, { 91005, 6 }, { 91008, 4 }, { 91009, 2 } } },
  [5115] = { name = "Mooncloth", out = 91106, r = { { 91013, 1 }, { 91303, 2 } } },
  [5104] = { name = "Bolt of Runecloth", out = 91013, r = { { 91005, 4 } } },
}
PROFESSION = "Tailoring"
CD[5115] = 3600 * 30
PROFS = { { name = "Tailoring", line = 197, rank = 205, max = 225 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
C_SpellBook = { IsSpellKnown = function() return false end }
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = false
local s = NS.db.settings
s.hideRare = false; s.onlyProfitable = false; s.mode = "crafts"; s.minListed = 100
NS.RefreshProfessions()
-- Bob, an alt with Blacksmithing and Leatherworking
NS.db.chars["Bob-Realm"] = { professions = { { line = 164, name = "Blacksmithing", rank = 120, max = 150 }, { line = 165, name = "Leatherworking", rank = 90, max = 150 } },
  known = {}, knownCount = {}, recipes = {
  [5201] = { name = "Smelt Bronze", profession = "Blacksmithing", output = 91201, qtyMin = 2, qtyMax = 2, learned = true,
    reagents = { { items = { 91210 }, count = 1 }, { items = { 91211 }, count = 1 } } },
  [5202] = { name = "Bronze Axe", profession = "Blacksmithing", output = 91202, qtyMin = 1, qtyMax = 1, learned = true,
    reagents = { { items = { 91201 }, count = 6 }, { items = { 91212 }, count = 1 } } },
  [5203] = { name = "Heavy Bronze Mace", profession = "Blacksmithing", output = 91203, qtyMin = 1, qtyMax = 1, learned = true,
    reagents = { { items = { 91201 }, count = 8 }, { items = { 91212 }, count = 2 } } },
} }
-- Vendors: Coarse/Fine thread, Blue Dye and Weak Flux are common goods; Silken Thread has a single seller
local V = {
  Tharynn = { name = "Tharynn Bouden", zone = "Elwynn Forest", npcID = 1001, map = 37, x = 0.42, y = 0.66, dist = 350, faction = "Alliance" },
  Drusilla = { name = "Drusilla La Salle", zone = "Elwynn Forest", npcID = 1002, map = 37, x = 0.5, y = 0.2, dist = 820, faction = "Alliance" },
  Mazk = { name = "Mazk Snipeshot", zone = "Stranglethorn Vale", npcID = 1003, map = 224, x = 0.27, y = 0.77, dist = 5200, faction = "Horde" },
  Elara = { name = "Elara Moonwhisper", zone = "Darnassus", npcID = 1004, map = 89, x = 0.4, y = 0.5, continentName = "Kalimdor", faction = "Alliance" },
}
for _, w in pairs(V) do w.sameContinent = w.name ~= "Elara Moonwhisper" end
local vendorOf = { [91007] = V.Tharynn, [91009] = V.Tharynn, [91212] = V.Tharynn, [91006] = V.Tharynn, [91008] = V.Mazk, [91303] = V.Drusilla }
for id, price in pairs({ [91006] = 40, [91007] = 320, [91008] = 2000, [91009] = 250, [91212] = 100, [91303] = 420 }) do
  local w = vendorOf[id]
  NS.db.vendorItems[id] = { price = price, vendor = w.name, zone = w.zone, npcID = w.npcID, map = w.map, x = w.x, y = w.y, limited = false }
end
-- vendor flips: items the vendors sell for less than the AH pays
local flipOf = { [91401] = { V.Tharynn, 600, true, 3 }, [91402] = { V.Tharynn, 90 }, [91403] = { V.Mazk, 1200 }, [91404] = { V.Elara, 150 },
  [91405] = { V.Drusilla, 4800, true }, [91406] = { V.Drusilla, 40 }, [91407] = { V.Tharynn, 100 } }
for id, f in pairs(flipOf) do
  local w = f[1]
  NS.db.vendorItems[id] = { price = f[2], vendor = w.name, zone = w.zone, npcID = w.npcID, map = w.map, x = w.x, y = w.y, limited = f[3] or false, stock = f[4] }
end
local MULTI = { [91401] = { V.Tharynn, V.Drusilla, V.Mazk, V.Elara } } -- nearest first, like the real list
-- Common goods: unlimited stock at many vendors, so they are named by the kind of vendor, not by one vendor
MULTI[91009] = { V.Tharynn, V.Drusilla }; MULTI[91407] = { V.Tharynn, V.Drusilla, V.Mazk }
NS.vendorKinds = { minSellers = 8, kinds = { "Trade Supplies" }, npcKind = { [1001] = 1, [1002] = 1, [1003] = 1 }, npcs = {},
  common = { [91009] = { 1001, 1002 }, [91407] = { 1001, 1002, 1003 } } }
NS.VendorDB.Where = function(info)
  if info.npcs and info.training then -- trainers, book sellers and quest givers (Training.lua): the real NPC data of your faction, a made-up spot when the map is not known here
    local out = {}
    for i, id in ipairs(info.npcs) do
      local n = NS.VendorDB.Npc(id)
      if NS.FactionAllows(n.faction) then
        out[#out + 1] = setmetatable({ npcID = id, zone = n.zone or "Stormwind City", map = n.map or 84, x = n.x or 0.5, y = n.y or 0.5, dist = 300 * i, sameContinent = true }, { __index = n })
      end
    end
    return out
  end
  if info.npcs and info.source == "Forever" then -- mobs of the drop data: their real position data, as the vendors have
    local out = {}
    for _, id in ipairs(info.npcs) do
      local n = NS.VendorDB.Npc(id)
      if NS.FactionAllows(n.faction) and n.map then out[#out + 1] = setmetatable({ npcID = id, zone = n.zone, dist = 900, sameContinent = true }, { __index = n }) end
    end
    return out
  end
  local list = MULTI[info.itemID]
  if not list then
    list = {}
    for _, w in pairs(V) do if w.name == info.vendor then list = { w } end end
  end
  local out = {}
  for i, w in ipairs(list) do out[i] = setmetatable({}, { __index = w }) end
  return out
end
-- a made-up map for the drops: open-world spawns land in Elwynn Forest (the dungeon entrances come with their own map)
C_Map.GetMapInfo = function(m) return { name = m == 1429 and "Elwynn Forest" or ("Map" .. m), mapID = m, mapType = 3 } end
C_Map.GetMapPosFromWorldPos = function() return 1429, { x = 0.45, y = 0.55 } end
C_Map.GetMapInfoAtPosition = function() return nil end
function CreateVector2D(x, y) return { x = x, y = y } end
-- the unlearned craft from the bundled data, taught by a vendor
NS.recipeDB.items[2158] = 2406
C_TradeSkillUI.GetRecipeSourceText = function() return "|cffffd100Vendor:|r Bob|nOrgrimmar" end
NS.db.vendorItems[2406] = { price = 500, vendor = "Bob Vendor", zone = "Orgrimmar", npcID = 1010, map = 85, x = 0.5, y = 0.5, limited = true }
AH[2406] = nil
-- listing data: a market scan found these quantities
local now = 1000000
NS.Market.Ingest({ [91101] = { n = 12, q = 240, ns = 6, low = 5200, sellers = { A = 100, B = 90, C = 50 } },
  [91102] = { n = 5, q = 160, ns = 3, low = 15800, sellers = { A = 100, B = 60 } },
  [91103] = { n = 3, q = 40, ns = 2, low = 24000, sellers = { A = 40 } },
  [91104] = { n = 2, q = 12, ns = 1, low = 60000, sellers = { A = 12 } },
  [91202] = { n = 20, q = 420, ns = 8, low = 2800, sellers = { A = 200, B = 220 } },
  [91203] = { n = 6, q = 130, ns = 4, low = 4900, sellers = { A = 130 } },
  [91106] = { n = 9, q = 150, ns = 4, low = 51000, sellers = { A = 150 } },
  [91401] = { n = 4, q = 64, ns = 3, low = 3100, sellers = { A = 40, B = 24 } }, [91402] = { n = 15, q = 420, ns = 7, low = 200, sellers = { A = 220, B = 200 } },
  [91404] = { n = 3, q = 18, ns = 2, low = 690, sellers = { A = 18 } }, [91407] = { n = 30, q = 250, ns = 9, low = 320, sellers = { A = 250 } } },
  { [91401] = true, [91402] = true, [91404] = true, [91407] = true, [91101] = true, [91102] = true, [91103] = true, [91104] = true, [91202] = true, [91203] = true, [91106] = true }, now)
NS.Market.Data().sales[91202] = { sold = 1, expired = 8, by = { Jon = { sold = 1, expired = 8 } } }
do -- auctions seen to sell or expire between two scans 12 hours apart (0.19.0): the "Sells" line
  local snap = NS.Market.Data().snaps[#NS.Market.Data().snaps]
  snap.fdt = 12
  snap.items[91101][6], snap.items[91101][7], snap.items[91101][8] = 30, 10, 1
  snap.items[91102][6], snap.items[91102][7], snap.items[91102][8] = 2, 12, 5
  snap.items[91105] = { 4, 90, 2, 500, nil, 9, 3, 0 }
  NS.Market.Invalidate()
end
SERVERTIME = now + 3600
Fire("TRADE_SKILL_SHOW"); RunTimers()
NS.RefreshProfessions()
NS.db.tourDone = true
NS.db.introSeen = true
-- a ready-made stock in the bags so "(have 4)" shows
BAGS = { [91002] = 20, [91004] = 4, [91210] = 4 }
NS.Prices.ClearCache()
'''

# ---------------------------------------------------------------------------------------------------------
# Frame tree dump (Lua -> JSON)

DUMP = r'''
local function hasHighlight(f)
  if f._highlight ~= nil then return true end
  for _, c in ipairs(f._children) do
    if c._kind == "Texture" and c._layer == "HIGHLIGHT" then return true end
  end
  return false
end
function PreviewDump()
  local ids = {}
  for i, f in ipairs(ALL) do ids[f] = i end
  local out = {}
  for i, f in ipairs(ALL) do
    local pts = {}
    for _, p in ipairs(f._points) do
      local e = { point = p[1] }
      local a2 = p[2]
      if type(a2) == "table" then e.rel = ids[a2]; e.relPoint = p[3]; e.x = p[4]; e.y = p[5]
      elseif type(a2) == "string" then e.relPoint = a2; e.x = p[3]; e.y = p[4]
      else e.x = p[2]; e.y = p[3] end
      pts[#pts + 1] = e
    end
    local ap = f._allPoints
    if type(ap) == "table" then ap = ids[ap] end
    local scripts = {}
    for k in pairs(f._scripts) do scripts[#scripts + 1] = k end
    out[i] = { id = i, kind = f._kind, name = f._name, parent = f._parent and ids[f._parent] or nil,
      shown = f._shown, points = pts, allPoints = ap, w = f._w, h = f._h, strata = f._strata, level = f._level,
      font = type(f._font) == "string" and f._font or nil, text = f._text, justifyH = f._justifyH, justifyV = f._justifyV,
      wrap = f._wrap, textColor = f._textColor, color = f._color, texture = type(f._texture) ~= "table" and f._texture or nil,
      atlas = f._atlas, vertex = f._vertex, alpha = f._alpha, template = f._template, layer = f._layer,
      enabled = f._enabled, checked = f._checked, scripts = scripts, hasData = f.data ~= nil,
      isRow = f.cells ~= nil, mouse = f:IsMouseEnabled() and true or false, clicks = f._clicks, highlight = hasHighlight(f),
      clicksDecl = f.craftRankClicks, proxy = f.craftRankProxy and ids[f.craftRankProxy] or nil, link = f.craftRankLink and true or false,
      tipOnHover = f.craftRankTip and true or false }
  end
  return out
end
-- The open context menu (tests/wow_mock.lua MENU): owner frame id and the entries.
function PreviewMenu()
  if not MENU then return nil end
  local ids = {}
  for i, f in ipairs(ALL) do ids[f] = i end
  local es = {}
  for i, e in ipairs(MENU.entries) do
    local tip = nil
    if e.tooltip then
      TIPDATA = {}; TIPLINES = {}
      pcall(e.tooltip, GameTooltip)
      tip = table.concat(TIPLINES, " ")
    end
    es[i] = { kind = e.kind, text = e.text, enabled = e.enabled, why = tip }
  end
  return { owner = ids[MENU.owner], entries = es }
end
-- The frames drawn in their hover state: the tooltip owner and the row it stands for.
function PreviewHover()
  local ids, out = {}, {}
  for i, f in ipairs(ALL) do ids[f] = i end
  local o = TIPOWNER_FRAME
  if o then
    out[#out + 1] = ids[o]
    if o.craftRankProxy then out[#out + 1] = ids[o.craftRankProxy] end
  end
  if MENU and MENU.owner then out[#out + 1] = ids[MENU.owner] end
  return out
end
function PreviewTip()
  local out = {}
  for i, l in ipairs(TIPDATA) do out[i] = { l = l.l, r = l.r, c = l.c, rc = l.rc, wrap = l.wrap, header = l.header } end
  return out
end
'''


def lua_to_py(v):
    """Converts a lupa table to Python (sequences to lists, the rest to dicts)."""
    if hasattr(v, "items") and not isinstance(v, (str, bytes)):
        keys = list(v.keys())
        if keys and all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
            return [lua_to_py(v[k]) for k in sorted(keys)]
        return {str(k): lua_to_py(x) for k, x in v.items()}
    return v


# ---------------------------------------------------------------------------------------------------------
# Text: color codes, measuring

_fonts = {}


def pil_font(size, bold=False):
    from PIL import ImageFont
    key = (round(size * 4), bold)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(FONT_FILE_BOLD if bold else FONT_FILE, key[0])
    return _fonts[key]


def parse_text(text, base):
    """Splits WoW markup into runs: ("text", str, rgb) or ("icon", w, h, kind). base is the default color."""
    runs = []
    color = base
    i = 0
    buf = []

    def flush():
        if buf:
            runs.append(("text", "".join(buf), color))
            buf.clear()

    n = len(text)
    while i < n:
        c = text[i]
        if c == "\n":
            flush(); runs.append(("br",)); i += 1; continue
        if c == "\r" or (ord(c) < 32 and c != "\t"):
            i += 1; continue
        if c == "|" and i + 1 < n:
            d = text[i + 1]
            if d == "|":
                buf.append("|"); i += 2; continue
            if d == "n":
                flush(); runs.append(("br",)); i += 2; continue
            if d == "c" and i + 10 <= n:
                flush()
                h = text[i + 2:i + 10]
                try:
                    color = (int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, int(h[6:8], 16) / 255)
                except ValueError:
                    pass
                i += 10; continue
            if d == "r":
                flush(); color = base; i += 2; continue
            if d == "T":
                j = text.find("|t", i)
                if j > 0:
                    flush()
                    parts = text[i + 2:j].split(":")
                    size = 14
                    try:
                        size = int(parts[1]) or 14
                    except (IndexError, ValueError):
                        pass
                    runs.append(("icon", size, size, "tex")); i = j + 2; continue
            if d == "A":
                j = text.find("|a", i)
                if j > 0:
                    flush()
                    parts = text[i + 3:j].split(":")
                    size = 12
                    try:
                        size = int(parts[1])
                    except (IndexError, ValueError):
                        pass
                    runs.append(("icon", size, size, parts[0])); i = j + 2; continue
            if d == "H":
                j = text.find("|h", i + 2)
                if j > 0:
                    i = j + 2; continue
            if d == "h":
                i += 2; continue
        buf.append(c); i += 1
    flush()
    return runs


def run_width(runs, size, bold=False):
    f = pil_font(size * FONT_SCALE, bold)
    w = 0.0
    for r in runs:
        if r[0] == "text":
            w += f.getlength(r[1]) / 4
        elif r[0] == "icon":
            w += r[1]
    return w


def lines_of(runs):
    out, cur = [], []
    for r in runs:
        if r[0] == "br":
            out.append(cur); cur = []
        else:
            cur.append(r)
    out.append(cur)
    return out


def wrap_lines(runs, size, width, bold=False):
    """Greedy word wrap. Returns a list of run lists."""
    result = []
    for line in lines_of(runs):
        # tokens keep their color
        tokens = []
        for r in line:
            if r[0] == "text":
                for part in re.findall(r"\S+\s*|\s+", r[1]):
                    tokens.append(("text", part, r[2]))
            else:
                tokens.append(r)
        cur, curw = [], 0.0
        for t in tokens:
            tw = run_width([t], size, bold)
            if cur and curw + tw > width + 0.5 and (t[0] != "text" or t[1].strip()):
                result.append(cur); cur, curw = [], 0.0
            cur.append(t); curw += tw
        result.append(cur)
    return result


def rgb(c, a=1.0):
    return "rgba(%d,%d,%d,%.3f)" % (round(c[0] * 255), round(c[1] * 255), round(c[2] * 255), a)


# ---------------------------------------------------------------------------------------------------------
# Layout


class Layout:
    def __init__(self, nodes, root_ids=None):
        self.nodes = {n["id"]: n for n in nodes}
        self.kids = {}
        for n in nodes:
            self.kids.setdefault(n.get("parent"), []).append(n["id"])
        self.memo = {}
        self.uiparent = next((n["id"] for n in nodes if n.get("name") == "UIParent"), None)
        self.busy = set()

    WINDOWS = ("CraftRankFrame", "CraftRankShopFrame", "CraftRankSettingsFrame", "CraftRankOptionsFrame")

    def window_of(self, nid):
        """The window a node belongs to: the nearest ancestor that is a CraftRank window (attached panels count
        as windows of their own: they sit beside the main window on purpose)."""
        while nid is not None:
            n = self.nodes[nid]
            if n.get("name") in self.WINDOWS or n.get("parent") in (None, self.uiparent):
                return nid
            nid = n.get("parent")
        return None

    def parent_of(self, nid):
        return self.nodes[nid].get("parent")

    def visible(self, nid):
        while nid is not None:
            n = self.nodes[nid]
            if not n["shown"]:
                return False
            nid = n.get("parent")
        return True

    def font_of(self, n):
        font = n.get("font")
        par = self.nodes.get(n.get("parent")) if n.get("parent") else None
        if font is None and par and "SearchBoxTemplate" in (par.get("template") or "") and n["kind"] == "FontString":
            return 10, GREY
        if font in FONTS:
            size, color = FONTS[font]
        elif n["kind"] in ("Button",):
            size, color = FONTS["GameFontNormal"]
        elif n["kind"] == "EditBox":
            size, color = 12, WHITE
        else:
            size, color = 12, WHITE
        if n.get("textColor"):
            tc = n["textColor"]
            color = tuple(tc[:3]) if isinstance(tc, list) and len(tc) >= 3 else tuple(float(v) for v in tc.values())[:3]
        return size, color

    def own_text_size(self, n):
        size, color = self.font_of(n)
        runs = parse_text(n.get("text") or "", color)
        return runs, size

    def rect(self, nid):
        if nid in self.memo:
            return self.memo[nid]
        if nid in self.busy:
            return (0, 0, 0, 0)
        self.busy.add(nid)
        r = self._rect(nid)
        self.busy.discard(nid)
        self.memo[nid] = r
        return r

    def _rect(self, nid):
        n = self.nodes[nid]
        if nid == self.uiparent or n.get("parent") is None:
            return (0.0, 0.0, float(SCREEN_W), float(SCREEN_H))
        parent = n["parent"]
        pr = self.rect(parent)
        pts = n.get("points") or []
        w, h = n.get("w") or 0, n.get("h") or 0
        ap = n.get("allPoints")
        if ap and not pts:
            base = pr if ap is True else self.rect(ap)
            return base
        L = R = T = B = CX = CY = None
        for p in pts:
            relid = p.get("rel") or parent
            rr = self.rect(relid)
            point = p["point"]
            rp = p.get("relPoint") or point
            ax = self._ax(rr, rp) + (p.get("x") or 0)
            ay = self._ay(rr, rp) - (p.get("y") or 0)
            hx, vy = self._parts(point)
            if hx == "L": L = ax
            elif hx == "R": R = ax
            else: CX = ax
            if vy == "T": T = ay
            elif vy == "B": B = ay
            else: CY = ay
        # sizes
        if w <= 0 and L is not None and R is not None:
            w = R - L
        if h <= 0 and T is not None and B is not None:
            h = B - T
        runs = None
        if is_panel_tab(n.get("template")):
            # Blizzard's tab: 32 high, as wide as its text plus 20 (PanelTemplates_TabResize)
            runs, size = self.own_text_size(n)
            if w <= 0:
                w = max([run_width(r, 10) for r in lines_of(runs)] or [0]) + 20
            if h <= 0:
                h = 32
        if n["kind"] == "FontString":
            runs, size = self.own_text_size(n)
            if w <= 0:
                w = max(run_width(r, size) for r in [rr_ for rr_ in [x for x in lines_of(runs)]]) if runs else 0
            if h <= 0:
                if n.get("wrap") is not False and w > 0:
                    nl = len(wrap_lines(runs, size, w))
                else:
                    nl = len(lines_of(runs))
                h = max(1, nl) * (size * 1.2)
        if L is not None: left = L
        elif R is not None: left = R - w
        elif CX is not None: left = CX - w / 2
        else: left = pr[0]
        if T is not None: top = T
        elif B is not None: top = B - h
        elif CY is not None: top = CY - h / 2
        else: top = pr[1]
        return (left, top, w, h)

    @staticmethod
    def _parts(point):
        hx = "L" if "LEFT" in point else ("R" if "RIGHT" in point else "C")
        vy = "T" if "TOP" in point else ("B" if "BOTTOM" in point else "M")
        return hx, vy

    def _ax(self, r, point):
        hx, _ = self._parts(point)
        return r[0] if hx == "L" else (r[0] + r[2] if hx == "R" else r[0] + r[2] / 2)

    def _ay(self, r, point):
        _, vy = self._parts(point)
        return r[1] if vy == "T" else (r[1] + r[3] if vy == "B" else r[1] + r[3] / 2)


# ---------------------------------------------------------------------------------------------------------
# Painting


class Page:
    def __init__(self, title):
        self.title = title
        self.items = []  # html fragments in paint order
        self.problems = []
        self.text_boxes = []  # (root, label, rect) for the overlap check

    def add(self, s):
        self.items.append(s)

    def problem(self, kind, msg, rect=None):
        self.problems.append({"kind": kind, "msg": msg, "rect": rect})
        if rect:
            colors = {"overflow": "#ff2020", "outside": "#ff9a1f", "overlap": "#ffe020"}
            x, y, w, h = rect
            self.add('<div class="prob" style="left:%.1fpx;top:%.1fpx;width:%.1fpx;height:%.1fpx;outline:1px solid %s"></div>'
                     % (x - 0.5, y - 0.5, max(w, 2) + 1, max(h, 2) + 1, colors[kind]))


def esc(s):
    return html.escape(s, quote=True)


def text_html(lines, size, justify, bold=False, line_h=None):
    """HTML for already split lines (each a run list)."""
    out = []
    for line in lines:
        spans = []
        for r in line:
            if r[0] == "text":
                spans.append('<span style="color:%s">%s</span>' % (rgb(r[2]), esc(r[1]).replace(" ", "&nbsp;") if r[1].strip() == "" else esc(r[1])))
            elif r[0] == "icon":
                kind = r[3]
                if "checkmark" in kind:
                    spans.append('<span class="mark" style="color:#40ff40;width:%dpx">&#10003;</span>' % r[1])
                elif "clock" in kind:
                    spans.append('<span class="mark" style="color:#9ec7ff;width:%dpx">&#9719;</span>' % r[1])
                else:
                    spans.append('<span class="icon" style="width:%dpx;height:%dpx"></span>' % (r[1], r[2]))
        out.append("<div class=\"ln\" style=\"height:%.1fpx\">%s</div>" % (line_h or size * 1.2, "".join(spans) or "&nbsp;"))
    return "".join(out)


def paint_text(page, L, n, rect, label, root, runs=None, size=None, color=None, justify="LEFT", wrap=True,
               vjust="MIDDLE", bold=False, check_overflow=True, box_w=None):
    x, y, w, h = rect
    if runs is None:
        runs, size_ = L.own_text_size(n)
        size = size_
    if not any(r[0] != "br" and (r[0] != "text" or r[1]) for r in runs):
        return
    fs = size * FONT_SCALE
    if wrap and w > 0:
        lines = wrap_lines(runs, size, w, bold)
    else:
        lines = lines_of(runs)
    widths = [run_width(ln, size, bold) for ln in lines]
    tw = max(widths) if widths else 0
    lh = size * 1.2
    th = lh * len(lines)
    # overflow checks
    if check_overflow:
        if not wrap and w > 0 and tw > w + 0.5:
            page.problem("overflow", "text wider than its box (%.0f > %.0f px): %s" % (tw, w, label), (x, y, w, h))
        elif wrap and h > 0 and n.get("h") and th > h + 1.5:
            page.problem("overflow", "wrapped text taller than its box (%.0f > %.0f px): %s" % (th, h, label), (x, y, w, h))
    # visual text box for the overlap check
    vw = min(tw, w) if w > 0 and not wrap else tw
    if justify == "RIGHT": vx = x + w - vw
    elif justify == "CENTER": vx = x + (w - vw) / 2
    else: vx = x
    if vjust == "TOP": vy = y
    elif vjust == "BOTTOM": vy = y + h - th
    else: vy = y + (h - th) / 2
    page.text_boxes.append((root, label, (vx, vy, vw, th)))
    align = {"LEFT": "left", "RIGHT": "right", "CENTER": "center"}.get(justify, "left")
    # the div is as wide as the rect (or the text when the rect has no width)
    bw = w if w > 0 else tw + 2
    page.add('<div class="tx" style="left:%.1fpx;top:%.1fpx;width:%.1fpx;height:%.1fpx;font-size:%.2fpx;text-align:%s;%s">%s</div>'
             % (x, vy, bw, th, fs, align, "font-weight:bold;" if bold else "", text_html(lines, size, justify, bold, lh)))


def panel_style(kind, rect):
    x, y, w, h = rect
    return 'left:%.1fpx;top:%.1fpx;width:%.1fpx;height:%.1fpx' % (x, y, w, h)


def paint_frame(page, L, n, rect, root, label):
    """Draws the template look of a frame (background, border, button face...)."""
    x, y, w, h = rect
    tpl = n.get("template") or ""
    st = panel_style(n["kind"], rect)
    if n.get("name") == "CraftRankOptionsFrame":
        page.add('<div class="panel" style="%s"></div>' % st)  # Blizzard's settings window around the page
        return
    if "BasicFrameTemplate" in tpl:
        page.add('<div class="panel" style="%s"></div>' % st)
        page.add('<div class="inset" style="left:%.1fpx;top:%.1fpx;width:%.1fpx;height:%.1fpx"></div>' % (x + 6, y + 26, w - 12, h - 32))
        page.add('<div class="titlebar" style="left:%.1fpx;top:%.1fpx;width:%.1fpx;height:22px"></div>' % (x + 3, y + 3, w - 6))
        page.add('<div class="closebtn" style="left:%.1fpx;top:%.1fpx">x</div>' % (x + w - 24, y + 3))
    elif is_panel_tab(tpl):
        sel = n.get("enabled") is False  # the selected tab is the disabled one
        page.add('<div class="tab%s" style="%s"></div>' % (" sel" if sel else "", st))
    elif "UIPanelButtonTemplate" in tpl:
        dis = n.get("enabled") is False
        page.add('<div class="btn%s" style="%s"></div>' % (" dis" if dis else "", st))
    elif "InputBoxTemplate" in tpl or "SearchBoxTemplate" in tpl:
        page.add('<div class="edit" style="%s"></div>' % st)
    elif "UICheckButtonTemplate" in tpl:
        page.add('<div class="check" style="%s">%s</div>' % (st, "&#10003;" if n.get("checked") else ""))
    elif "WowStyle1DropdownTemplate" in tpl or n["kind"] == "DropdownButton":
        par = L.nodes.get(n.get("parent")) or {}
        dd_label = "Tailoring (yours)" if par.get("name") == "CraftRankLevelPanel" else "All professions"  # the selected entry of the Leveling tab's profession menu
        page.add('<div class="dd" style="%s"></div>' % st)
        page.add('<div class="ddarrow" style="left:%.1fpx;top:%.1fpx">v</div>' % (x + w - 16, y + 2))
        page.add('<div class="tx" style="left:%.1fpx;top:%.1fpx;width:%.1fpx;height:%.1fpx;font-size:%.1fpx;line-height:%.1fpx;color:#fff">%s</div>' % (x + 8, y, w - 24, h, 12 * FONT_SCALE, h, dd_label))
    elif n["kind"] == "Slider":
        page.add('<div class="slider" style="%s"></div>' % st)


def check_outside(page, L, nid, rect, label, region=False):
    n = L.nodes[nid]
    if rect[2] <= 0 or rect[3] <= 0:
        return
    if is_panel_tab(n.get("template")):
        return  # tabs hang below the window on purpose
    if n.get("name") in ("CraftRankAHButton", "CraftRankAHTab", "CraftRankAHTabHolder", "LibAHTabRoot"):
        return  # so does the plain button that replaces the tab when the row is crowded
    win = L.window_of(nid)
    if rect[0] < -1 or rect[1] < -1 or rect[0] + rect[2] > SCREEN_W + 1 or rect[1] + rect[3] > SCREEN_H + 1:
        page.problem("outside", "%s is outside the screen" % label, rect)
        return
    if win is None or win == nid:
        return
    wr = L.rect(win)
    tol = 1.5
    if n.get("name") and "Scroll" in n["name"]:
        return
    if n["kind"] in ("Slider",) or (n.get("parent") is not None and "Scroll" in (L.nodes[n["parent"]].get("name") or "")):
        return
    if rect[0] < wr[0] - tol or rect[1] < wr[1] - tol or rect[0] + rect[2] > wr[0] + wr[2] + tol or rect[1] + rect[3] > wr[1] + wr[3] + tol:
        wn = L.nodes[win]
        page.problem("outside", "%s is outside its window %s" % (label, wn.get("name") or wn["kind"]), rect)



def build_page(title, nodes, roots, tip=None, extra=None):
    """Paints the visible tree under `roots` (node ids) and an optional tooltip. Returns a Page."""
    L = Layout(nodes)
    page = Page(title)
    order = []  # (strata, level, seq, node id, root)
    seq = 0
    byid = L.nodes

    def eff(nid):
        n = byid[nid]
        s = n.get("strata")
        lv = n.get("level")
        p = n.get("parent")
        if p is not None and p != L.uiparent:
            ps, pl = eff(p)
        else:
            ps, pl = "MEDIUM", 0
        return (s or ps), (lv if lv is not None else pl + 1)

    frames = []

    def collect(nid, root):
        nonlocal seq
        n = byid[nid]
        if not L.visible(nid):
            return
        if n["kind"] not in ("FontString", "Texture"):
            seq += 1
            s, lv = eff(nid)
            frames.append((STRATA.get(s, 2), lv, seq, nid, root))
        for c in L.kids.get(nid, []):
            collect(c, root)

    for r in roots:
        collect(r, r)
    def wroot(nid): return L.window_of(nid)
    frames.sort(key=lambda t: t[:3])
    for _, _, _, nid, root in frames:
        root = L.window_of(nid)
        n = byid[nid]
        rect = L.rect(nid)
        label = (n.get("name") or n["kind"]) + "#" + str(nid)
        # outside its window / the screen (regions and frames of a window must stay inside the window)
        check_outside(page, L, nid, rect, label)
        if n["kind"] == "FontString" or n["kind"] == "Texture":
            continue
        paint_frame(page, L, n, rect, root, label)
        # own regions in layer order: textures first, then font strings
        regs = [c for c in L.kids.get(nid, []) if byid[c]["kind"] in ("Texture", "FontString") and L.visible(c)]
        regs.sort(key=lambda c: (LAYERS.get(byid[c].get("layer") or ("OVERLAY" if byid[c]["kind"] == "FontString" else "ARTWORK"), 3),
                                 0 if byid[c]["kind"] == "Texture" else 1, c))
        for c in regs:
            cn = byid[c]
            cr = L.rect(c)
            cl = "%s.%s#%d" % (n.get("name") or n["kind"], cn["kind"], c)
            if (cn.get("layer") or "") == "HIGHLIGHT":
                if nid not in HOVER_IDS:
                    continue
            if cn["kind"] == "Texture":
                paint_texture(page, L, cn, cr, n, cl)
            else:
                size, color = L.font_of(cn)
                just = cn.get("justifyH") or "CENTER" if False else (cn.get("justifyH") or "CENTER")
                # FontStrings default to centered horizontally in the game when given a width
                just = cn.get("justifyH") or "CENTER"
                vj = cn.get("justifyV") or "MIDDLE"
                wrap = cn.get("wrap") is not False
                paint_text(page, L, cn, cr, cl, root, justify=just, wrap=wrap, vjust=vj,
                           bold=False)
                check_outside(page, L, c, cr, cl, region=True)
        # the frame's own text (buttons, edit boxes)
        if n["kind"] in ("Button", "EditBox", "CheckButton", "DropdownButton") and (n.get("text") or "") != "" and n["kind"] != "CheckButton":
            tpl = n.get("template") or ""
            runs, size = L.own_text_size(n)
            if n["kind"] == "Button":
                dis = n.get("enabled") is False
                color = GREY if dis else GOLD
                runs = parse_text(n.get("text") or "", color)
                if is_panel_tab(tpl):
                    runs = parse_text(n.get("text") or "", WHITE if dis else GOLD)
                    paint_text(page, L, n, (rect[0], rect[1] + (-1 if dis else 3), rect[2], rect[3] - 6), label + " text", root, runs=runs, size=10, justify="CENTER", wrap=False)
                elif "UIPanelButtonTemplate" in tpl:
                    inner = (rect[0] + 6, rect[1], rect[2] - 12, rect[3])
                    paint_text(page, L, n, inner, label + " text", root, runs=runs, size=12, justify="CENTER", wrap=False)
                else:
                    paint_text(page, L, n, rect, label + " text", root, runs=runs, size=size, justify="CENTER", wrap=False)
            else:
                inner = (rect[0] + 8, rect[1], rect[2] - 16, rect[3])
                paint_text(page, L, n, inner, label + " text", root, runs=parse_text(n["text"], WHITE), size=12, justify="LEFT", wrap=False)
    # overlap check: text of the same window root
    boxes = page.text_boxes
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if a[0] != b[0]:
                continue
            ax, ay, aw, ah = a[2]
            bx, by, bw, bh = b[2]
            ox = min(ax + aw, bx + bw) - max(ax, bx)
            oy = min(ay + ah, by + bh) - max(ay, by)
            if ox > 3 and oy > 3:
                page.problem("overlap", "text overlaps text: %s / %s" % (a[1], b[1]), (max(ax, bx), max(ay, by), ox, oy))
    # buttons that touch or overlap each other (the faces, not the text)
    btns = [(nid, L.rect(nid)) for _, _, _, nid, _ in frames if byid[nid]["kind"] == "Button" and "UIPanelButtonTemplate" in (byid[nid].get("template") or "")]
    for i in range(len(btns)):
        for j in range(i + 1, len(btns)):
            (ia, a), (ib, b) = btns[i], btns[j]
            if L.window_of(ia) != L.window_of(ib):
                continue
            ox = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
            oy = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
            if ox > 1 and oy > 1:
                page.problem("overlap", "buttons overlap: %s (%s) / %s (%s)" % (
                    byid[ia].get("text"), ia, byid[ib].get("text"), ib), (max(a[0], b[0]), max(a[1], b[1]), ox, oy))
    if tip:
        paint_tooltip(page, tip)
    if extra:
        extra(page)
    return page, L


def paint_texture(page, L, n, rect, owner, label):
    x, y, w, h = rect
    if w <= 0 or h <= 0:
        return
    if n.get("color"):
        c = n["color"]
        if isinstance(c, dict):
            c = [c[k] for k in sorted(c, key=int)]
        a = c[3] if len(c) > 3 and c[3] is not None else 1
        page.add('<div class="tex" style="left:%.1fpx;top:%.1fpx;width:%.1fpx;height:%.1fpx;background:%s"></div>' % (x, y, w, h, rgb(c[:3], a)))
    elif n.get("texture") is not None or n.get("atlas"):
        tid = n.get("texture")
        lab = "" if tid in (None, 1) else esc(str(tid))
        if n.get("atlas") and "sortarrow" in n["atlas"]:
            page.add('<div class="arrow" style="left:%.1fpx;top:%.1fpx;width:%.1fpx;height:%.1fpx"></div>' % (x, y, w, h))
        else:
            page.add('<div class="icon big" style="left:%.1fpx;top:%.1fpx;width:%.1fpx;height:%.1fpx;font-size:6px">%s</div>' % (x, y, w, h, lab))


def paint_tooltip(page, tip, anchor=None):
    """tip: list of {l, r, c, rc, wrap, header}. anchor = (x, y, w, h) of the owner."""
    L_SIZE, size = 12, 12
    lines = []
    maxw = 0.0
    gap = 24
    # layout: a double line is left + gap + right; wrapped lines break at 300px
    for t in tip:
        base_l = tuple(t["c"][:3]) if t.get("c") and t["c"][0] is not None else WHITE
        runs_l = parse_text(t.get("l") or "", base_l)
        if t.get("r") is not None:
            base_r = tuple(t["rc"][:3]) if t.get("rc") and t["rc"][0] is not None else WHITE
            runs_r = parse_text(t["r"], base_r)
            wl, wr = run_width(runs_l, size), run_width(runs_r, size)
            lines.append(("double", runs_l, runs_r, wl, wr))
            maxw = max(maxw, wl + gap + wr)
        else:
            w = run_width(runs_l, size)
            lines.append(("single", runs_l, w, bool(t.get("wrap")), t.get("header")))
            if not t.get("wrap"):
                maxw = max(maxw, w)
    width = min(max(maxw + 4, 160), 420) if maxw else 160
    width = max(width, 200 if any(l[0] == "single" and l[3] for l in lines) else 0)
    body = []
    height = 12
    for ln in lines:
        if ln[0] == "double":
            body.append('<div class="tl dbl" style="height:%dpx"><span class="l">%s</span><span class="r">%s</span></div>'
                        % (size * 1.25, text_html([ln[1]], size, "LEFT", line_h=size * 1.25), text_html([ln[2]], size, "RIGHT", line_h=size * 1.25)))
            height += size * 1.25
        else:
            if ln[3]:
                ls = wrap_lines(ln[1], size, width)
            else:
                ls = [ln[1]]
            sz = size + (2 if ln[4] else 0)
            body.append('<div class="tl" style="%s">%s</div>' % ("font-weight:bold;" if ln[4] else "", text_html(ls, sz, "LEFT", line_h=sz * 1.25)))
            height += len(ls) * sz * 1.25
    ax, ay, aw, ah = anchor if anchor else (SCREEN_W - 420, SCREEN_H - 300, 0, 0)
    x = ax + aw + 6
    if x + width + 20 > SCREEN_W:
        x = max(4, ax - width - 26)
    y = min(max(4, ay), SCREEN_H - height - 14)
    page.add('<div class="tooltip" style="left:%.0fpx;top:%.0fpx;width:%.0fpx;font-size:%.2fpx">%s</div>' % (x, y, width + 16, size * FONT_SCALE, "".join(body)))
    if x + width + 14 > SCREEN_W or y + height + 8 > SCREEN_H:
        page.problem("outside", "tooltip leaves the screen", (x, y, width + 14, height + 8))
    # nothing more: tooltips are drawn last


def paint_menu(page, menu, anchor=None):
    """The context menu (Blizzard's menu look: dark panel, gold title, grey disabled entries) beside its owner."""
    size, row_h = 12, 18
    entries = menu["entries"]
    widest = 0
    for e in entries:
        if e["kind"] == "divider":
            continue
        widest = max(widest, run_width(parse_text(e.get("text") or "", WHITE), size) + (16 if e["kind"] == "checkbox" else 0))
    width = max(150, widest + 28)
    height = 8 + sum(7 if e["kind"] == "divider" else row_h for e in entries)
    ax, ay, aw, ah = anchor if anchor else (SCREEN_W / 2, SCREEN_H / 2, 0, 0)
    x = min(ax + aw * 0.5, SCREEN_W - width - 6)
    y = min(ay + ah * 0.6, SCREEN_H - height - 6)
    body = []
    for e in entries:
        if e["kind"] == "divider":
            body.append('<div style="position:relative!important;height:7px"><div style="left:6px;right:6px;top:3px;height:1px;background:#555"></div></div>')
            continue
        if e["kind"] == "title":
            col, txt = "#ffd100", e.get("text") or ""
        else:
            col = "#ffffff" if e.get("enabled") else "#7a7a7a"
            txt = esc(e.get("text") or "")
        body.append('<div class="mi" style="color:%s;height:%dpx;line-height:%dpx">%s</div>' % (col, row_h, row_h, txt if e["kind"] == "title" else txt))
    page.add('<div class="menu" style="left:%.0fpx;top:%.0fpx;width:%.0fpx;font-size:%.2fpx">%s</div>' % (x, y, width, size * FONT_SCALE, "".join(body)))
    if x + width > SCREEN_W or y + height > SCREEN_H:
        page.problem("outside", "context menu leaves the screen", (x, y, width, height))
    for e in entries:
        if e["kind"] == "button" and not e.get("enabled") and not e.get("why"):
            page.problem("overlap", "disabled menu entry %r has no tooltip that says why" % e.get("text"), (x, y, width, height))


CSS = """
body{margin:0;background:#101418}
#screen{position:relative;width:%dpx;height:%dpx;overflow:hidden;background:linear-gradient(135deg,#1c2a1f 0%%,#232a36 55%%,#1a1d26 100%%);font-family:'Friz Quadrata TT','DejaVu Serif',serif}
#screen div{position:absolute;box-sizing:border-box}
.panel{background:rgba(14,14,20,.94);border:2px solid #8a7440;border-radius:3px;box-shadow:0 0 8px #000}
.titlebar{background:linear-gradient(#3b3524,#201d14)}
.inset{background:rgba(0,0,0,.38);border:1px solid #3a3320}
.closebtn{width:20px;height:18px;background:#5a1a1a;border:1px solid #a08040;color:#ffd100;font-size:11px;text-align:center;line-height:16px}
.btn{background:linear-gradient(#7a2222,#3c0d0d);border:1px solid #b09040;border-radius:3px}
.tab{background:linear-gradient(#1c1810,#0d0b07);border:1px solid #6b5a30;border-top:none;border-radius:0 0 6px 6px}
.tab.sel{background:linear-gradient(#3b3524,#26211a);border-color:#a08040}
.btn.dis{background:linear-gradient(#3a3a3a,#222);border-color:#555}
.edit{background:rgba(0,0,0,.55);border:1px solid #6b6b6b;border-radius:2px}
.check{background:rgba(0,0,0,.6);border:1px solid #b09040;color:#ffd100;font-size:16px;text-align:center;line-height:22px;transform:scale(.8)}
.dd{background:linear-gradient(#262626,#161616);border:1px solid #6b6b6b;border-radius:3px}
.ddarrow{color:#ffd100;font-size:10px;width:12px}
.slider{background:rgba(255,255,255,.06);border-left:1px solid #444}
.tex{}
.arrow{background:#ffd100;clip-path:polygon(0 0,100%% 0,50%% 100%%)}
.icon{display:inline-block;vertical-align:middle;background:#6a6a6a;border:1px solid #222;color:#fff;overflow:hidden;line-height:1.1;text-align:center}
.icon.big{position:absolute;color:#ddd}
.mark{display:inline-block;text-align:center;font-weight:bold}
.tx{white-space:nowrap;overflow:visible;pointer-events:none}
.tx .ln{white-space:nowrap}
#screen .ln,#screen .tl,#screen .tl span{position:relative!important}
.menu{background:rgba(12,12,18,.97);border:1px solid #8a8a8a;border-radius:4px;padding:4px 0;box-shadow:0 0 8px #000}
.menu .mi{position:relative!important;padding:0 12px;white-space:nowrap}
.tooltip{background:rgba(10,10,32,.96);border:1px solid #9a9a9a;border-radius:4px;padding:6px 8px;color:#fff;box-shadow:0 0 6px #000}
.tl{position:relative!important}
.tl.dbl{display:flex;justify-content:space-between;gap:24px;white-space:nowrap}
.tl.dbl span{position:relative!important}
.tl .ln{position:relative!important}
.prob{pointer-events:none;z-index:50}
.chat{background:rgba(0,0,0,.6);border:1px solid #444;color:#fff;font-family:'DejaVu Sans',sans-serif;padding:6px}
.chat .ln{position:relative!important;white-space:nowrap}
.caption{position:absolute;left:10px;bottom:6px;color:#9aa;font:11px monospace}
"""


def write_html(page, path, title, caption=""):
    css = CSS % (SCREEN_W, SCREEN_H)
    doc = "<!doctype html><html><head><meta charset='utf-8'><title>%s</title><style>%s</style></head><body><div id='screen'>%s<div class='caption'>%s</div></div></body></html>" % (
        esc(title), css, "".join(page.items), esc(caption))
    with open(path, "w") as f:
        f.write(doc)


# ---------------------------------------------------------------------------------------------------------
# Driving the addon


def new_world():
    L = mockenv.load()
    L.execute(DUMP)
    L.execute(SAMPLE)
    return L


def new_fresh_world():
    """A brand-new user: no saved variables, no scan, nothing read yet (the first-open states)."""
    L = mockenv.load()
    L.execute(DUMP)
    L.execute(FRESH)
    return L


def dump(L):
    return lua_to_py(L.eval("PreviewDump()"))


def tip_of(L):
    t = lua_to_py(L.eval("PreviewTip()"))
    return t if isinstance(t, list) else []


def rect_of_owner(L, nodes_layout):
    idx = L.eval("(function() for i, f in ipairs(ALL) do if f == TIPOWNER_FRAME then return i end end end)()")
    return nodes_layout.rect(idx) if idx else None


def top_roots(nodes, names):
    out = []
    for n in nodes:
        if n.get("name") in names:
            out.append(n["id"])
    return out


# Templates that are Blizzard's panel tab (the auction house ones inherit PanelTabButtonTemplate, checked in
# Blizzard_AuctionHouseUI/Mainline/Blizzard_AuctionHouseTab.xml): drawn and audited like it.
PANEL_TAB_TEMPLATES = ("PanelTabButtonTemplate", "PanelTopTabButtonTemplate", "AuctionHouseFrameTabTemplate",
                       "AuctionHouseFrameDisplayModeTabTemplate")


def is_panel_tab(template):
    return any(t in (template or "") for t in PANEL_TAB_TEMPLATES)


FRESH = r'''
CraftRankDB = nil
CRAFTRANK_RAISE = false
AH = {}; SEEN = {}
AucAdvanced = nil -- no price addon: the first screen of a user who has not scanned anything
PROFESSION = "Blacksmithing"
PROFS = { { name = "Blacksmithing", line = 164, rank = 40, max = 75 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
C_SpellBook = { IsSpellKnown = function() return false end }
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN")
RunTimers()
'''

STATES = []

def fresh(fn):
    fn.fresh = True
    return fn

HOVER_IDS = set()  # frames painted with their HIGHLIGHT textures (set by render_state)


def state(name, doc):
    def deco(fn):
        STATES.append((name, doc, fn))
        return fn
    return deco


def find_row(L, text):
    return L.eval('''(function() for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)) do
      if f.cells.item:GetText():find("%s", 1, true) then return f end end end)()''' % text)


@state("main_crafts", "Main window, Crafts, default sort (profit)")
def s_main(L, ctx):
    L.execute('SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); RunTimers()')
    return {"roots": ["CraftRankFrame"]}


@state("main_sorted_listed", "Main window sorted by Listed (header click)")
def s_sorted(L, ctx):
    L.execute('''SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
      for _, b in ipairs(FindAll(function(x) return x._kind == "Button" and x._scripts.OnClick and x:IsShown() end, CraftRankFrame)) do
        for _, c in ipairs(b._children) do if c._text == "Listed" then b._scripts.OnClick(b) end end
      end''')
    return {"roots": ["CraftRankFrame"]}


@state("row_tooltip", "Row tooltip of a craft")
def s_rowtip(L, ctx):
    L.execute('''SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
      local want
      for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)) do
        if f.data.itemID == 91103 then want = f end
      end
      want = want or FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)[1]
      want._scripts.OnEnter(want)''')
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("row_tooltip_sells", "Row tooltip with the sell-through line (about 4 in 5 sold)")
def s_rowtip_sells(L, ctx):
    L.execute('''SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
      for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)) do
        if f.data.itemID == 91101 then f._scripts.OnEnter(f) end
      end''')
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("row_tooltip_sells_poor", "Row tooltip with a poor sell-through (red) and reposts")
def s_rowtip_sells_poor(L, ctx):
    L.execute('''SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
      for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)) do
        if f.data.itemID == 91102 then f._scripts.OnEnter(f) end
      end''')
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("row_tooltip_unlearned", "Row tooltip of an unlearned craft")
def s_rowtip2(L, ctx):
    L.execute('''SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
      local want
      for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)) do
        if f.data.learned == false then want = want or f end
      end
      if want then want._scripts.OnEnter(want) end''')
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("shopping", "Shopping list of a multi-level craft (AH, vendors, craft steps)")
def s_shop(L, ctx):
    L.execute('''SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
      local row
      for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)) do
        if f.data.itemID == 91102 then row = f end
      end
      row = row or FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)[1]
      row:Click("LeftButton")
      CraftRankShopFrame.box:SetText("5"); RunTimers()''')
    return {"roots": ["CraftRankFrame"]}


@state("shopping_ah_open", "Shopping list with the auction house open")
def s_shop_ah(L, ctx):
    L.execute('''AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame"); Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show()
      SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
      local row
      for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)) do
        if f.data.itemID == 91104 then row = f end
      end
      row = row or FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)[1]
      row:Click("LeftButton")
      CraftRankShopFrame.box:SetText("3"); RunTimers()''')
    return {"roots": ["CraftRankFrame"]}


@state("shopping_learn_first", "Shopping list of an unlearned craft (Learn first)")
def s_shop_learn(L, ctx):
    L.execute('''NS.db.settings.minListed = 0; SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
      local row
      for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)) do
        if f.data.learned == false and f.data.itemID == 2307 then row = f end
      end
      if row then row:Click("LeftButton"); RunTimers() end''')
    return {"roots": ["CraftRankFrame"]}


@state("item_tooltip", "Item tooltip (two lines)")
def s_item(L, ctx):
    L.execute('''TIPDATA = {}; TIPLINES = {}; TIPOWNER = nil
      GameTooltip:SetOwner(UIParent); TIPDATA = {}
      GameTooltip:SetItemByID(91011)
      NS.InvalidateTipCache()
      POSTCALLS[Enum.TooltipDataType.Item](GameTooltip, { id = 91011 })''')
    return {"roots": [], "tip": True, "plain_tip_item": True}


@state("item_tooltip_sells", "Item tooltip: the Sells line next to Listed (an item that is no craft)")
def s_item_sells(L, ctx):
    L.execute('''GameTooltip:SetOwner(UIParent); TIPDATA = {}
      GameTooltip:SetItemByID(91105)
      NS.InvalidateTipCache()
      POSTCALLS[Enum.TooltipDataType.Item](GameTooltip, { id = 91105 })''')
    return {"roots": [], "tip": True, "plain_tip_item": True}


@state("item_tooltip_sells_cut", "Item tooltip of a craft: Craft and Listed fill the two lines, Sells needs Shift")
def s_item_sells_cut(L, ctx):
    L.execute('''GameTooltip:SetOwner(UIParent); TIPDATA = {}
      GameTooltip:SetItemByID(91101)
      NS.InvalidateTipCache()
      POSTCALLS[Enum.TooltipDataType.Item](GameTooltip, { id = 91101 })''')
    return {"roots": [], "tip": True, "plain_tip_item": True}


@state("item_tooltip_shift", "Item tooltip with Shift held (every candidate line)")
def s_item_shift(L, ctx):
    L.execute('''IsShiftKeyDown = function() return true end
      GameTooltip:SetOwner(UIParent); TIPDATA = {}
      GameTooltip:SetItemByID(91011)
      NS.InvalidateTipCache()
      POSTCALLS[Enum.TooltipDataType.Item](GameTooltip, { id = 91011 })
      IsShiftKeyDown = function() return false end''')
    return {"roots": [], "tip": True, "plain_tip_item": True}


@state("item_tooltip_vendor", "Item tooltip of a vendor item")
def s_item_vendor(L, ctx):
    L.execute('''GameTooltip:SetOwner(UIParent); TIPDATA = {}
      GameTooltip:SetItemByID(91007)
      NS.InvalidateTipCache()
      POSTCALLS[Enum.TooltipDataType.Item](GameTooltip, { id = 91007 })''')
    return {"roots": [], "tip": True, "plain_tip_item": True}


TOUR_ROOTS = ["CraftRankFrame", "CraftRankTourGlow1", "CraftRankTourGlow2", "CraftRankTourArrow", "CraftRankTour"]


def tour_at(title):
    """Opens the window, starts the tour and clicks Next until the step with this title is shown."""
    return '''SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); NS.Tour.Start()
      for _ = 1, 12 do
        if CraftRankTour.title._text == "%s" then break end
        CraftRankTour.next:Click("LeftButton")
      end
      assert(CraftRankTour.title._text == "%s", "no tour step %s")
      RunTimers()''' % (title, title, title)


@state("tour_welcome", "Guided tour, step 1: welcome (new users get it on the first window open)")
def s_tour_welcome(L, ctx):
    L.execute(tour_at("Welcome to CraftRank"))
    return {"roots": TOUR_ROOTS}


@state("tour_min_listed", "Guided tour: Listed and Min listed (few listed usually means few buyers)")
def s_tour_listed(L, ctx):
    L.execute(tour_at("Listed and Min listed"))
    return {"roots": TOUR_ROOTS}


@state("tour_shopping", "Guided tour: the shopping list (opened by the tour)")
def s_tour_shopping(L, ctx):
    L.execute(tour_at("Shopping list"))
    return {"roots": TOUR_ROOTS}


@state("tour_final", "Guided tour, last step: options, minimap button, commands, replay with ?")
def s_tour_final(L, ctx):
    L.execute(tour_at("That is it"))
    # the mock minimap has no position: put its button where the real one sits, top right
    L.execute('''if CraftRankMinimapButton then CraftRankMinimapButton._points = { { "TOPRIGHT", UIParent, "TOPRIGHT", -60, -60 } }; CraftRankMinimapButton:SetSize(31, 31) end''')
    return {"roots": TOUR_ROOTS}


# ---- First open of each tab by a brand-new user (before any scan): what the first impression is
FIRST_PROFESSION_OPEN = "Fire('TRADE_SKILL_SHOW'); RunTimers(); NS.db.tourDone = true; "


@state("first_login_chat", "A new user at login: the chat lines")
@fresh
def s_first_chat(L, ctx):
    return {"roots": [], "chat": True}


@state("first_crafts_empty", "First open, Crafts tab: no profession read yet (the user has not opened one)")
@fresh
def s_first_crafts_empty(L, ctx):
    L.execute("NS.db.tourDone = true; SlashCmdList.CRAFTRANK('')")
    return {"roots": ["CraftRankFrame"]}


@state("first_crafts", "First open, Crafts tab: a profession was read, no prices yet")
@fresh
def s_first_crafts(L, ctx):
    L.execute(FIRST_PROFESSION_OPEN + "SlashCmdList.CRAFTRANK('')")
    return {"roots": ["CraftRankFrame"]}


@state("first_crafts_anyway", "First open, Crafts tab: no prices yet, after clicking Show crafts anyway (empty: every craft lacks a price)")
@fresh
def s_first_crafts_anyway(L, ctx):
    L.execute(FIRST_PROFESSION_OPEN + "SlashCmdList.CRAFTRANK(''); NS.tempShow.prices = true; NS.Refilter()")
    return {"roots": ["CraftRankFrame"]}


@state("first_crafts_scanned", "Fresh install after the first scan: only your own profession is listed, no Refresh button, short status line")
@fresh
def s_first_crafts_scanned(L, ctx):
    L.execute(FIRST_PROFESSION_OPEN + """SlashCmdList.CRAFTRANK('')
      local items = {}
      for id, low in pairs({ [1] = 50, [2] = 40, [3] = 300, [4] = 250, [5] = 900 }) do
        items[id] = { n = 600, q = 600, ns = 3, low = low, sellers = { A = 1 } }
      end
      NS.Market.Ingest(items, { [1] = true, [2] = true, [3] = true, [4] = true, [5] = true }, 1000000)
      NS.Prices.ClearCache(); NS.RefreshUI(); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("first_flips", "First open, Vendor flips tab: nothing scanned")
@fresh
def s_first_flips(L, ctx):
    L.execute(FIRST_PROFESSION_OPEN + "NS.db.settings.mode = 'flips'; SlashCmdList.CRAFTRANK('')")
    return {"roots": ["CraftRankFrame"]}


@state("first_level", "First open, Leveling tab: a new Blacksmith, nothing scanned")
@fresh
def s_first_level(L, ctx):
    L.execute(FIRST_PROFESSION_OPEN + "SlashCmdList.CRAFTRANK('level'); RunTimers()")
    return {"roots": ["CraftRankFrame"]}


@state("first_cooldowns", "First open, Cooldowns tab: nothing known")
@fresh
def s_first_cooldowns(L, ctx):
    L.execute(FIRST_PROFESSION_OPEN + "SlashCmdList.CRAFTRANK('cooldowns'); RunTimers()")
    return {"roots": ["CraftRankFrame"]}


# ---- The tour with other windows open (0.24.0): Blizzard panels (character, merchant, the game's settings) that were
# already there, a panel that opens during the tour, the auction house, our own settings panel.
OTHER_WINDOWS = r'''
  local function other(name, title, w, h, point, x, y, strata)
    local f = CreateFrame("Frame", name, UIParent, "BasicFrameTemplateWithInset")
    f:SetSize(w, h)
    f:SetPoint(point, UIParent, point, x, y)
    f:SetFrameStrata(strata or "MEDIUM")
    local t = f:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    t:SetPoint("TOP", 0, -5)
    t:SetText(title)
    f:Show()
    return f
  end
  other("CharacterFrame", "Character", 340, 470, "LEFT", 60, 40)
  other("MerchantFrame", "Merchant", 330, 440, "LEFT", 420, 60)
  other("SettingsPanel", "Options", 520, 400, "CENTER", 300, -140, "HIGH")
'''
OTHER_ROOTS = ["CharacterFrame", "MerchantFrame", "SettingsPanel"]


@state("tour_over_windows", "The tour starts with the character panel, a merchant and the game's options open: the callout is above all of them")
def s_tour_windows(L, ctx):
    L.execute(OTHER_WINDOWS + tour_at("The crafts list"))
    return {"roots": OTHER_ROOTS + TOUR_ROOTS}


@state("tour_panel_opens", "A Blizzard panel opens in the middle of the tour: the window and the callout stay (0.23.0 ended the tour here)")
def s_tour_panel(L, ctx):
    L.execute(tour_at("Listed and Min listed") + OTHER_WINDOWS + "OpenCenterPanel(); RunTimers()")
    return {"roots": OTHER_ROOTS + TOUR_ROOTS}


@state("tour_ah_open", "The tour with the auction house open: the Prices step points at the CraftRank tab")
def s_tour_ah(L, ctx):
    L.execute(AH_API + AH_WINDOW + """
      AuctionHouseFrame:ClearAllPoints(); AuctionHouseFrame:SetPoint("LEFT", UIParent, "LEFT", 10, 20)
      Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers(); NS.AHTab.Ensure()
      SlashCmdList.CRAFTRANK(""); local f = NS.UI.Frame(); f:ClearAllPoints(); f:SetPoint("RIGHT", UIParent, "RIGHT", -10, 0); f:Hide()""" + tour_at("Prices"))
    return {"roots": ["AuctionHouseFrame"] + TOUR_ROOTS}


@state("tour_from_leveling", "The window was on the Leveling tab when the tour started: it switches to Crafts first")
def s_tour_level(L, ctx):
    L.execute(LEVEL_LUA + """SlashCmdList.CRAFTRANK("level"); RunTimers()""" + tour_at("The crafts list"))
    return {"roots": TOUR_ROOTS}


@state("tour_tabs", "Guided tour: the three other tabs in one step")
def s_tour_tabs(L, ctx):
    L.execute(tour_at("More tabs"))
    return {"roots": TOUR_ROOTS}


@state("tour_settings", "Guided tour: the Settings button")
def s_tour_settings(L, ctx):
    L.execute(tour_at("Settings"))
    return {"roots": TOUR_ROOTS}


@state("tour_settings_open", "The tour starts with our settings panel open (the shopping list step takes its place)")
def s_tour_settings_open(L, ctx):
    L.execute("SlashCmdList.CRAFTRANK('settings'); RunTimers()" + tour_at("Shopping list"))
    return {"roots": TOUR_ROOTS}


@state("settings_panel", "Settings panel on the Crafts tab: every checkbox of the old page, the vendor flip and Leveling options")
def s_settings(L, ctx):
    L.execute('SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); CraftRankSettingsButton:Click("LeftButton"); RunTimers()')
    return {"roots": ["CraftRankFrame"]}


@state("settings_panel_level", "Settings panel next to the Leveling tab (learned only, cheapest, budget live here now)")
def s_settings_level(L, ctx):
    L.execute(LEVEL_LUA + """SlashCmdList.CRAFTRANK("level"); RunTimers(); CraftRankSettingsButton:Click("LeftButton"); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("flips_settings_panel", "Settings panel next to Vendor flips (Min profit, Min listed, My continent only)")
def s_settings_flips(L, ctx):
    L.execute('NS.db.settings.mode = "flips"; SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); CraftRankSettingsButton:Click("LeftButton"); RunTimers()')
    return {"roots": ["CraftRankFrame"]}


@state("empty_checklist", "Empty list: the onboarding checklist")
def s_empty(L, ctx):
    L.execute('''for k in pairs(NS.db.chars) do NS.db.chars[k] = nil end
      NS.db.chars[NS.CharKey()] = { recipes = {} }
      NS.db.settings.includeUnlearned = false; NS.db.settings.unlearnedAll = false
      NS.db.tourDone = true
      AH = {}; NS.Prices.ClearCache()
      SlashCmdList.CRAFTRANK(""); NS.RefreshUI()''')
    return {"roots": ["CraftRankFrame"]}


def click_header(title):
    return '''for _, b in ipairs(FindAll(function(x) return x._kind == "Button" and x._scripts.OnClick and x:IsShown() end, CraftRankFrame)) do
        for _, c in ipairs(b._children) do if c._text == "%s" and b.arrow then b._scripts.OnClick(b) end end
      end''' % title


@state("flips_tab", "Vendor flips tab, default sort (profit); vendors of the other faction never show")
def s_flips(L, ctx):
    L.execute('SlashCmdList.CRAFTRANK(""); CraftRankFrameTab2:Click(); RunTimers()')
    return {"roots": ["CraftRankFrame"]}


@state("flips_sorted_distance", "Vendor flips tab sorted by Distance (header click)")
def s_flips_dist(L, ctx):
    L.execute('SlashCmdList.CRAFTRANK(""); CraftRankFrameTab2:Click(); RunTimers()\n' + click_header("Distance"))
    return {"roots": ["CraftRankFrame"]}


@state("flips_filtered", "Vendor flips tab: Min profit 1s50c, Min listed 20")
def s_flips_filtered(L, ctx):
    L.execute('''SlashCmdList.CRAFTRANK(""); CraftRankFrameTab2:Click()
      local s = NS.db.settings
      s.flipMinProfit = 150; s.flipMinListed = 20
      NS.RefreshUI(true); RunTimers()''')
    return {"roots": ["CraftRankFrame"]}


@state("flips_tooltip", "Flip row tooltip (four vendors, limited stock)")
def s_flips_tip(L, ctx):
    L.execute('''SlashCmdList.CRAFTRANK(""); CraftRankFrameTab2:Click(); RunTimers()
      for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)) do
        if f.data.itemID == 91401 then f._scripts.OnEnter(f) end
      end''')
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("flips_common", "Vendor flips: a common item named by its kind of vendor (tooltip)")
def s_flips_common(L, ctx):
    L.execute('''SlashCmdList.CRAFTRANK(""); CraftRankFrameTab2:Click(); RunTimers()
      for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)) do
        if f.data.itemID == 91407 then f._scripts.OnEnter(f) end
      end''')
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("shopping_any_vendor", "Shopping list with an 'Any <kind> vendor' group next to a specific vendor stop")
def s_shop_any(L, ctx):
    L.execute('''SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
      local row
      for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)) do
        if f.data.itemID == 91102 then row = f end
      end
      row:Click("LeftButton")
      CraftRankShopFrame.box:SetText("5"); RunTimers()''')
    return {"roots": ["CraftRankFrame"]}


@state("flips_all_hidden", "Vendor flips tab: every flip hidden by Min profit (empty list says why)")
def s_flips_hidden(L, ctx):
    L.execute('''SlashCmdList.CRAFTRANK(""); CraftRankFrameTab2:Click()
      NS.db.settings.flipMinProfit = 1000000; NS.RefreshUI(true); RunTimers()''')
    return {"roots": ["CraftRankFrame"]}


@state("flips_checklist", "Vendor flips tab without a price addon (checklist)")
def s_flips_empty(L, ctx):
    L.execute('''AucAdvanced = nil; AH = {}; NS.Prices.ClearCache()
      SlashCmdList.CRAFTRANK(""); CraftRankFrameTab2:Click(); RunTimers()''')
    return {"roots": ["CraftRankFrame"]}


AH_API = r'''
  C_AuctionHouse = C_AuctionHouse or {}
  C_AuctionHouse.ReplicateItems = function() end
  C_AuctionHouse.GetNumReplicateItems = function() return 0 end
  C_AuctionHouse.GetReplicateItemInfo = function() end
'''
# The window as the Forever client (Camelot, Mainline family) builds it: AuctionHouseFrameDisplayModeTabTemplate buttons with
# parentArray="Tabs" below the frame (Blizzard_AuctionHouseUI/Shared/Blizzard_AuctionHouseFrame.xml), PanelTemplates_SetNumTabs in OnLoad.
AH_WINDOW = r'''
  AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame", UIParent)
  AuctionHouseFrame:SetSize(800, 538)
  AuctionHouseFrame:SetPoint("CENTER", UIParent, "CENTER", 0, 20)
  AuctionHouseFrame.title = AuctionHouseFrame:CreateFontString(nil, "OVERLAY", "GameFontNormal")
  AuctionHouseFrame.title:SetPoint("TOP", 0, -4)
  AuctionHouseFrame.title:SetText("Auction House")
  local prev
  local function addTab(name, text, parent)
    local t = CreateFrame("Button", name, parent or AuctionHouseFrame, "AuctionHouseFrameDisplayModeTabTemplate")
    t:SetText(text)
    t._scripts.OnClick = nil -- Blizzard's / another addon's click, not CraftRank's: not audited
    if prev then t:SetPoint("LEFT", prev, "RIGHT", -15, 0) else t:SetPoint("BOTTOMLEFT", AuctionHouseFrame, "BOTTOMLEFT", 20, -28) end
    prev = t
    return t
  end
  AuctionHouseFrame.BuyTab = addTab("AHPreviewBuyTab", "Buy")
  AuctionHouseFrame.SellTab = addTab("AHPreviewSellTab", "Sell")
  AuctionHouseFrame.AuctionsTab = addTab("AHPreviewAuctionsTab", "Auctions")
  PanelTemplates_SetNumTabs(AuctionHouseFrame, #AuctionHouseFrame.Tabs)
  function AuctionHouseFrame:SetDisplayMode() end
'''
AH_FRAME = AH_WINDOW + r'''
  Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
  NS.AHTab.Ensure()
  CraftRankAHTab._scripts.OnClick(CraftRankAHTab)
'''


@state("ah_tab", "Auction house CraftRank tab, auto-scan on: the scan was requested when the window opened")
def s_ah_tab(L, ctx):
    L.execute(AH_API + "NS.db.market = {}; NS.db.settings.autoScan = true" + AH_FRAME)
    return {"roots": ["AuctionHouseFrame"]}


AH_AUCTIONATOR = AH_WINDOW + r'''
  Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
  NS.AHTab.Ensure()
  -- an auction addon (Auctionator-like) adds its tabs after ours, behind the same Blizzard tab: CraftRank moves behind them
  prev = AuctionHouseFrame.AuctionsTab
  addTab("AuctionatorTabs_Shopping", "Shopping")
  addTab("AuctionatorTabs_Selling", "Selling")
  addTab("AuctionatorTabs_Cancelling", "Cancelling")
  AuctionHouseFrame:Hide(); AuctionHouseFrame:Show()
  RunTimers()
  CraftRankAHTab._scripts.OnClick(CraftRankAHTab)
'''

# LibAHTab (Auctionator's library): its tabs hang under a root frame of their own, a grandchild of the window.
AH_LIBAHTAB = AH_WINDOW + r'''
  Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
  NS.AHTab.Ensure()
  local root = CreateFrame("Frame", "LibAHTabRoot", AuctionHouseFrame)
  root:SetSize(10, 10)
  root:SetPoint("TOPLEFT", AuctionHouseFrame.Tabs[#AuctionHouseFrame.Tabs], "TOPRIGHT")
  local prevTab
  for _, id in ipairs({ "Shopping", "Selling", "Cancelling" }) do
    local t = CreateFrame("Button", "LibAHFrame-1.0-" .. id, root, "AuctionHouseFrameDisplayModeTabTemplate")
    t:SetText(id)
    t._scripts.OnClick = nil
    if prevTab then t:SetPoint("TOPLEFT", prevTab, "TOPRIGHT", 3, 0) else t:SetPoint("TOPLEFT", root, "TOPLEFT", 3, 0) end
    prevTab = t
  end
  AuctionHouseFrame:Hide(); AuctionHouseFrame:Show()
  RunTimers()
  CraftRankAHTab._scripts.OnClick(CraftRankAHTab)
'''


@state("ah_tab_auctionator", "Auction house CraftRank tab next to the tabs of another auction addon (Auctionator-like): ours sits behind the last one")
def s_ah_auctionator(L, ctx):
    L.execute(AH_API + "NS.db.market = {}; NS.db.settings.autoScan = true" + AH_AUCTIONATOR)
    return {"roots": ["AuctionHouseFrame"]}


@state("ah_tab_libahtab", "Auction house CraftRank tab next to Auctionator's tabs as LibAHTab builds them (own root frame): behind the last one, not under the first")
def s_ah_libahtab(L, ctx):
    L.execute(AH_API + "NS.db.market = {}; NS.db.settings.autoScan = true" + AH_LIBAHTAB)
    return {"roots": ["AuctionHouseFrame"]}


@state("ah_tab_crowded", "Auction house: the tab row is full to the edge of the screen, CraftRank shows its plain button under the window")
def s_ah_crowded(L, ctx):
    L.execute(AH_API + "NS.db.market = {}; NS.db.settings.autoScan = true" + AH_AUCTIONATOR + '''
      local wide = CreateFrame("Button", "OtherAddonWideTab", AuctionHouseFrame, "AuctionHouseFrameDisplayModeTabTemplate")
      wide._scripts.OnClick = nil
      wide:SetText("Another addon"); wide:SetSize(1100, 32); wide:SetPoint("LEFT", AuctionatorTabs_Cancelling, "RIGHT", -15, 0)
      AuctionHouseFrame:SetDisplayMode("Buy"); NS.AHTab.Place("preview"); RunTimers()
      CraftRankAHButton._scripts.OnClick(CraftRankAHButton)''')
    return {"roots": ["AuctionHouseFrame"]}


@state("ah_tab_no_template", "Auction house: the client knows none of the tab templates, CraftRank shows its plain button (the reason was told once in chat)")
def s_ah_no_template(L, ctx):
    L.execute(AH_API + "NS.db.market = {}; NS.db.settings.autoScan = true" + AH_WINDOW + '''
      MISSING_TEMPLATES = { AuctionHouseFrameTabTemplate = true, AuctionHouseFrameDisplayModeTabTemplate = true, PanelTabButtonTemplate = true }
      Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
      NS.AHTab.Ensure()
      CraftRankAHTab._scripts.OnClick(CraftRankAHTab)''')
    return {"roots": ["AuctionHouseFrame"]}


@state("ah_tab_auto_off", "Auction house CraftRank tab with the auto-scan checkbox off")
def s_ah_auto_off(L, ctx):
    L.execute(AH_API + "NS.db.market = {}; NS.db.settings.autoScan = false" + AH_FRAME)
    return {"roots": ["AuctionHouseFrame"]}


@state("ah_tab_auto_skipped", "Auction house CraftRank tab: auto-scan skipped, last scan 6 minutes ago")
def s_ah_auto_skipped(L, ctx):
    L.execute(AH_API + """NS.db.market = {}
      NS.db.settings.autoScan = true
      NS.Market.Ingest({ [2320] = { n = 3, q = 40, ns = 2, low = 30, sellers = { A = 30, B = 10 } } }, { [2320] = true, [159] = true }, NS.Now() - 360)""" + AH_FRAME)
    return {"roots": ["AuctionHouseFrame"]}


@state("ah_tab_scanning", "Auction house CraftRank tab while a scan reads the list")
def s_ah_scanning(L, ctx):
    L.execute(AH_API + "NS.db.settings.autoScan = false" + AH_FRAME + '''
      NS.Market.Progress = function() return { state = "reading", read = 24000, total = 60000, frames = 12 } end
      NS.Market.ButtonText = function() return "Scanning 40%" end
      NS.AHTabUpdate()''')
    return {"roots": ["AuctionHouseFrame"]}


@state("ah_tab_done", "Auction house CraftRank tab after a scan, with a notice from a refused second scan")
def s_ah_done(L, ctx):
    L.execute(AH_API + "NS.db.settings.autoScan = false" + AH_FRAME + '''
      NS.Market.Ingest({ [2320] = { n = 3, q = 40, ns = 2, low = 30, sellers = { A = 30, B = 10 } } }, { [2320] = true, [159] = true }, NS.Now() - 7200)
      NS.Market.SetNotice("No answer from the AH. Try again in a few minutes.")
      NS.AHTabUpdate()''')
    return {"roots": ["AuctionHouseFrame"]}


@state("flips_listed_hint", "Vendor flips: an item without any scan, tooltip says to scan with CraftRank (AH tab)")
def s_flips_hint(L, ctx):
    L.execute('''SlashCmdList.CRAFTRANK(""); CraftRankFrameTab2:Click(); RunTimers()
      NS.Market.Data().snaps = {}; NS.Market.Invalidate(); NS.RefreshUI(true)
      for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)) do
        if f.data.itemID == 91402 then f._scripts.OnEnter(f) end
      end''')
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("options", "Options page")
def s_options(L, ctx):
    # Blizzard's Settings window gives a canvas page its size and place; imitate that
    L.execute('''SlashCmdList.CRAFTRANK("options")
      if CraftRankOptionsFrame then
        CraftRankOptionsFrame:SetSize(660, 560)
        CraftRankOptionsFrame:SetPoint("CENTER", UIParent, "CENTER", 0, 0)
        CraftRankOptionsFrame:Show()
      end''')
    return {"roots": ["CraftRankOptionsFrame"], "options": True}


@state("chat_print", "Print to chat of a shopping list")
def s_chat(L, ctx):
    L.execute('''SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
      local row
      for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)) do
        if f.data.itemID == 91102 then row = f end
      end
      row = row or FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame)[1]
      row:Click("LeftButton"); CraftRankShopFrame.box:SetText("5"); RunTimers()
      PRINTS = {}
      for _, f in ipairs(FindAll(function(x) return x._kind == "Button" and x._text == "Print to chat" end, CraftRankShopFrame)) do f:Click() end''')
    return {"roots": ["CraftRankFrame"], "chat": True}


ROWS_LUA = """local function rowsOf(kind) return FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() and (kind == nil or x.data.kind == kind) end, CraftRankFrame) end
local function rowFor(id, kind) for _, f in ipairs(rowsOf(kind)) do if f.data.itemID == id then return f end end return rowsOf(kind)[1] end
"""


@state("row_menu", "Right-click menu of a craft row (the row stays selected)")
def s_row_menu(L, ctx):
    L.execute(ROWS_LUA + """SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); RunTimers()
      rowFor(91103, "craft"):Click("RightButton")""")
    return {"roots": ["CraftRankFrame"], "menu": True}


@state("row_menu_flip", "Right-click menu of a vendor flip with the AH closed (Put in AH search box is greyed out)")
def s_row_menu_flip(L, ctx):
    L.execute(ROWS_LUA + """SlashCmdList.CRAFTRANK(""); CraftRankFrameTab2:Click(); NS.RefreshUI(); RunTimers()
      rowFor(91401, "flip"):Click("RightButton")""")
    return {"roots": ["CraftRankFrame"], "menu": True}


@state("row_selected", "A craft row selected (left click): highlighted row beside its open shopping list")
def s_row_selected(L, ctx):
    L.execute(ROWS_LUA + """SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); RunTimers()
      rowFor(91103, "craft"):Click("LeftButton"); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("hidden_item", "After Hide this item: the status line offers to show hidden items again")
def s_hidden_item(L, ctx):
    L.execute(ROWS_LUA + """SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); RunTimers()
      rowFor(91103, "craft"):Click("RightButton"); MenuEntry("Hide this item").cb(); RunTimers(); PRINTS = {}
      MENU = nil""")
    return {"roots": ["CraftRankFrame"]}


@state("status_hover", "Hovering a part of the status line: highlight and explanation")
def s_status_hover(L, ctx):
    L.execute("""SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); RunTimers()
      for _, b in ipairs(FindAll(function(f) return f.part ~= nil and f:IsShown() end, CraftRankFrame)) do
        if b.part.text:find("skipped", 1, true) then b._scripts.OnEnter(b) end
      end""")
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("header_hover", "Hovering the Listed column header: highlight, explanation and the sort hint")
def s_header_hover(L, ctx):
    L.execute("""SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); RunTimers()
      for _, b in ipairs(FindAll(function(f) return f._kind == "Button" and f._scripts.OnClick and f:IsShown() and f.text and f.text._text == "Listed" end, CraftRankFrame)) do
        b._scripts.OnEnter(b)
      end""")
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("zone_vendor_hover", "Hovering a vendor cell of a flip: the sellers with distance, row highlighted")
def s_zone_vendor(L, ctx):
    L.execute(ROWS_LUA + """SlashCmdList.CRAFTRANK(""); CraftRankFrameTab2:Click(); NS.db.settings.flipContinent = false; NS.RefreshUI(); RunTimers()
      local z = rowFor(91401, "flip").zones.vendor; z._scripts.OnEnter(z)""")
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("zone_listed_hover", "Hovering the Listed cell of a craft: what the number means and the scan data")
def s_zone_listed(L, ctx):
    L.execute(ROWS_LUA + """SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); RunTimers()
      local z = rowFor(91103, "craft").zones.listed; z._scripts.OnEnter(z)""")
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("shopping_line_hover", "Hovering a craft step of the shopping list: highlight and what a click does")
def s_shop_line_hover(L, ctx):
    L.execute(ROWS_LUA + """SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); RunTimers()
      for _, cr in ipairs(rowsOf("craft")) do
        NS.ShowShoppingList(cr.data, CraftRankFrame); RunTimers()
        local hit
        for _, l in ipairs(FindAll(function(f) return f.cells ~= nil and f.cells.item ~= nil and f.data == nil and f:IsShown() and f.step end, CraftRankShopFrame)) do hit = l end
        if hit then hit._scripts.OnEnter(hit); break end
      end""")
    return {"roots": ["CraftRankFrame"], "tip": True}


LEVEL_LUA = """
-- A Tailoring apprentice at skill 118 with some recipes known; the bundled Tailoring crafts get stable made-up prices
local me = NS.CharKey()
local cd = NS.db.chars[me]
PROFS[1].rank = 118; PROFS[1].max = 150
NS.RefreshProfessions()
RunTimers()
cd.known = {}
local nknown = 0
local ids = {}
for id, a in pairs(NS.recipeDB.all) do if a[1] == 197 and a[2] ~= 0 then ids[#ids + 1] = id end end
table.sort(ids)
local mats = {}
for _, id in ipairs(ids) do
  local a = NS.recipeDB.all[id]
  local learn = math.abs(a[5])
  if learn > 0 and learn <= 118 and nknown < 14 then cd.known[id] = true; nknown = nknown + 1 end
  NAMES[a[2]] = a[6]
  local flat = a[7]
  for i = 1, #flat - 1, 2 do
    local item = flat[i]
    if not mats[item] then
      mats[item] = true
      AH[item] = 20 + (item * 7919) % 380
      NAMES[item] = NAMES[item] or ("Cloth " .. item)
    end
  end
end
NS.db.settings.includeUnlearned = true
NS.Prices.ClearCache()
local listed = {}
local tracked = {}
for _, id in ipairs(ids) do
  local a = NS.recipeDB.all[id]
  local cost = 0
  local flat = a[7]
  for i = 1, #flat - 1, 2 do cost = cost + AH[flat[i]] * flat[i + 1] end
  local out = a[2]
  if not AH[out] then AH[out] = math.floor(cost * (0.55 + ((out * 31) % 100) / 100)) + 10 end
  if (out * 13) % 7 ~= 0 then
    listed[out] = { n = 5, q = 10 + (out * 13) % 300, ns = 3, low = AH[out], sellers = { A = 10 } }
    tracked[out] = true
  end
end
NS.Market.Ingest(listed, tracked, 1000000 - 3600)
NS.Prices.ClearCache()
NS.db.settings.minListed = 100
"""


LIST_LUA = 'NS.db.settings.levelView = "list"\n'


@state("leveling", "Leveling tab, List view: Tailoring 118, fewest crafts per skill point first, plan to 143")
def s_level(L, ctx):
    L.execute(LEVEL_LUA + LIST_LUA + """SlashCmdList.CRAFTRANK("level"); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("route_suggested", "Leveling route map: Tailoring 118 to 143, the suggested route (gold outlines), lanes, stage tags, steps on the right")
def s_route(L, ctx):
    L.execute(LEVEL_LUA + """NS.db.settings.levelTarget = 150
      SlashCmdList.CRAFTRANK("level"); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("route_hover", "Hovering a bar at skill 130: what using that recipe from there covers, the cost against the route, the click lines")
def s_route_hover(L, ctx):
    L.execute(LEVEL_LUA + """NS.db.settings.levelTarget = 150
      SlashCmdList.CRAFTRANK("level"); RunTimers()
      local lanes = NS.LevelRoute.Lanes()
      local lane
      for _, l in ipairs(lanes) do if not l.c.learned and l.w.lo <= 130 and l.w.hi > 135 and not l.w.pricey then lane = l; break end end
      lane = lane or lanes[2]
      NS.LevelRoute.CursorSkill = function() return 130 end
      lane.btn._scripts.OnEnter(lane.btn)""")
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("route_mine", "My route: two picks (blue), the suggestion fills the rest (gold), the comparison line under the totals, Back to suggested")
def s_route_mine(L, ctx):
    L.execute(LEVEL_LUA + """NS.db.settings.levelTarget = 150
      SlashCmdList.CRAFTRANK("level"); RunTimers()
      local sug = NS.Leveling.Compute().suggested
      local lanes = NS.LevelRoute.Lanes()
      local n = 0
      for _, l in ipairs(lanes) do
        if l.w.lo <= 124 and l.w.hi > 130 and not l.w.pricey and n == 0 and l.c.learned then
          NS.LevelRoute.CursorSkill = function() return 124 end
          l.btn:Click("LeftButton"); RunTimers(); n = 1
        end
      end""")
    return {"roots": ["CraftRankFrame"]}


@state("route_menu", "Right-click a bar: remove this leg, shopping list for this leg, never use, pin the recipe source")
def s_route_menu(L, ctx):
    L.execute(LEVEL_LUA + """NS.db.settings.levelTarget = 150
      SlashCmdList.CRAFTRANK("level"); RunTimers()
      local st = NS.Leveling.Compute().plan.steps
      local l
      for _, s in ipairs(st) do if s.c and not s.c.learned and not l then l = NS.LevelRoute.Lane(s.recipeID); NS.LevelRoute.CursorSkill = function() return s.from end end end
      l = l or NS.LevelRoute.Lanes()[1]
      l.btn:Click("RightButton")""")
    return {"roots": ["CraftRankFrame"], "menu": True}


@state("route_narrow", "Leveling route map, a narrow range (5 points)")
def s_route_narrow(L, ctx):
    L.execute(LEVEL_LUA + """NS.db.settings.levelTarget = 123
      SlashCmdList.CRAFTRANK("level"); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("route_long", "Leveling route map, 1 to 300 with the four training caps, ten lanes visible, Show all")
def s_route_long(L, ctx):
    L.execute(LEVEL_LUA + """PROFS[1].rank = 1; PROFS[1].max = 75; NS.RefreshProfessions(); RunTimers()
      NS.db.settings.levelTarget = 300; NS.Leveling.Forget()
      SlashCmdList.CRAFTRANK("level"); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("route_train", "Leveling route map: target 235 past the Journeyman cap, Train steps on the map and in the route")
def s_route_train(L, ctx):
    L.execute(LEVEL_LUA + LEVEL_TRAIN_LUA + """SlashCmdList.CRAFTRANK("level"); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}



@state("leveling_status_line", "Leveling status line: prices and market scan (the craft count is gone, estimated colours only in the List view)")
def s_level_status(L, ctx):
    L.execute(LEVEL_LUA + """SlashCmdList.CRAFTRANK("level"); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("leveling_plan_list", "Leveling tab with the whole plan as a shopping list")
def s_level_list(L, ctx):
    L.execute(LEVEL_LUA + """SlashCmdList.CRAFTRANK("level"); RunTimers()
      for _, b in ipairs(FindAll(function(f) return f._kind == "Button" and f._text == "Shopping list" and f:IsShown() end, CraftRankLevelPanel)) do b:Click("LeftButton") end
      RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("leveling_row_tooltip", "Hovering a craft of the Leveling tab: chance, gold per point, thresholds")
def s_level_tip(L, ctx):
    L.execute(LEVEL_LUA + LIST_LUA + """SlashCmdList.CRAFTRANK("level"); RunTimers()
      local rows = FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel)
      rows[1]._scripts.OnEnter(rows[1])""")
    return {"roots": ["CraftRankFrame"], "tip": True}


COOLDOWN_LUA = """
-- Jon: Alchemy 300 (knows Arcanite, ready) and Tailoring 260 (Mooncloth: used 30 hours ago, or not learned yet);
-- Bob, an alt, has the Salt Shaker; Cat, an alt, Alchemy 240 with Iron to Gold
local NMS = { [3575] = "Iron Bar", [3577] = "Gold Bar", [3860] = "Mithril Bar", [6037] = "Truesilver Bar", [12359] = "Thorium Bar", [12363] = "Arcane Crystal",
  [12360] = "Arcanite Bar", [14256] = "Felcloth", [14342] = "Mooncloth Bolt", [8150] = "Deeprock Salt", [15409] = "Refined Deeprock Salt", [15846] = "Salt Shaker",
  [14526] = "Pattern: Mooncloth", [9304] = "Recipe: Transmute Iron to Gold", [12958] = "Recipe: Transmute Arcanite" }
for id, n in pairs(NMS) do NAMES[id] = n end
local PR = { [3575] = 850, [3577] = 6200, [3860] = 1900, [6037] = 9800, [12359] = 3300, [12363] = 52000, [12360] = 88000, [14256] = 7600, [14342] = 36000,
  [8150] = 450, [15409] = 29000, [14526] = 20000 }
for id, v in pairs(PR) do AH[id] = v; SEEN[id] = 20 end
PROFS = { { name = "Alchemy", line = 171, rank = 300, max = 300 }, { name = "Tailoring", line = 197, rank = 260, max = 300 } }
GetProfessions = function() return 1, 2 end
C_SpellBook = { IsSpellKnown = function(id) return id == 17187 or (MOON_KNOWN and id == 18560) end }
TIME = 300000
C_Spell = { GetSpellCooldown = function(id)
  if id == 18560 then return { startTime = TIME - 30 * 3600, duration = 4 * 86400, isEnabled = true } end
  return { startTime = 0, duration = 0, isEnabled = true }
end }
NS.db.chars["Bob-Realm"].professions = { { line = 164, name = "Blacksmithing", rank = 120, max = 150 }, { line = 165, name = "Leatherworking", rank = 255, max = 300 } }
NS.db.chars["Bob-Realm"].cdTools = { [15846] = true }
NS.db.chars["Bob-Realm"].cdReady = { saltshaker = SERVERTIME + 28 * 3600 }
NS.db.chars["Cat-Realm"] = { recipes = {}, professions = { { line = 171, name = "Alchemy", rank = 240, max = 300 } }, cdKnown = { [11479] = true }, cdReady = { transmute = SERVERTIME + 5 * 3600 } }
NS.db.vendorItems[14526] = { price = 20000, vendor = "Tharynn Bouden", zone = "Elwynn Forest", npcID = 1001, map = 37, x = 0.42, y = 0.66, limited = false }
NS.RefreshProfessions(); RunTimers()
NS.Prices.ClearCache()
local function cdRows() return FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "cd" and f:IsShown() end, CraftRankCooldownPanel) end
local function cdRow(group) for _, r in ipairs(cdRows()) do if r.data.group.id == group then return r end end end
"""


@state("cooldowns", "Cooldowns tab: Transmute, Mooncloth (used 30 hours ago) and an alt's Salt Shaker, best profit per day first")
def s_cooldowns(L, ctx):
    L.execute(COOLDOWN_LUA + """MOON_KNOWN = true; NS.RefreshProfessions(); SlashCmdList.CRAFTRANK("cooldowns"); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("cooldowns_row_tooltip", "Hovering a Transmute row: profit, the shared cooldown and the other Transmutes")
def s_cooldowns_tip(L, ctx):
    L.execute(COOLDOWN_LUA + """MOON_KNOWN = true; NS.RefreshProfessions(); SlashCmdList.CRAFTRANK("cooldowns"); RunTimers()
      local r = cdRow("transmute"); r._scripts.OnEnter(r)""")
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("cooldowns_learn_tooltip", "Hovering a cooldown nobody has learned: where to get the recipe")
def s_cooldowns_learn(L, ctx):
    L.execute(COOLDOWN_LUA + """MOON_KNOWN = false; NS.RefreshProfessions(); SlashCmdList.CRAFTRANK("cooldowns"); RunTimers()
      local r = cdRow("mooncloth"); r._scripts.OnEnter(r)""")
    return {"roots": ["CraftRankFrame"], "tip": True}


# 0.22.1: Alchemy (bundled from classic-db) and the gathering view of Herbalism. Jon: Alchemy 118 and Herbalism 118; the item names
# are the real ones, the prices made up (herbs by the skill they need, potions by what they cost to make).
ALCHEMY_LUA = """
local AN = {[118]="Minor Healing Potion",[765]="Silverleaf",[785]="Mageroyal",[858]="Lesser Healing Potion",[929]="Healing Potion",[1288]="Large Venom Sac",[1710]="Greater Healing Potion",[2447]="Peacebloom",[2449]="Earthroot",[2450]="Briarthorn",[2452]="Swiftthistle",[2453]="Bruiseweed",[2454]="Elixir of Lion's Strength",[2455]="Minor Mana Potion",[2456]="Minor Rejuvenation Potion",[2457]="Elixir of Minor Agility",[2458]="Elixir of Minor Fortitude",[2459]="Swiftness Potion",[2460]="Elixir of Tongues (NYI)",[2770]="Copper Ore",[2771]="Tin Ore",[2772]="Iron Ore",[2775]="Silver Ore",[2776]="Gold Ore",[3164]="Discolored Worg Heart",[3355]="Wild Steelbloom",[3356]="Kingsblood",[3357]="Liferoot",[3358]="Khadgar's Whisker",[3369]="Grave Moss",[3371]="Empty Vial",[3372]="Leaded Vial",[3382]="Weak Troll's Blood Potion",[3383]="Elixir of Wisdom",[3384]="Minor Magic Resistance Potion",[3385]="Lesser Mana Potion",[3386]="Elixir of Poison Resistance",[3387]="Limited Invulnerability Potion",[3388]="Strong Troll's Blood Potion",[3389]="Elixir of Defense",[3390]="Elixir of Lesser Agility",[3391]="Elixir of Ogre's Strength",[3575]="Iron Bar",[3577]="Gold Bar",[3818]="Fadeleaf",[3819]="Wintersbite",[3820]="Stranglekelp",[3821]="Goldthorn",[3823]="Lesser Invisibility Potion",[3824]="Shadow Oil",[3825]="Elixir of Fortitude",[3826]="Mighty Troll's Blood Potion",[3827]="Mana Potion",[3828]="Elixir of Detect Lesser Invisibility",[3829]="Frost Oil",[3858]="Mithril Ore",[3860]="Mithril Bar",[3928]="Superior Healing Potion",[4342]="Purple Dye",[4402]="Small Flame Sac",[4596]="Discolored Healing Potion",[4623]="Lesser Stoneshield Potion",[4625]="Firebloom",[5631]="Rage Potion",[5632]="Cowardly Flight Potion",[5633]="Great Rage Potion",[5634]="Free Action Potion",[5635]="Sharp Claw",[5636]="Delicate Feather",[5637]="Large Fang",[5996]="Elixir of Water Breathing",[5997]="Elixir of Minor Defense",[6037]="Truesilver Bar",[6048]="Shadow Protection Potion",[6049]="Fire Protection Potion",[6050]="Frost Protection Potion",[6051]="Holy Protection Potion",[6052]="Nature Protection Potion",[6149]="Greater Mana Potion",[6358]="Oily Blackmouth",[6359]="Firefin Snapper",[6370]="Blackmouth Oil",[6371]="Fire Oil",[6372]="Swim Speed Potion",[6373]="Elixir of Firepower",[6522]="Deviate Fish",[6662]="Elixir of Giant Growth",[7067]="Elemental Earth",[7068]="Elemental Fire",[7069]="Elemental Air",[7070]="Elemental Water",[7076]="Essence of Earth",[7077]="Heart of Fire",[7078]="Essence of Fire",[7080]="Essence of Water",[7082]="Essence of Air",[7911]="Truesilver Ore",[7972]="Ichor of Undeath",[8153]="Wildvine",[8827]="Elixir of Water Walking",[8831]="Purple Lotus",[8836]="Arthas' Tears",[8838]="Sungrass",[8839]="Blindweed",[8845]="Ghost Mushroom",[8846]="Gromsblood",[8925]="Crystal Vial",[8949]="Elixir of Agility",[8951]="Elixir of Greater Defense",[8956]="Oil of Immolation",[9030]="Restorative Potion",[9036]="Magic Resistance Potion",[9061]="Goblin Rocket Fuel",[9088]="Gift of Arthas",[9144]="Wildvine Potion",[9149]="Philosopher's Stone",[9154]="Elixir of Detect Undead",[9155]="Arcane Elixir",[9172]="Invisibility Potion",[9179]="Elixir of Greater Intellect",[9187]="Elixir of Greater Agility",[9197]="Elixir of Dream Vision",[9206]="Elixir of Giants",[9210]="Ghost Dye",[9224]="Elixir of Demonslaying",[9233]="Elixir of Detect Demon",[9260]="Volatile Rum",[9262]="Black Vitriol",[9264]="Elixir of Shadow Power",[10286]="Heart of the Wild",[10592]="Catseye Elixir",[10620]="Thorium Ore",[11176]="Dream Dust",[11370]="Dark Iron Ore",[12190]="Dreamless Sleep Potion",[12359]="Thorium Bar",[12360]="Arcanite Bar",[12363]="Arcane Crystal",[12803]="Living Essence",[12808]="Essence of Undeath",[13422]="Stonescale Eel",[13423]="Stonescale Oil",[13442]="Mighty Rage Potion",[13443]="Superior Mana Potion",[13444]="Major Mana Potion",[13445]="Elixir of Superior Defense",[13446]="Major Healing Potion",[13447]="Elixir of the Sages",[13452]="Elixir of the Mongoose",[13453]="Elixir of Brute Force",[13454]="Greater Arcane Elixir",[13455]="Greater Stoneshield Potion",[13456]="Greater Frost Protection Potion",[13457]="Greater Fire Protection Potion",[13458]="Greater Nature Protection Potion",[13459]="Greater Shadow Protection Potion",[13460]="Greater Holy Protection Potion",[13461]="Greater Arcane Protection Potion",[13462]="Purification Potion",[13463]="Dreamfoil",[13464]="Golden Sansam",[13465]="Mountain Silversage",[13466]="Plaguebloom",[13467]="Icecap",[13468]="Black Lotus",[13503]="Alchemists' Stone",[13506]="Flask of Petrification",[13510]="Flask of the Titans",[13511]="Flask of Distilled Wisdom",[13512]="Flask of Supreme Power",[13513]="Flask of Chromatic Resistance",[17708]="Elixir of Frost Power",[18253]="Major Rejuvenation Potion",[18256]="Imbued Vial",[18294]="Elixir of Greater Water Breathing",[20002]="Greater Dreamless Sleep Potion",[20004]="Major Troll's Blood Potion",[20007]="Mageblood Potion",[20008]="Living Action Potion",[21546]="Elixir of Greater Firepower"}
for id, n in pairs(AN) do NAMES[id] = n end
PROFS = { { name = "Alchemy", line = 171, rank = 118, max = 150 }, { name = "Herbalism", line = 182, rank = 118, max = 150 } }
GetProfessions = function() return 1, 2 end
local me = NS.CharKey()
NS.RefreshProfessions(); RunTimers()
local cd = NS.db.chars[me]
cd.known = {}
local ids = {}
for id, a in pairs(NS.recipeDB.all) do if a[1] == 171 and a[2] ~= 0 then ids[#ids + 1] = id end end
table.sort(ids)
local nknown = 0
for _, id in ipairs(ids) do
  local learn = math.abs(NS.recipeDB.all[id][5])
  if learn > 0 and learn <= 118 and nknown < 12 then cd.known[id] = true; nknown = nknown + 1 end
end
C_SpellBook = { IsSpellKnown = function(id) return cd.known[id] == true end }
-- herbs: price grows with the skill they need
local skillOf = {}
for _, e in ipairs(NS.Gathering.List(182)) do skillOf[e.itemID] = e.skill; AH[e.itemID] = 18 + math.floor(e.skill * e.skill / 38) end
local listed, tracked = {}, {}
for _, e in ipairs(NS.Gathering.List(182)) do listed[e.itemID] = { n = 6, q = 20 + (e.itemID * 17) % 220, ns = 3, low = AH[e.itemID], sellers = { A = 10 } }; tracked[e.itemID] = true end
for _, id in ipairs(ids) do
  local a = NS.recipeDB.all[id]
  local cost = 0
  local flat = a[7]
  for i = 1, #flat - 1, 2 do
    local item = flat[i]
    if not AH[item] then AH[item] = 30 + (item * 7919) % 260 end
    cost = cost + AH[item] * flat[i + 1]
  end
  local out = a[2]
  AH[out] = math.floor(cost * (0.7 + ((out * 31) % 90) / 100)) + 20
  if (out * 13) % 6 ~= 0 then listed[out] = { n = 5, q = 8 + (out * 13) % 160, ns = 3, low = AH[out], sellers = { A = 10 } }; tracked[out] = true end
end
NS.db.settings.includeUnlearned = true; NS.db.settings.unlearnedAll = true; NS.db.settings.minListed = 0; NS.db.settings.hideRare = false
NS.Market.Ingest(listed, tracked, 1000000 - 3600)
NS.Prices.ClearCache()
NS.RefreshProfessions(); RunTimers()
"""


@state("crafts_alchemy", "Crafts tab filtered to Alchemy (bundled from classic-db): Alchemy 118, learned and unlearned recipes")
def s_crafts_alchemy(L, ctx):
    L.execute(ALCHEMY_LUA + """NS.db.settings.profFilter = "Alchemy"; NS.db.settings.mode = "crafts"; NS.db.settings.minListed = 0
      SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("leveling_alchemy", "Leveling tab: Alchemy 118, plan to 143")
def s_level_alchemy(L, ctx):
    L.execute(ALCHEMY_LUA + """NS.db.settings.levelPick = NS.CharKey() .. "#171"; NS.db.settings.levelTarget = nil
      SlashCmdList.CRAFTRANK("level"); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


HERB_MAP_LUA = """
C_Map.GetMapInfo = function(m) return { name = m == 1429 and "Elwynn Forest" or m == 1436 and "Westfall" or m == 1422 and "Western Plaguelands" or ("Map" .. m), mapID = m, mapType = 3 } end
C_Map.GetMapPosFromWorldPos = function(cont, v) return (cont == 0 and (v.x < -9000 and 1429 or v.x < -8000 and 1436 or 1422) or 1411), { x = 0.45, y = 0.55 } end
C_Map.GetMapInfoAtPosition = function() return nil end
function CreateVector2D(x, y) return { x = x, y = y } end
"""


@state("herbalism", "Leveling tab for Herbalism 118: the herbs you can pick, dearest first, skill-up colour, plan by herb")
def s_herbalism(L, ctx):
    L.execute(ALCHEMY_LUA + HERB_MAP_LUA + """NS.db.settings.levelPick = NS.CharKey() .. "#182g"; NS.db.settings.levelTarget = nil
      SlashCmdList.CRAFTRANK("level"); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("herbalism_row_tooltip", "Hovering a herb: skill needed, price, the best zones and what a click does")
def s_herbalism_tip(L, ctx):
    L.execute(ALCHEMY_LUA + HERB_MAP_LUA + """NS.db.settings.levelPick = NS.CharKey() .. "#182g"; NS.db.settings.levelTarget = nil
      SlashCmdList.CRAFTRANK("level"); RunTimers()
      local rows = FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.gather and f:IsShown() end, CraftRankLevelPanel)
      rows[1]._scripts.OnEnter(rows[1])""")
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("crafts_herbalism_empty", "Crafts tab filtered to Herbalism: nothing to craft, the note says where the herbs are")
def s_crafts_herbalism(L, ctx):
    L.execute(ALCHEMY_LUA + """NS.db.settings.profFilter = "Herbalism"; NS.db.settings.mode = "crafts"
      SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("cooldowns_menu", "Right-click menu of a cooldown nobody has learned (pin the recipe vendor)")
def s_cooldowns_menu(L, ctx):
    L.execute(COOLDOWN_LUA + """MOON_KNOWN = false; NS.RefreshProfessions(); SlashCmdList.CRAFTRANK("cooldowns"); RunTimers()
      cdRow("mooncloth"):Click("RightButton")""")
    return {"roots": ["CraftRankFrame"], "menu": True}


@state("cooldowns_shopping_list", "Cooldowns tab with the shopping list of one use open")
def s_cooldowns_list(L, ctx):
    L.execute(COOLDOWN_LUA + """MOON_KNOWN = false; NS.RefreshProfessions(); SlashCmdList.CRAFTRANK("cooldowns"); RunTimers()
      cdRow("mooncloth"):Click("LeftButton"); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


SHOP_HOVER_LUA = """local function hoverLine(pred)
  for _, l in ipairs(FindAll(function(f) return f.cells ~= nil and f.cells.item ~= nil and f:IsShown() and pred(f) end, CraftRankShopFrame)) do l._scripts.OnEnter(l); return l end
end
"""


@state("shopping_item_hover_ah_closed", "Shopping list: hovering an item bought at the AH while the AH is closed (the tooltip says to open it)")
def s_shop_item_closed(L, ctx):
    L.execute(ROWS_LUA + SHOP_HOVER_LUA + """SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); RunTimers()
      NS.ShowShoppingList(rowFor(91102, "craft").data, CraftRankFrame); RunTimers()
      hoverLine(function(f) return f.searchItem ~= nil end)""")
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("shopping_item_hover_ah_open", "Shopping list: hovering an item bought at the AH while the AH is open (click puts its name in the AH search box)")
def s_shop_item_open(L, ctx):
    L.execute(ROWS_LUA + SHOP_HOVER_LUA + """AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame"); Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show()
      SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); RunTimers()
      NS.ShowShoppingList(rowFor(91102, "craft").data, CraftRankFrame); RunTimers()
      hoverLine(function(f) return f.searchItem ~= nil end)""")
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("shopping_vendor_hover", "Shopping list: hovering a vendor item (click pins the vendor)")
def s_shop_vendor_hover(L, ctx):
    L.execute(ROWS_LUA + SHOP_HOVER_LUA + """SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); RunTimers()
      NS.ShowShoppingList(rowFor(91102, "craft").data, CraftRankFrame); RunTimers()
      hoverLine(function(f) return f.pinTarget ~= nil and f.searchItem == nil end)""")
    return {"roots": ["CraftRankFrame"], "tip": True}


DROP_LUA = """-- the Leatherworking recipe item 2406 stops being sold by a vendor and drops instead
NS.db.vendorItems[2406] = nil; AH[2406] = nil; NS.db.settings.minListed = 0; NS.Prices.ClearCache()
"""


def _drop_learn(named):
    lua = DROP_LUA
    if named:
        lua += 'NS.dropDB.items[2406] = { "d", 1, 14, 15, { { "c", 590, 300 }, { "c", 3530, 200 } } }\nNS.ClearFactionCache()\n'
    return ROWS_LUA + SHOP_HOVER_LUA + lua + """SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); RunTimers()
      local row
      for _, f in ipairs(rowsOf("craft")) do if f.data.learned == false and f.data.itemID == 2307 then row = f end end
      NS.ShowShoppingList(row.data, CraftRankFrame); RunTimers()
      hoverLine(function(f) return f.learn ~= nil end)"""


@state("shopping_learn_drop", "Shopping list, Learn first: the recipe drops from a mob (tooltip names it with its zone and chance, click pins it)")
def s_shop_learn_drop(L, ctx):
    L.execute(_drop_learn(True))
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("shopping_learn_world_drop", "Shopping list, Learn first: a world drop (many mobs, no place to go)")
def s_shop_learn_world(L, ctx):
    L.execute(_drop_learn(False))
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("row_tooltip_drop", "Row tooltip of an unlearned craft whose recipe drops (Crafts tab)")
def s_rowtip_drop(L, ctx):
    L.execute(ROWS_LUA + DROP_LUA + """NS.dropDB.items[2406] = { "d", 1, 14, 15, { { "c", 590, 300 }, { "c", 3530, 200 } } }
      SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); RunTimers()
      for _, f in ipairs(rowsOf("craft")) do if f.data.learned == false and f.data.itemID == 2307 then f._scripts.OnEnter(f) end end""")
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("row_tooltip_world_drop", "Row tooltip of an unlearned craft whose recipe is a world drop")
def s_rowtip_world(L, ctx):
    L.execute(ROWS_LUA + DROP_LUA + """SlashCmdList.CRAFTRANK(""); NS.RefreshUI(); RunTimers()
      for _, f in ipairs(rowsOf("craft")) do if f.data.learned == false and f.data.itemID == 2307 then f._scripts.OnEnter(f) end end""")
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("item_tooltip_recipe_drop", "Item tooltip of a recipe item that drops: Teaches, then the Source")
def s_item_recipe_drop(L, ctx):
    L.execute(DROP_LUA + """NS.dropDB.items[2406] = { "d", 1, 14, 15, { { "c", 590, 300 }, { "c", 3530, 200 } } }
      C_Item.GetItemInfoInstant = function(id) return id, "Recipe", "Leather", "", 1, (id == 2406) and 9 or 0, 0 end
      TIPDATA = {}; TIPLINES = {}; GameTooltip:SetOwner(UIParent); TIPDATA = {}
      GameTooltip:SetItemByID(2406)
      NS.InvalidateTipCache()
      POSTCALLS[Enum.TooltipDataType.Item](GameTooltip, { id = 2406 })""")
    return {"roots": [], "tip": True, "plain_tip_item": True}


@state("leveling_drop_tooltip", "Leveling tab: hovering a recipe you have not learned that only drops (what it costs or where it drops)")
def s_level_drop(L, ctx):
    L.execute(LEVEL_LUA + LIST_LUA + """SlashCmdList.CRAFTRANK("level"); RunTimers()
      for _ = 1, 12 do
        local rows = FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel)
        for _, r in ipairs(rows) do if r.data.c.acq and r.data.c.acq.drop and not r.data.learned and not TIPDONE then r._scripts.OnEnter(r); TIPDONE = true end end
        if TIPDONE then break end
        CraftRankLevelPanel._scripts.OnMouseWheel(CraftRankLevelPanel, -1); RunTimers()
      end""")
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("leveling_step_hover", "Hovering a step of the plan")
def s_level_step(L, ctx):
    L.execute(LEVEL_LUA + LIST_LUA + """SlashCmdList.CRAFTRANK("level"); RunTimers()
      for _, b in ipairs(FindAll(function(f) return f.step ~= nil and f:IsShown() end, CraftRankLevelPanel)) do b._scripts.OnEnter(b); break end""")
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("leveling_menu", "Right-click menu of a craft in the Leveling tab")
def s_level_menu(L, ctx):
    L.execute(LEVEL_LUA + LIST_LUA + """SlashCmdList.CRAFTRANK("level"); RunTimers()
      local rows = FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel)
      rows[2]:Click("RightButton")""")
    return {"roots": ["CraftRankFrame"], "menu": True}


@state("leveling_pricey", "An expensive reagent: the craft is marked pricey and last, the plan uses cheaper recipes, every step shows its materials")
def s_level_pricey(L, ctx):
    L.execute(LEVEL_LUA + LIST_LUA + """SlashCmdList.CRAFTRANK("level"); RunTimers()
      local top = NS.Leveling.Compute().rows[1]
      local item = top.row.cost.parts[1].itemID
      AH[item] = 600000
      NS.Prices.ClearCache(); NS.Leveling.Forget()
      NS.db.settings.levelBudget = 0
      SlashCmdList.CRAFTRANK("level"); RunTimers()
      NS.RefreshUI(true); RunTimers()
      CraftRankLevelPanel._scripts.OnMouseWheel(CraftRankLevelPanel, -1000); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("leveling_max", "Leveling tab for a profession at its maximum skill")
def s_level_max(L, ctx):
    L.execute(LEVEL_LUA + """PROFS[1].rank = 150; NS.RefreshProfessions(); RunTimers()
      SlashCmdList.CRAFTRANK("level"); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("leveling_empty", "Leveling tab when no profession was detected (and a character never read)")
def s_level_empty(L, ctx):
    L.execute(LEVEL_LUA + """GetProfessions = function() return end
      NS.db.chars[NS.CharKey()].professions = {}
      NS.db.chars["Bob-Realm"].professions = nil
      SlashCmdList.CRAFTRANK("level"); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


LEVEL_TRAIN_LUA = """
-- a Tailoring character at the cap of Journeyman (150): the target 235 crosses the Expert and the plan trains it first
PROFS[1].rank = 140; PROFS[1].max = 150
NS.RefreshProfessions(); RunTimers()
NS.db.settings.levelTarget = 235
NS.Leveling.Forget()
"""


@state("leveling_train", "Leveling tab: target 235 past the Journeyman cap (150), a Train Expert step with cost, level and trainer")
def s_level_train(L, ctx):
    L.execute(LEVEL_LUA + LEVEL_TRAIN_LUA + """SlashCmdList.CRAFTRANK("level"); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("leveling_train_hover", "Hovering the Train step: skill, level, cost, trainer, click to pin")
def s_level_train_hover(L, ctx):
    L.execute(LEVEL_LUA + LEVEL_TRAIN_LUA + """SlashCmdList.CRAFTRANK("level"); RunTimers()
      for _, b in ipairs(FindAll(function(f) return f.step ~= nil and f.step.train and f:IsShown() end, CraftRankLevelPanel)) do b._scripts.OnEnter(b); break end""")
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("leveling_faction_only", "Leveling tab of a Horde character: recipes only the Alliance teaches sit at the bottom, marked 'Alliance only', and the plan never uses them")
def s_level_faction(L, ctx):
    L.execute(LEVEL_LUA + LIST_LUA + """FACTION = "Horde"; NS.ClearFactionCache(); PROFS[1].rank = 140; NS.RefreshProfessions(); NS.db.settings.levelTarget = 160; NS.Leveling.Forget()
      SlashCmdList.CRAFTRANK("level"); RunTimers()
      CraftRankLevelPanel._scripts.OnMouseWheel(CraftRankLevelPanel, -1000); RunTimers()""")
    return {"roots": ["CraftRankFrame"]}


@state("leveling_faction_tip", "Hovering an Alliance-only recipe in the Leveling tab of a Horde character")
def s_level_faction_tip(L, ctx):
    L.execute(LEVEL_LUA + LIST_LUA + """FACTION = "Horde"; NS.ClearFactionCache(); PROFS[1].rank = 140; NS.RefreshProfessions(); NS.db.settings.levelTarget = 160; NS.Leveling.Forget()
      SlashCmdList.CRAFTRANK("level"); RunTimers()
      CraftRankLevelPanel._scripts.OnMouseWheel(CraftRankLevelPanel, -1000); RunTimers()
      local rows = FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel)
      for _, r in ipairs(rows) do if r.data.c.factionOnly then r._scripts.OnEnter(r) end end""")
    return {"roots": ["CraftRankFrame"], "tip": True}


@state("leveling_quest_recipe", "Leveling tab: a recipe taught by a quest shows 'quest: <title>', the menu pins the quest giver")
def s_level_quest(L, ctx):
    # skill 290: since the exact skill colours (0.26.0) the only quest-taught Tailoring craft that still gives skill-ups
    # is 19435, gray at 315 (the others turn gray at their learn skill)
    L.execute(LEVEL_LUA + LIST_LUA + """PROFS[1].rank = 290; PROFS[1].max = 300; NS.RefreshProfessions(); NS.db.settings.levelTarget = 300; NS.Leveling.Forget()
      SlashCmdList.CRAFTRANK("level"); RunTimers()
      for _ = 1, 12 do
        local rows = FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel)
        for _, r in ipairs(rows) do if r.data.c.quest and not MENU then r:Click("RightButton") end end
        if MENU then break end
        CraftRankLevelPanel._scripts.OnMouseWheel(CraftRankLevelPanel, -1); RunTimers()
      end""")
    return {"roots": ["CraftRankFrame"], "menu": True}


@state("leveling_chat", "Print to chat of the plan (six lines at most)")
def s_level_chat(L, ctx):
    L.execute(LEVEL_LUA + LIST_LUA + """SlashCmdList.CRAFTRANK("level"); RunTimers(); PRINTS = {}
      for _, b in ipairs(FindAll(function(f) return f._kind == "Button" and f._text == "Print to chat" and f:IsShown() end, CraftRankLevelPanel)) do b:Click("LeftButton") end""")
    return {"roots": ["CraftRankFrame"], "chat": True}


def render_state(name, doc, fn, outdir):
    L = new_fresh_world() if getattr(fn, "fresh", False) else new_world()
    ctx = {}
    spec = fn(L, ctx) or {}
    nodes = dump(L)
    HOVER_IDS.clear()
    if spec.get("tip") or spec.get("menu"):
        HOVER_IDS.update(int(i) for i in (lua_to_py(L.eval("PreviewHover()")) or []) if i)
    byname = {n.get("name"): n["id"] for n in nodes if n.get("name")}
    roots = [byname[r] for r in spec.get("roots", []) if r in byname]
    # the shopping list belongs to the main window root; keep it as part of the same window for the overlap check
    tip = tip_of(L) if spec.get("tip") else None
    L2 = Layout(nodes)
    anchor = None
    if spec.get("tip") and not spec.get("plain_tip_item"):
        owner = L.eval("(function() for i, f in ipairs(ALL) do if f == TIPOWNER_FRAME then return i end end end)()")
        if owner:
            anchor = L2.rect(owner)
    if spec.get("plain_tip_item"):
        anchor = (SCREEN_W / 2 - 100, SCREEN_H / 2 - 120, 0, 0)
    extra = None
    if spec.get("chat"):
        prints = [str(x) for x in L.eval("PRINTS").values()]
        extra = lambda page: paint_chat(page, prints)
    page, _ = build_page(name, nodes, roots, None, extra)
    if spec.get("menu"):
        menu = lua_to_py(L.eval("PreviewMenu()"))
        if menu and isinstance(menu.get("entries"), dict):
            menu["entries"] = [menu["entries"][k] for k in sorted(menu["entries"], key=int)]
        owner = menu.get("owner") if menu else None
        paint_menu(page, menu, L2.rect(int(owner)) if owner else None)
    if tip:
        paint_tooltip(page, tip, anchor)
    return page


def paint_chat(page, prints):
    size = 13
    x, y, w = 14, SCREEN_H - 14 - 20 * 1 - len(prints) * 20, 760
    lines = []
    for p in prints:
        runs = parse_text(p, WHITE)
        lines.append(runs)
    h = len(lines) * (size * 1.35) + 12
    y = SCREEN_H - h - 16
    body = "".join(text_html([ln], size, "LEFT", line_h=size * 1.35) for ln in lines)
    page.add('<div class="chat" style="left:%dpx;top:%.0fpx;width:%dpx;height:%.0fpx;font-size:%.1fpx">%s</div>' % (x, y, w, h, size * FONT_SCALE, body))
    for ln in lines:
        wd = run_width(ln, size)
        if wd * 1.0 > w - 12:
            page.problem("overflow", "chat line wider than the chat frame (%.0f px), it will wrap" % wd, (x, y, w, h))


def main():
    global SCREEN_W, SCREEN_H
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="previews")
    ap.add_argument("--only", help="render only the states whose name contains this text")
    ap.add_argument("--branch", help="folder name below --out (default: the current git branch)")
    ap.add_argument("--screen", default="%dx%d" % (SCREEN_W, SCREEN_H), help="UI space size, e.g. 1600x900")
    args = ap.parse_args()
    SCREEN_W, SCREEN_H = (int(v) for v in args.screen.lower().split("x"))
    branch = args.branch
    if not branch:
        try:
            branch = subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=ROOT, text=True).strip()
        except Exception:
            branch = "local"
    branch = branch.replace("/", "-")
    outdir = os.path.join(args.out, branch)
    os.makedirs(outdir, exist_ok=True)
    jobs, report, gallery = [], [], []
    for name, doc, fn in STATES:
        if args.only and args.only not in name:
            continue
        try:
            page = render_state(name, doc, fn, outdir)
        except Exception as e:  # keep going: one broken state must not hide the others
            report.append((name, [{"kind": "error", "msg": "state failed: %r" % e}]))
            import traceback; traceback.print_exc()
            continue
        hp = os.path.abspath(os.path.join(outdir, name + ".html"))
        pp = os.path.abspath(os.path.join(outdir, name + ".png"))
        write_html(page, hp, name, "%s: %s" % (branch, doc))
        jobs += [hp, pp]
        report.append((name, page.problems))
        gallery.append((name, doc, name + ".png", page.problems))
    if jobs:
        shot = os.path.join(HERE, "screenshot_html.js")
        r = subprocess.run(["node", shot, str(SCREEN_W), str(SCREEN_H)] + jobs, capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout, r.stderr, file=sys.stderr)
            sys.exit("screenshots failed (is Playwright for node installed? see PLAYWRIGHT_PATH)")
    # gallery
    rows = []
    for name, doc, png, probs in gallery:
        plist = "".join("<li class='%s'>%s</li>" % (p["kind"], esc(p["msg"])) for p in probs) or "<li class='none'>no layout problems detected</li>"
        rows.append("<section><h2>%s <small>%s</small></h2><a href='%s'><img src='%s' width='%d'></a><ul>%s</ul></section>"
                    % (esc(name), esc(doc), png, png, SCREEN_W // 2, plist))
    with open(os.path.join(outdir, "index.html"), "w") as f:
        f.write("<!doctype html><meta charset='utf-8'><title>CraftRank previews: %s</title>"
                "<style>body{background:#181a1f;color:#ddd;font-family:sans-serif;margin:20px}small{color:#889}"
                "li.overflow{color:#ff6060}li.outside{color:#ffb050}li.overlap{color:#ffe040}li.none{color:#7a7}img{border:1px solid #333}</style>"
                "<h1>CraftRank previews: %s</h1><p>Approximation: no Blizzard art, approximate font. "
                "Outlines: red = text too wide, orange = outside its parent or the screen, yellow = overlapping text.</p>%s"
                % (esc(branch), esc(branch), "".join(rows)))
    # text report
    total = 0
    print("Rendered %d state(s) to %s" % (len(gallery), os.path.abspath(outdir)))
    for name, probs in report:
        print("  %-26s %s" % (name, "ok" if not probs else "%d problem(s)" % len(probs)))
        seen = set()
        for p in probs:
            if p["msg"] in seen:
                continue
            seen.add(p["msg"])
            total += 1
            print("      [%s] %s" % (p["kind"], p["msg"]))
    print("Gallery: %s" % os.path.abspath(os.path.join(outdir, "index.html")))
    print("%d distinct layout problem(s)" % total)


if __name__ == "__main__":
    main()
