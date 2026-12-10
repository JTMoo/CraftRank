-- Minimal WoW API mock for running the CraftRank addon files under plain Lua (via lupa).
wipe = function(t) for k in pairs(t) do t[k] = nil end return t end
tinsert = table.insert
strsplit = function(sep, s) local out = {}; for part in (s .. sep):gmatch("(.-)" .. sep:gsub("%p", "%%%0")) do out[#out + 1] = part end return table.unpack(out) end
SlashCmdList = {}
-- hooksecurefunc(table, name, fn) or hooksecurefunc(name, fn): fn runs after the original, which stays in place
function hooksecurefunc(a, b, c)
  local tbl, name, fn = _G, a, b
  if type(a) == "table" then tbl, name, fn = a, b, c end
  local orig = tbl[name]
  if type(orig) ~= "function" then error("hooksecurefunc: no function " .. tostring(name)) end
  tbl[name] = function(...) local r = table.pack(orig(...)); fn(...); return table.unpack(r, 1, r.n) end
end
UISpecialFrames = {}
Enum = { CraftingReagentType = { Modifying = 0, Basic = 1, Finishing = 2, Automatic = 3 } }

-- Frames: every object is a table that records its parent and children so tests can walk the tree.
-- Unknown methods are no-ops returning the object (SetPoint, SetSize, ...).
ALL = {}
local handlers = {}
local widgetMethods = {}
local function new(kind, name, parent, template)
  local f = { _kind = kind, _name = name, _parent = parent, _template = template, _shown = true,
              _text = "", _scripts = {}, _hooks = {}, _children = {}, _points = {}, _w = 0, _h = 0 }
  setmetatable(f, { __index = function(t, k)
    if widgetMethods[k] then return widgetMethods[k] end
    -- Blizzard methods start with an uppercase letter; lowercase keys are plain fields (nil when unset).
    if type(k) == "string" and k:match("^%u") then return function(self) return self end end
  end })
  if parent and parent._children then table.insert(parent._children, f) end
  if name then _G[name] = f end
  table.insert(ALL, f)
  if template then
    -- Children that Blizzard templates create through parentKey.
    if template:find("FauxScrollFrameTemplate") then
      f.ScrollBar = new("Slider", name and (name .. "ScrollBar"), f)
      f.ScrollBar.ScrollUpButton = new("Button", nil, f.ScrollBar)
      f.ScrollBar.ScrollDownButton = new("Button", nil, f.ScrollBar)
      f.ScrollChildFrame = new("Frame", nil, f)
      f.ScrollBar._min, f.ScrollBar._max, f.ScrollBar._value = 0, 0, 0
      -- UIPanelScrollBar_OnValueChanged: the scroll bar drives the scroll frame.
      f.ScrollBar._OnValueChanged = function(bar, v)
        local fn = f._scripts.OnVerticalScroll; if fn then fn(f, v) end
      end
    end
    if template:find("SearchBoxTemplate") then
      f.Instructions = new("FontString", nil, f)
      f.clearButton = new("Button", nil, f)
      f.searchIcon = new("Texture", nil, f)
    end
  end
  return f
end
local function setShown(f, shown)
  shown = shown and true or false
  if f._shown == shown then return end
  f._shown = shown
  local fn = f._scripts[shown and "OnShow" or "OnHide"]
  if fn then fn(f) end
  for _, h in ipairs(f._hooks[shown and "OnShow" or "OnHide"] or {}) do h(f) end
end
widgetMethods.Show = function(f) setShown(f, true) end
widgetMethods.Hide = function(f) setShown(f, false) end
widgetMethods.SetShown = function(f, s) setShown(f, s) end
widgetMethods.IsShown = function(f) return f._shown end
widgetMethods.IsVisible = function(f)
  while f do if not f._shown then return false end f = f._parent end
  return true
end
widgetMethods.SetText = function(f, t)
  f._text = t == nil and "" or tostring(t)
  local fn = f._scripts.OnTextChanged
  if fn then fn(f, false) end
  for _, h in ipairs(f._hooks.OnTextChanged or {}) do h(f, false) end
end
widgetMethods.GetText = function(f) return f._text end
widgetMethods.SetNumber = function(f, n) widgetMethods.SetText(f, tostring(n)) end
widgetMethods.GetNumber = function(f) return tonumber(f._text) or 0 end
widgetMethods.SetChecked = function(f, c) f._checked = c and true or false end
widgetMethods.GetChecked = function(f) return f._checked end
widgetMethods.SetScript = function(f, s, fn) f._scripts[s] = fn end
widgetMethods.GetScript = function(f, s) return f._scripts[s] end
widgetMethods.HookScript = function(f, s, fn) f._hooks[s] = f._hooks[s] or {}; table.insert(f._hooks[s], fn) end
widgetMethods.RegisterEvent = function(f, e) handlers[e] = handlers[e] or {}; table.insert(handlers[e], f) end
widgetMethods.UnregisterEvent = function(f, e)
  for i, h in ipairs(handlers[e] or {}) do if h == f then table.remove(handlers[e], i) break end end
end
widgetMethods.GetName = function(f) return f._name end
widgetMethods.GetParent = function(f) return f._parent end
widgetMethods.SetParent = function(f, parent)
  local old = f._parent
  if old and old._children then for i, c in ipairs(old._children) do if c == f then table.remove(old._children, i); break end end end
  f._parent = parent
  if parent and parent._children then table.insert(parent._children, f) end
end
widgetMethods.SetSize = function(f, w, h) f._w, f._h = w, h end
widgetMethods.SetWidth = function(f, w) f._w = w end
widgetMethods.SetHeight = function(f, h) f._h = h end
widgetMethods.GetWidth = function(f) return f._w end
widgetMethods.GetHeight = function(f) return f._h end
widgetMethods.SetPoint = function(f, ...) table.insert(f._points, { ... }) end
widgetMethods.ClearAllPoints = function(f) f._points = {} end
-- Layout: rects resolve the way the client does it (anchor chain, size from SetSize). A frame without a size
-- has no rect (nil, like a frame that was never laid out); a root frame without points sits in the middle of UIParent.
-- SetRect(l, b, w, h) pins a rect for a test. y points up, like the client.
local SCREEN_W, SCREEN_H = 1920, 1080
local function anchorXY(rect, point)
  local l, b, w, h = rect[1], rect[2], rect[3], rect[4]
  local x = (point:find("LEFT") and l) or (point:find("RIGHT") and l + w) or (l + w / 2)
  local y = (point:find("BOTTOM") and b) or (point:find("TOP") and b + h) or (b + h / 2)
  return x, y
end
local function rectOf(f, depth)
  depth = (depth or 0) + 1
  if depth > 20 then return nil end
  if f._rect then return f._rect end
  if f == _G.UIParent and #f._points == 0 then return { 0, 0, SCREEN_W, SCREEN_H } end
  local w, h = f._w, f._h
  if not w or w <= 0 or not h or h <= 0 then return nil end
  local p = f._points[#f._points]
  if not p then
    local ref = rectOf(_G.UIParent or f, depth)
    return ref and { ref[1] + (ref[3] - w) / 2, ref[2] + (ref[4] - h) / 2, w, h } or nil
  end
  local point, rel, relPoint, x, y = p[1], p[2], p[3], p[4], p[5]
  if type(rel) == "number" then x, y, rel, relPoint = rel, relPoint, nil, nil end
  rel = rel or f._parent or _G.UIParent
  if type(rel) == "string" then rel = _G[rel] end
  local rr = rel and rectOf(rel, depth)
  if not rr then return nil end
  local ax, ay = anchorXY(rr, relPoint or point)
  ax, ay = ax + (tonumber(x) or 0), ay + (tonumber(y) or 0)
  local l = (point:find("LEFT") and ax) or (point:find("RIGHT") and ax - w) or (ax - w / 2)
  local b = (point:find("BOTTOM") and ay) or (point:find("TOP") and ay - h) or (ay - h / 2)
  return { l, b, w, h }
end
widgetMethods.SetRect = function(f, l, b, w, h) f._rect = { l, b, w, h }; f._w, f._h = w, h end
widgetMethods.GetRect = function(f) local r = rectOf(f); if r then return r[1], r[2], r[3], r[4] end end
widgetMethods.GetLeft = function(f) local r = rectOf(f); return r and r[1] end
widgetMethods.GetBottom = function(f) local r = rectOf(f); return r and r[2] end
widgetMethods.GetRight = function(f) local r = rectOf(f); return r and r[1] + r[3] end
widgetMethods.GetTop = function(f) local r = rectOf(f); return r and r[2] + r[4] end
widgetMethods.GetNumPoints = function(f) return #f._points end
widgetMethods.GetPoint = function(f, i)
  local p = f._points[i or #f._points]
  if not p then return end
  local rel = p[2]
  if type(rel) ~= "table" then return table.unpack(p, 1, 5) end
  return p[1], rel, p[3] or p[1], p[4] or 0, p[5] or 0
end
local REGION = { FontString = true, Texture = true }
widgetMethods.GetObjectType = function(f) return f._kind end
widgetMethods.GetChildren = function(f)
  local out = {}
  for _, c in ipairs(f._children) do if not REGION[c._kind] then out[#out + 1] = c end end
  return table.unpack(out)
end
widgetMethods.GetStringWidth = function(f)
  if MEASURE then return MEASURE(f._text, f._font) end -- tools/render_preview.py measures with a real font
  return #(f._text:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("|A.-|a", "XX")) * 6
end
widgetMethods.CreateFontString = function(f, name, layer, template)
  local fs = new("FontString", name, f); fs._layer, fs._font = layer, template; return fs
end
widgetMethods.CreateTexture = function(f, name, layer, template)
  local t = new("Texture", name, f); t._layer = layer; return t
end
-- Layout facts the preview renderer (tools/render_preview.py) reads; the tests never look at them.
widgetMethods.SetAllPoints = function(f, rel) f._allPoints = rel or true end
widgetMethods.SetFrameStrata = function(f, v) f._strata = v end
widgetMethods.SetFrameLevel = function(f, v) f._level = v end
widgetMethods.GetFrameLevel = function(f) return f._level or ((f._parent and widgetMethods.GetFrameLevel(f._parent) or 0) + 1) end
widgetMethods.SetFontObject = function(f, v) f._font = v end
widgetMethods.SetJustifyH = function(f, v) f._justifyH = v end
widgetMethods.SetJustifyV = function(f, v) f._justifyV = v end
widgetMethods.SetWordWrap = function(f, v) f._wrap = v end
widgetMethods.SetTextColor = function(f, r, g, b, a) f._textColor = { r, g, b, a } end
widgetMethods.SetColorTexture = function(f, r, g, b, a) f._color = { r, g, b, a } end
widgetMethods.SetTexture = function(f, v) f._texture = v end
widgetMethods.SetDesaturated = function(f, v) f._desaturated = v and true or false end
widgetMethods.SetAtlas = function(f, v) f._atlas = v end
widgetMethods.SetVertexColor = function(f, r, g, b, a) f._vertex = { r, g, b, a } end
widgetMethods.SetAlpha = function(f, v) f._alpha = v end
widgetMethods.HasFocus = function(f) return f._focus and true or false end
widgetMethods.SetID = function(f, id) f._id = id end
widgetMethods.GetID = function(f) return f._id or 0 end
widgetMethods.SetEnabled = function(f, e) f._enabled = e end
widgetMethods.Enable = function(f) f._enabled = true end
widgetMethods.Disable = function(f) f._enabled = false end
widgetMethods.IsEnabled = function(f) return f._enabled ~= false end
-- Mouse facts the UI audit (tools/audit_ui.py) reads: frames take the mouse only when they are Buttons or were told to.
widgetMethods.EnableMouse = function(f, v) f._mouse = v and true or false end
widgetMethods.IsMouseEnabled = function(f)
  if f._mouse ~= nil then return f._mouse end
  local k = f._kind
  return k == "Button" or k == "CheckButton" or k == "EditBox" or k == "Slider" or k == "DropdownButton"
end
widgetMethods.RegisterForClicks = function(f, ...) f._clicks = { ... } end
widgetMethods.SetHighlightTexture = function(f, v) f._highlight = v or true end
widgetMethods.LockHighlight = function(f) f._locked = true end
widgetMethods.UnlockHighlight = function(f) f._locked = false end
widgetMethods.SetPropagateMouseClicks = function(f, v) f._propagateClicks = v end
widgetMethods.SetPropagateMouseMotion = function(f, v) f._propagateMotion = v end
-- Slider
widgetMethods.SetMinMaxValues = function(f, a, b) f._min, f._max = a, b end
widgetMethods.GetMinMaxValues = function(f) return f._min or 0, f._max or 0 end
widgetMethods.SetValue = function(f, v)
  if f._min then v = math.max(f._min, math.min(f._max, v)) end
  if f._value == v then return end
  f._value = v
  if f._OnValueChanged_set ~= false and f._scripts.OnValueChanged then f._scripts.OnValueChanged(f, v) end
  if f._OnValueChanged then f._OnValueChanged(f, v) end
end
widgetMethods.GetValue = function(f) return f._value or 0 end
-- Click simulation: Click("RightButton") runs OnClick(self, button).
-- Like the client: a Button only reacts to the buttons it registered for (default: the left one).
widgetMethods.Click = function(f, button)
  if f._kind == "Button" or f._kind == "CheckButton" then
    local want = (button == "RightButton") and "RightButtonUp" or "LeftButtonUp"
    local ok = not f._clicks and want == "LeftButtonUp"
    for _, c in ipairs(f._clicks or {}) do if c == want or c == "AnyUp" then ok = true end end
    if not ok then return end
    if f._enabled == false then return end
  end
  local fn = f._scripts.OnClick
  if fn then fn(f, button or "LeftButton") end
  for _, h in ipairs(f._hooks.OnClick or {}) do h(f, button or "LeftButton") end
end
-- Dropdown (WowStyle1DropdownTemplate)
widgetMethods.SetupMenu = function(f, gen) f._menuGen = gen end
widgetMethods.GenerateMenu = function(f) end

-- PanelTemplates_TabResize(tab, padding, absoluteSize, minWidth): width follows the text (6 per character) like the client's font.
function PanelTemplates_TabResize(tab, padding, absoluteSize, minWidth)
  local w = absoluteSize or ((#(tab._text or "") * 6) + (padding or 20))
  tab._w = math.max(w, minWidth or 0); tab._h = 32
end
-- Blizzard's tab helpers (SharedUIPanelTemplates.lua): numTabs / selectedTab on the frame, the selected tab disabled.
function PanelTemplates_SetNumTabs(f, n) f.numTabs = n end
function PanelTemplates_SetTab(f, id)
  f.selectedTab = id
  for i = 1, f.numTabs or 0 do
    local t = _G[f:GetName() .. "Tab" .. i]
    if t then if i == id then t:Disable() else t:Enable() end end
  end
end

function CreateFrame(kind, name, parent, template) return new(kind, name, parent, template) end
-- Opens a dropdown's menu against a recording root description. Returns the list of radio/button entries.
function OpenMenu(dd)
  local entries = {}
  local root = {}
  function root:CreateRadio(text, isSelected, setSelected, data)
    local e = { text = text, isSelected = isSelected, setSelected = setSelected, data = data }
    entries[#entries + 1] = e
    return e
  end
  root.CreateButton = root.CreateRadio
  root.CreateCheckbox = root.CreateRadio
  function root:CreateDivider() entries.dividerAt = #entries end
  function root:SetTag() end
  dd._menuGen(dd, root)
  return entries
end
function Fire(e, ...) for _, f in ipairs(handlers[e] or {}) do if f._scripts.OnEvent then f._scripts.OnEvent(f, e, ...) end end end

-- Walk helpers for tests
function FindAll(pred, root)
  local out = {}
  local function walk(f) if pred(f) then out[#out + 1] = f end for _, c in ipairs(f._children) do walk(c) end end
  walk(root)
  return out
end
function FindByText(root, text)
  for _, f in ipairs(FindAll(function(x) return x._text and x._text:find(text, 1, true) end, root)) do return f end
end

local timers = {}
C_Timer = { After = function(_, fn) table.insert(timers, fn) end }
-- Runs every pending timer, including ones queued by timers (chunked work), up to a safety limit.
function RunTimers()
  for _ = 1, 500 do
    if #timers == 0 then return end
    local t = timers; timers = {}
    for _, fn in ipairs(t) do fn() end
  end
end
function UnitName() return "Jon" end
function UnitGUID() return nil end
function GetRealmName() return "Realm" end
function GetBuildInfo() return "1.60.1", "71309", "", 16001 end
function GetMoneyString(c) return string.format("%dg%02ds%02dc", c//10000, (c//100)%100, c%100) end
PRINTS = {}
print = function(...) local t={...}; for i=1,#t do t[i]=tostring(t[i]) end; table.insert(PRINTS, table.concat(t," ")) end
IsShiftKeyDown = function() return false end

IsControlKeyDown = function() return false end
IsAltKeyDown = function() return false end
-- Sounds: the tests read SOUNDS (ids played, in order).
SOUNDKIT = { IG_MAINMENU_OPTION_CHECKBOX_ON = 856, IG_MAINMENU_OPTION_CHECKBOX_OFF = 857, IG_CHARACTER_INFO_TAB = 841 }
SOUNDS = {}
function PlaySound(id) table.insert(SOUNDS, id); return true, 1 end
-- Context menu: MenuUtil.CreateContextMenu(owner, generator) opens a recording menu; MENU.entries lists what it holds.
MENU = nil
local function menuRoot(entries)
  local root = {}
  local function add(kind, text, cb)
    local e = { kind = kind, text = text, cb = cb, enabled = true }
    function e:SetEnabled(v) self.enabled = v and true or false; return self end
    function e:SetTooltip(fn) self.tooltip = fn; return self end
    entries[#entries + 1] = e
    return e
  end
  function root:CreateTitle(text) return add("title", text) end
  function root:CreateButton(text, cb) return add("button", text, cb) end
  function root:CreateCheckbox(text, isSel, onSel) local e = add("checkbox", text, onSel); e.isSelected = isSel; return e end
  function root:CreateDivider() return add("divider") end
  return root
end
MenuUtil = { CreateContextMenu = function(owner, gen, ...)
  local entries = {}
  gen(owner, menuRoot(entries), ...)
  MENU = { owner = owner, entries = entries }
  return MENU
end }
DRESSED = {}
function DressUpItemLink(link) table.insert(DRESSED, link); return not tostring(link):find("item:9999", 1, true) end

-- FauxScrollFrame helpers, ported from Blizzard_SharedXML/SecureScrollTemplates.lua
function FauxScrollFrame_Update(frame, numItems, numToDisplay, buttonHeight)
  local bar = frame.ScrollBar
  local show
  if numItems > numToDisplay then frame:Show(); show = 1 else bar:SetValue(0); frame:Hide() end
  if frame:IsShown() then
    local maxRange = math.max(0, (numItems - numToDisplay) * buttonHeight)
    bar:SetMinMaxValues(0, maxRange)
    bar:SetValueStep(buttonHeight)
    frame.ScrollChildFrame:SetHeight(numItems * buttonHeight)
  end
  return show
end
function FauxScrollFrame_OnVerticalScroll(self, value, itemHeight, updateFunction)
  self.ScrollBar:SetValue(value)
  self.offset = math.floor((value / itemHeight) + 0.5)
  if updateFunction then updateFunction(self) end
end
function FauxScrollFrame_GetOffset(frame) return frame.offset or 0 end
function FauxScrollFrame_SetOffset(frame, offset) frame.offset = offset end

-- Text of the clickable parts of the UI, for tests: the onboarding checklist, the help strip and the status line.
function ONBOARD(frame)
  local o = frame.onboard
  if not (o and o:IsShown()) then return nil end
  local t = {}
  if o.title:IsShown() then t[#t + 1] = o.title._text end
  for _, b in ipairs(o.lines) do if b:IsShown() then t[#t + 1] = b.text._text end end
  if o.why:IsShown() then t[#t + 1] = o.why._text end
  return (table.concat(t, "\n"):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""))
end
-- The entry of the open context menu with this text.
function MenuEntry(text)
  for _, e in ipairs(MENU and MENU.entries or {}) do if e.text == text then return e end end
end
