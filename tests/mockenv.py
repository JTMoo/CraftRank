"""Loads the WoW API mock and the addon files into a fresh Lua runtime (shared by test_mock.py and bench_mock.py)."""
import lupa, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# Lua run before the addon in every load() that gives no `pre` (tests/snapshot_mock.py sets it for its runs)
DEFAULT_PRE = None


def load(pre=None):
    if pre is None:
        pre = DEFAULT_PRE
    L = lupa.LuaRuntime(unpack_returned_tuples=True)
    L.execute(open(os.path.join(ROOT, "tests", "wow_mock.lua")).read())
    # The addon metadata the client would read from the .toc (the version is shown in several places)
    meta = {}
    for line in open(os.path.join(ROOT, "CraftRank.toc")):
        if line.startswith("## ") and ":" in line:
            k, v = line[3:].split(":", 1)
            meta[k.strip()] = v.strip()
    L.globals().TOC_META = L.table_from(meta)
    L.execute(r'''
    NAMES = {[1]="Copper Ore",[2]="Tin Ore",[3]="Copper Bar",[4]="Tin Bar",[5]="Bronze Bar",[6]="Thread",[7]="Gadget",[8]="Essence A",[9]="Essence B",[10]="Potion",[11]="Recipe: Cool",[12]="Bound Thing",[13]="Flour"}
    BAGS = {}
    BANK = {}
    C_Item = {
      GetItemNameByID = function(id) return NAMES[id] end,
      RequestLoadItemDataByID = function() end,
      GetItemInfo = function(id) return NAMES[id], "link"..id, 1,1,1,"","","",1,"",(id==7 and 500 or 1),1,1,(id==12 and 1 or 0) end,
      GetItemIconByID = function() return 1 end,
      GetItemQualityByID = function() return 2 end,
      GetItemQualityColor = function() return 1,1,1,'ff1eff00' end,
      GetItemInfoInstant = function(link) return tonumber(tostring(link):match("%d+")) end,
      GetItemCount = function(id, includeBank) return (BAGS[id] or 0) + (includeBank and (BANK[id] or 0) or 0) end,
    }
    AH = {[1]=50,[2]=40,[3]=300,[4]=250,[5]=900,[7]=4000,[8]=1000,[9]=200,[10]=1000,[11]=20000,[12]=9000,[13]=5}
    SEEN = {[7]=2, [5]=40, [10]=3}
    AucAdvanced = { API = { GetMarketValue = function(link) local id = tonumber(link:match("%d+")); return AH[id], SEEN[id] end } }
    -- Recipes: id -> {output, qty, reagents={{itemID,count}}}
    RECIPES = {
      [101] = {name="Smelt Copper", out=3, r={{1,1}}},
      [102] = {name="Smelt Tin", out=4, r={{2,1}}},
      [103] = {name="Smelt Bronze", out=5, qty=2, r={{3,1},{4,1}}},
      [104] = {name="Gadget", out=7, r={{5,2},{6,1}}},
      [105] = {name="A to B", out=9, r={{8,1}}},
      [106] = {name="B to A", out=8, r={{9,1}}},
      [107] = {name="Potion", out=10, r={{8,1}}, learned=false},
    }
    C_TradeSkillUI = {
      GetAllRecipeIDs = function() local t={} for id in pairs(RECIPES) do t[#t+1]=id end return t end,
      GetBaseProfessionInfo = function() return {professionName=PROFESSION or "Testing", skillLevel=PROFSKILL} end,
      GetRecipeInfo = function(id) local r=RECIPES[id]; return {name=r.name, learned=r.learned ~= false, relativeDifficulty=r.diff, maxTrivialLevel=r.trivial or 0} end,
      GetRecipeSchematic = function(id)
        local r = RECIPES[id]; local slots = {}
        for _, x in ipairs(r.r) do slots[#slots+1] = {required=true, reagentType=1, quantityRequired=x[2], reagents={{itemID=x[1]}}} end
        slots[#slots+1] = {required=false, reagentType=2, quantityRequired=1, reagents={{itemID=999}}}
        return {outputItemID=r.out, quantityMin=r.qty or 1, quantityMax=r.qty or 1, reagentSlotSchematics=slots}
      end,
    }
    Settings = {
      RegisterCanvasLayoutCategory = function(frame, name)
        return { frame = frame, name = name, GetID = function() return 42 end }
      end,
      RegisterAddOnCategory = function(cat) REGISTERED = cat end,
      OpenToCategory = function(id) OPENED = id end,
    }
    CD = {}
    SERVERTIME = 1000
    function GetServerTime() return SERVERTIME end
    C_TradeSkillUI.GetRecipeCooldown = function(id) local c = CD[id]; if c then return c, false, 0, 0 end end
    Minimap = CreateFrame()
    Minimap.GetWidth = function() return 140 end
    Minimap.GetCenter = function() return 100, 100 end
    Minimap.GetEffectiveScale = function() return 1 end
    function GetCursorPosition() return 100, 200 end
    UIParent = CreateFrame("Frame", "UIParent")
    GameTooltip = CreateFrame("GameTooltip", "GameTooltip")
    TIPLINES = {}
    TIPDATA = {} -- the same lines with their colors, for tools/render_preview.py
    GameTooltip.AddLine = function(_, t, r, g, b, wrap) table.insert(TIPLINES, t); table.insert(TIPDATA, { l = t, c = { r, g, b }, wrap = wrap }) end
    GameTooltip.AddDoubleLine = function(_, a, b, lr, lg, lb, rr, rg, rb) table.insert(TIPLINES, a .. " | " .. b); table.insert(TIPDATA, { l = a, r = b, c = { lr, lg, lb }, rc = { rr, rg, rb } }) end
    GameTooltip.ClearLines = function() TIPLINES = {}; TIPDATA = {} end
    GameTooltip.SetItemByID = function(_, id) table.insert(TIPDATA, { l = (NAMES[id] or ("item:" .. tostring(id))), c = { 1, 1, 1 }, header = true }) end
    GameTooltip.GetOwner = function() return TIPOWNER end
    ItemRefTooltip = CreateFrame("GameTooltip", "ItemRefTooltip")
    ItemRefTooltip.AddDoubleLine = GameTooltip.AddDoubleLine; ItemRefTooltip.AddLine = GameTooltip.AddLine
    POSTCALLS = {}
    TooltipDataProcessor = { AddTooltipPostCall = function(kind, fn) POSTCALLS[kind] = fn end }
    Enum.TooltipDataType = { Item = 0 }
    function GetTime() return TIME or 0 end
    GameTooltip.SetOwner = function(_, owner) TIPLINES = {}; TIPDATA = {}; TIPOWNER_FRAME = owner end
    function GetZoneText() return "Ironforge" end
    FACTION = "Alliance" -- tests set it to "Horde" to play a Horde character
    function UnitFactionGroup() return FACTION, FACTION end
    PLAYER_LEVEL = 60
    function UnitLevel() return PLAYER_LEVEL end
    function InCombatLockdown() return COMBAT == true end
    C_Map = { GetMapInfo = function(m) return {name="Map"..m} end }
    C_AddOns = { LoadAddOn = function() return false end, GetAddOnMetadata = function(addon, key) if addon == "CraftRank" then return TOC_META[key] end end }
    C_Map.GetBestMapForUnit = function() return nil end
    C_Map.CanSetUserWaypointOnMap = function() return false end
    MERCH = { {id=6, price=100, stackCount=5, numAvailable=-1}, {id=11, price=5000, stackCount=1, numAvailable=1}, {id=12, price=1000, stackCount=1, numAvailable=-1}, {id=13, price=10, stackCount=1, numAvailable=-1} }
    function GetMerchantNumItems() return #MERCH end
    function GetMerchantItemLink(i) return "item:"..MERCH[i].id end
    C_MerchantFrame = { GetItemInfo = function(i) local m=MERCH[i]; return {price=m.price, stackCount=m.stackCount, numAvailable=m.numAvailable, hasExtendedCost=false} end }
    function CloseSpecialWindows()
      local found
      for _, value in pairs(UISpecialFrames) do
        local f = _G[value]
        if f and f:IsShown() then f:Hide(); found = 1 end
      end
      return found
    end
    -- The Forever game menu: Escape runs the registered handlers in priority order (Blizzard_GameMenuEsc), the last one
    -- is CloseAllWindows (CloseSpecialWindows). A "center" or "full" Blizzard panel calls CloseSpecialWindows when it opens
    -- (UIParentPanelManager.lua CloseWindows), so does a loss of control or entering the world.
    GameMenuEscPriority = { Dialog = 1, Menu = 2, Framework = 6, AddOn = 8, AddOnPost = 9 }
    ESC_HANDLERS = {}
    function RegisterGameMenuEscHandler(priority, fn)
      table.insert(ESC_HANDLERS, { priority = priority, fn = fn, n = #ESC_HANDLERS })
      table.sort(ESC_HANDLERS, function(a, b) if a.priority == b.priority then return a.n < b.n end return a.priority < b.priority end)
    end
    function PressEscape()
      for _, h in ipairs(ESC_HANDLERS) do if h.fn() then return "handler" end end
      if CloseSpecialWindows() then return "windows" end
      return "menu"
    end
    function OpenCenterPanel() return CloseSpecialWindows() end
    -- A saved profile that already made its choices: the tests were written for crafts of scanned recipes only.
    -- New-user defaults and migrations are tested with an explicit CraftRankDB (or nil).
    CraftRankDB = { settingsVersion = 2, tourDone = true, settings = { includeUnlearned = false, unlearnedAll = false } }
    CRAFTRANK_RAISE = true -- the addon rethrows caught errors so tests fail loudly
    function ASSERT(cond, msg) if not cond then error("ASSERT FAILED: " .. tostring(msg), 2) end print("ok: " .. msg) end
    ''')
    if pre:
        L.execute(pre)
    FILES = ["Core.lua","Interact.lua","Data/Vendors.lua","Data/VendorKinds.lua","Data/Recipes.lua","Data/SkillColors.lua","Data/Training.lua","Data/Drops.lua","Data/Cooldowns.lua","Data/Gathering.lua","Data/Events.lua","Events.lua","VendorDB.lua","Training.lua","Drops.lua","Prices.lua","Recipes.lua","Bundled.lua","Market.lua","MarketIngest.lua","MarketScan.lua","MarketInfo.lua","MarketMail.lua","MarketEvents.lua","Calc.lua","CalcAcquire.lua","CalcShopping.lua","CalcFlips.lua","Leveling.lua","LevelColors.lua","LevelPlan.lua","Gathering.lua","AuctionHouse.lua","AHTab.lua","ShopUI.lua","Tooltip.lua","Options.lua","UIRowTips.lua","UIStatus.lua","UI.lua","LevelUI.lua","LevelRoute.lua","Cooldowns.lua","CooldownUI.lua","SettingsUI.lua","Tour.lua","Minimap.lua","SelfTest.lua"]
    for f in FILES:
        src = open(os.path.join(ROOT, f)).read()
        L.execute("NS = NS or {}; local src, name = ...; local fn = assert(load(src, \"@\" .. name)); fn('CraftRank', NS)", src, f)
    return L
