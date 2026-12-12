local _, ns = ...

-- Market volume, your own sales: the sold and expired auction mails in the mailbox (M.ProcessMail). A mail stays in
-- the inbox for days, so each one is recorded once (its expiry time tells the copies apart). Loaded after
-- MarketInfo.lua.

local M = ns.Market
local P = ns.MarketPriv
local changed, charName = P.changed, P.charName

-- ---- Mail: your own sold and expired auctions

local function subjectPattern(fmt)
  if type(fmt) ~= "string" or not fmt:find("%%") then return end
  local p = fmt:gsub("%%%%", "\2"):gsub("%%%d+%$s", "\1"):gsub("%%s", "\1") -- %% is a literal percent sign
  p = p:gsub("[%^%$%(%)%%%.%[%]%*%+%-%?]", "%%%0")
  p = p:gsub("\1", ".+"):gsub("\2", "%%%%")
  return "^" .. p .. "$"
end
M.SubjectPattern = subjectPattern

-- True when the client has the localized mail subject formats (never matched against English text).
function M.MailFormats()
  return type(AUCTION_SOLD_MAIL_SUBJECT) == "string" and type(AUCTION_EXPIRED_MAIL_SUBJECT) == "string"
end

M.mailStats = { sold = 0, expired = 0, unresolved = 0 }

local function addSales(m, itemID, sold, expired)
  local s = m.sales[itemID]
  if type(s) ~= "table" then s = { sold = 0, expired = 0, by = {} }; m.sales[itemID] = s end
  if type(s.by) ~= "table" then s.by = {} end
  local who = charName(ns.CharKey())
  local c = s.by[who]
  if type(c) ~= "table" then c = { sold = 0, expired = 0 }; s.by[who] = c end
  s.sold, s.expired = (s.sold or 0) + sold, (s.expired or 0) + expired
  c.sold, c.expired = (c.sold or 0) + sold, (c.expired or 0) + expired
end

-- Reads the inbox. A mail stays in the inbox for days and is read again every time, so each one is
-- recognised by what it says plus when it expires (days left, to the hour) and counted once.
function M.ProcessMail()
  if not (GetInboxNumItems and GetInboxHeaderInfo and M.MailFormats()) then return end
  local m = M.Data()
  local soldPat, expPat = subjectPattern(AUCTION_SOLD_MAIL_SUBJECT), subjectPattern(AUCTION_EXPIRED_MAIL_SUBJECT)
  if not (soldPat and expPat) then return end
  local set, t = M.Relevant(), ns.Now()
  local names
  local function idOfName(name)
    if not names then
      names = {}
      for id in pairs(set) do
        local n = C_Item.GetItemNameByID(id)
        if type(n) == "string" then names[n:lower()] = id end
      end
    end
    return names[tostring(name):lower()]
  end
  -- forget expiry records of mails that are gone
  for key, list in pairs(m.mails) do
    if type(list) ~= "table" then m.mails[key] = nil
    else
      for i = #list, 1, -1 do if type(list[i]) ~= "number" or list[i] < t - 86400 then table.remove(list, i) end end
      if #list == 0 then m.mails[key] = nil end
    end
  end
  local used, added = {}, false
  local okN, count = pcall(GetInboxNumItems)
  if not okN or type(count) ~= "number" then return end
  for i = 1, count do
    local okH, _, _, sender, subject, money, _, daysLeft, _, _, _, _, _, _, firstQty, firstLink = pcall(GetInboxHeaderInfo, i)
    if okH and type(subject) == "string" then
      local kind, itemID, qty, extra
      if subject:match(expPat) then
        kind = "expired"
        local okI, id = pcall(C_Item.GetItemInfoInstant, firstLink or "")
        itemID = okI and type(id) == "number" and id or nil
        qty = tonumber(firstQty) or 1
        extra = tostring(sender or "")
      elseif subject:match(soldPat) then
        local okV, invType, itemName, buyer, bid, _, _, _, _, _, _, cnt = pcall(GetInboxInvoiceInfo, i)
        if okV and invType == "seller" and itemName then
          kind = "sold"
          itemID = idOfName(itemName)
          qty = tonumber(cnt) or 1
          extra = tostring(buyer or "") .. "|" .. tostring(bid or money or 0) .. "|" .. tostring(itemName)
          if not itemID then M.mailStats.unresolved = M.mailStats.unresolved + 1 end
        end
      end
      if kind and itemID and set[itemID] then
        local key = kind .. "|" .. itemID .. "|" .. qty .. "|" .. extra
        local expiry = t + (tonumber(daysLeft) or 0) * 86400
        local list = m.mails[key]
        if not list then list = {}; m.mails[key] = list end
        local dup = false
        used[key] = used[key] or {}
        for j, e in ipairs(list) do
          if not used[key][j] and math.abs(e - expiry) <= 3600 then used[key][j] = true; dup = true; break end
        end
        if not dup then
          list[#list + 1] = expiry
          used[key][#list] = true
          if kind == "sold" then addSales(m, itemID, qty, 0); M.mailStats.sold = M.mailStats.sold + qty
          else addSales(m, itemID, 0, qty); M.mailStats.expired = M.mailStats.expired + qty end
          added = true
        end
      end
    end
  end
  if added then changed(); if ns.RefreshUI then ns.RefreshUI(true) end end
end
