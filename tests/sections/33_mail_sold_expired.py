# ---- R8.2 mail: sold and expired auctions, de-duplicated
L14 = mockenv.load()
L14.execute(r"""
print("=== round 8: mail")
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
Fire("TRADE_SKILL_SHOW"); RunTimers()
local M = NS.Market
ASSERT(not M.MailFormats(), "no subject formats: mail is not read")
ASSERT(M.SubjectPattern("Auction expired: %s") == "^Auction expired: .+$", "plain format")
ASSERT(M.SubjectPattern("Auktion %2$s abgelaufen: %1$s") == "^Auktion .+ abgelaufen: .+$", "positional format of another language")
ASSERT(("Gewonnen (50%) x"):match(M.SubjectPattern("Gewonnen (50%%) %s")), "a subject with magic characters matches")
AUCTION_SOLD_MAIL_SUBJECT = "Auction successful: %s"
AUCTION_EXPIRED_MAIL_SUBJECT = "Auction expired: %s"
MAIL = {
  { subject = "Auction successful: Copper Bar", money = 500, days = 30, inv = { "seller", "Copper Bar", "Bob", 500, 0, 0, 0, 0, 0, 0, 3 } },
  { subject = "Auction expired: Copper Bar", days = 28.9, qty = 5, link = "item:3" },
  { subject = "Auction expired: Tin Bar", days = 20, qty = 2, link = "item:4" },
  { subject = "Auction successful: Unknown Thing", money = 5, days = 30, inv = { "seller", "Unknown Thing", "Bob", 5, 0, 0, 0, 0, 0, 0, 1 } },
  { subject = "Hello", money = 0, days = 30 },
}
function GetInboxNumItems() return #MAIL, #MAIL end
function GetInboxHeaderInfo(i) local x = MAIL[i]; return 1, 1, "Auction House", x.subject, x.money or 0, 0, x.days, x.qty and 1 or nil, false, false, false, false, false, x.qty, x.link end
function GetInboxInvoiceInfo(i) local x = MAIL[i]; if x.inv then return table.unpack(x.inv, 1, 11) end end
SERVERTIME = 5000000
Fire("MAIL_SHOW"); RunTimers()
local s3, s4 = M.Data().sales[3], M.Data().sales[4]
ASSERT(s3 and s3.sold == 3 and s3.expired == 5, "copper bar: 3 sold, 5 expired")
ASSERT(s4 and s4.sold == 0 and s4.expired == 2, "tin bar: 2 expired")
ASSERT(M.mailStats.unresolved == 1, "an invoice for an item CraftRank does not track is counted as unresolved")
ASSERT(s3.by.Jon.sold == 3 and s3.by.Jon.expired == 5, "kept per character")
ASSERT(M.SoldText(M.Sold(3)) == "You sold 3 of 8 (5 expired)", M.SoldText(M.Sold(3)))
-- the mailbox is read over and over: nothing is counted twice, even as the days left tick down
for i = 1, 3 do Fire("MAIL_INBOX_UPDATE"); RunTimers() end
local function tick(sec) SERVERTIME = SERVERTIME + sec; for _, x in ipairs(MAIL) do x.days = x.days - sec / 86400 end end
tick(7200)
Fire("MAIL_INBOX_UPDATE"); RunTimers()
ASSERT(M.Data().sales[3].sold == 3 and M.Data().sales[3].expired == 5 and M.Data().sales[4].expired == 2, "no double counting")
-- a new identical sale (expires later) is a new mail; two in one pass are two
tick(7200)
table.insert(MAIL, { subject = "Auction successful: Copper Bar", money = 500, days = 30, inv = { "seller", "Copper Bar", "Bob", 500, 0, 0, 0, 0, 0, 0, 3 } })
table.insert(MAIL, { subject = "Auction successful: Copper Bar", money = 500, days = 30, inv = { "seller", "Copper Bar", "Bob", 500, 0, 0, 0, 0, 0, 0, 3 } })
Fire("MAIL_INBOX_UPDATE"); RunTimers()
ASSERT(M.Data().sales[3].sold == 9, "two new sales counted once each: " .. M.Data().sales[3].sold)
-- mail only counts while the mailbox is open
Fire("MAIL_CLOSED")
table.insert(MAIL, { subject = "Auction expired: Copper Bar", days = 25, qty = 7, link = "item:3" })
Fire("MAIL_INBOX_UPDATE"); RunTimers()
ASSERT(M.Data().sales[3].expired == 5, "closed mailbox: not read")
Fire("MAIL_SHOW"); RunTimers()
ASSERT(M.Data().sales[3].expired == 12, "read when it opens")
-- sell-through marker
local sales = M.Sold(3)
ASSERT(sales.sold == 9 and sales.expired == 12 and sales.attempts == 21, "pooled counts")
-- old expiry records go away
SERVERTIME = SERVERTIME + 40 * 86400
MAIL = {}
Fire("MAIL_INBOX_UPDATE"); RunTimers()
ASSERT(next(M.Data().mails) == nil, "records of vanished mails are dropped")
-- API failures
function GetInboxHeaderInfo() error("boom") end
Fire("MAIL_INBOX_UPDATE"); RunTimers()
GetInboxHeaderInfo = nil
Fire("MAIL_INBOX_UPDATE"); RunTimers()
ASSERT(true, "missing mail API: nothing happens")
""")
print("ok: market mail")

