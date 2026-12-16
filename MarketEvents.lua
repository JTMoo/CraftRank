local _, ns = ...

-- Market volume, what happens by itself: the automatic scan when the auction house opens (setting autoScan, default
-- off; M.AutoCheck and M.AutoStatus say why it did or did not run), the event frame that starts the readers (scan,
-- browse results, mailbox) and the auction house closing. Loaded last of the Market files.

local M = ns.Market
local P = ns.MarketPriv
local changed = P.changed
local floor = math.floor
local onReplicate, onBrowse = P.onReplicate, P.onBrowse
local mailOpen = false -- the mailbox is open (MAIL_SHOW to MAIL_CLOSED)

-- ---- Scanning when the auction house opens (setting autoScan, default off)
--
-- AUCTION_HOUSE_SHOW starts a timer (AUTO_DELAY, so Blizzard's window and other addons settle first); then M.AutoCheck
-- decides. A scan starts only when all of these hold: the setting is on, no scan of ours is running, our last
-- scan is older than autoScanGap minutes (ReplicateItems is throttled by the server), no other addon is
-- reading the list (a list update was seen in the last AUTO_QUIET seconds) and the player is not in combat
-- (it then starts when combat ends, while the window is still open). The scan itself is the normal chunked one.
-- The reason for a skip is kept for the AH tab (M.AutoStatus).

local autoState        -- { kind, at }: what the last check decided
local autoSeq = 0      -- bumped when the window opens or closes: older timers do nothing
local autoCombat       -- a check was skipped for combat and is repeated when combat ends
local lastListEvent    -- ns.Clock() of the last REPLICATE_ITEM_LIST_UPDATE

function M.AutoGapMinutes()
  local g = tonumber(ns.db and ns.db.settings.autoScanGap) or M.AUTO_GAP
  return math.max(1, math.min(1440, floor(g)))
end

-- true, or false and why: "off", "unavailable", "closed", "busy", "gap", "other", "combat".
function M.AutoCheck()
  if not ns.db.settings.autoScan then return false, "off" end
  if not M.Available() then return false, "unavailable" end
  if not ns.AH.IsOpen() then return false, "closed" end
  if M.Scanning() or M.Waiting() then return false, "busy" end
  local age = M.ScanAge()
  if age and age < M.AutoGapMinutes() * 60 then return false, "gap" end
  if lastListEvent and ns.Clock() - lastListEvent < M.AUTO_QUIET then return false, "other" end
  if InCombatLockdown and InCombatLockdown() then return false, "combat" end
  return true
end

-- Runs the check and starts the scan. Returns true when a scan was requested.
function M.TryAutoScan()
  local ok, why = M.AutoCheck()
  autoCombat = false
  if not ok then
    if why == "off" or why == "closed" then autoState = nil
    else
      autoState = { kind = why, at = ns.Clock() }
      autoCombat = why == "combat"
    end
    changed()
    return false
  end
  local started = M.RequestScan()
  autoState = { kind = started and "started" or "failed", at = ns.Clock() }
  changed()
  return started
end

local function minutesText(sec)
  if sec < 60 then return "under a minute" end
  if sec < 7200 then return ("%d min"):format(math.ceil(sec / 60)) end
  return ("%d h"):format(math.ceil(sec / 3600))
end

-- One sentence for the AH tab (and the checkbox tooltip): why the automatic scan did or did not run. nil
-- before the first check of an opening.
function M.AutoStatus()
  if not (ns.db and ns.db.settings.autoScan) then return "Auto-scan off." end
  local a = autoState
  if not a then return nil end
  if a.kind == "started" then return "Auto-scan started." end
  if a.kind == "failed" then return "Auto-scan could not start." end
  if a.kind == "gap" then
    local age = M.ScanAge() or 0
    local left = M.AutoGapMinutes() * 60 - age
    if left <= 0 then return "Auto-scan runs next time the AH opens." end
    return ("Next auto-scan in %s."):format(minutesText(left))
  end
  if a.kind == "busy" then return "Auto-scan skipped: a scan is running." end
  if a.kind == "other" then return "Auto-scan skipped: another addon is scanning." end
  if a.kind == "combat" then return "Auto-scan waits for combat to end." end
  if a.kind == "unavailable" then return "Auto-scan not possible on this client." end
end

local function onAHShow()
  autoSeq = autoSeq + 1
  local mine = autoSeq
  autoState, autoCombat = nil, false
  if not ns.db.settings.autoScan then return end
  ns.After(M.AUTO_DELAY, function() if mine == autoSeq then M.TryAutoScan() end end, "market auto scan")
end

local function onCombatEnd()
  if not autoCombat then return end
  autoCombat = false
  local mine = autoSeq
  ns.After(M.AUTO_DELAY, function() if mine == autoSeq and ns.AH.IsOpen() then M.TryAutoScan() end end, "market auto scan")
end

-- ---- Events

local onReplicateDebounced = ns.Debounce(3, onReplicate, "market replicate")
local onBrowseDebounced = ns.Debounce(1, onBrowse, "market browse")
local onMailDebounced = ns.Debounce(1, function() if mailOpen then M.ProcessMail() end end, "market mail")

local f = CreateFrame("Frame")
for _, e in ipairs({ "REPLICATE_ITEM_LIST_UPDATE", "AUCTION_HOUSE_BROWSE_RESULTS_UPDATED",
                     "AUCTION_HOUSE_BROWSE_RESULTS_ADDED", "MAIL_SHOW", "MAIL_CLOSED", "MAIL_INBOX_UPDATE",
                     "AUCTION_HOUSE_SHOW", "PLAYER_REGEN_ENABLED", "AUCTION_HOUSE_THROTTLED_MESSAGE_DROPPED" }) do
  pcall(f.RegisterEvent, f, e) -- an event this client does not know is skipped
end
ns.OnScript(f, "OnEvent", function(_, event)
  if not ns.db then return end
  if event == "REPLICATE_ITEM_LIST_UPDATE" then lastListEvent = ns.Clock(); P.noteListEvent(); onReplicateDebounced()
  elseif event == "AUCTION_HOUSE_THROTTLED_MESSAGE_DROPPED" then P.noteDropped()
  elseif event == "AUCTION_HOUSE_SHOW" then onAHShow()
  elseif event == "PLAYER_REGEN_ENABLED" then onCombatEnd()
  elseif event == "AUCTION_HOUSE_BROWSE_RESULTS_UPDATED" or event == "AUCTION_HOUSE_BROWSE_RESULTS_ADDED" then onBrowseDebounced()
  elseif event == "MAIL_SHOW" then mailOpen = true; onMailDebounced()
  elseif event == "MAIL_CLOSED" then mailOpen = false
  elseif event == "MAIL_INBOX_UPDATE" then onMailDebounced() end
end, "market event")

-- A closed auction house stops a running read; a waiting scan is forgotten.
function ns.MarketAHChanged(opened)
  if not opened then
    autoSeq, autoCombat = autoSeq + 1, false
    P.abandon()
  end
  changed()
end
