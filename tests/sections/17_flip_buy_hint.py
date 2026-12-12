# ---- R4.4 flip buy hint
L.execute('''
print("=== round 4: flip buy amount hint")
ASSERT(NS.BuyHint({ vendor = { limited = true, stock = 3 }, seen = 100 }):find("all 3 in stock", 1, true), "limited stock known: all of it")
ASSERT(NS.BuyHint({ vendor = { limited = true, stock = 0 } }):find("Sold out", 1, true), "sold out noted")
ASSERT(NS.BuyHint({ vendor = { limited = true }, seen = 10 }):find("up to 5 (seen 10x)", 1, true), "limited without stock falls back to the seen count")
ASSERT(NS.BuyHint({ vendor = {}, seen = 60 }):find("up to 20 ", 1, true), "never more than 20")
ASSERT(NS.BuyHint({ vendor = {}, seen = 1 }):find("up to 1 ", 1, true), "at least 1 when seen")
ASSERT(NS.BuyHint({ vendor = {} }):find("buy a few and test", 1, true), "unknown seen count: buy a few and test")
-- stock is remembered from a visit
MERCH = { {id=11, price=5000, stackCount=1, numAvailable=4}, {id=13, price=10, stackCount=1, numAvailable=-1} }
Fire("MERCHANT_SHOW"); RunTimers()
ASSERT(NS.db.vendorItems[11].limited and NS.db.vendorItems[11].stock == 4, "limited stock count saved from the visit")
ASSERT(NS.db.vendorItems[13].stock == nil, "unlimited items have no stock")
ASSERT(NS.VendorDB.Get(11).stock == 4, "VendorDB.Get passes the stock on")
local frame = CraftRankFrame
local s = NS.db.settings
s.mode = "flips"; NS.RefreshUI()
for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, frame)) do
  if rf:IsShown() and type(rf.data) == "table" and rf.data.itemID == 11 then rf._scripts.OnEnter(rf) end
end
ASSERT(table.concat(TIPLINES, "\\n"):find("all 4 in stock", 1, true), "flip tooltip shows the suggestion")
s.mode = "crafts"
NS.db.vendorItems[11].stock = nil
''')
print("\n".join(L.eval("PRINTS").values()))

