local _, ns = ...

-- The status line under the lists (moved out of UI.lua in 0.27.0): the clickable parts, laid out on two lines.
-- UI.lua builds the parts (statusParts) and calls ns.UIStatus.Build once and ns.UIStatus.Set on every refresh.

-- ---- Status line: parts you can hover and click. Each part is { text, title, body, hint, click }; a part without
-- `click` is a plain label.
local STATUS_SLOTS, STATUS_SEP, STATUS_LINE_H = 12, 14, 13
local statusBar

local function buildStatusBar(parent, width)
  local bar = CreateFrame("Frame", nil, parent)
  bar:SetPoint("BOTTOMLEFT", parent, "BOTTOMLEFT", 14, 8)
  bar:SetSize(width, STATUS_LINE_H * 2)
  bar.buttons, bar.labels, bar.seps = {}, {}, {}
  for i = 1, STATUS_SLOTS do
    local b = CreateFrame("Button", nil, bar)
    b:SetHeight(12)
    ns.AddHighlight(b, ns.HOVER_STATUS)
    b.text = b:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    b.text:SetPoint("LEFT", b, "LEFT", 2, 0)
    b.text:SetTextColor(0.62, 0.78, 1)
    b.text.craftRankLink = true
    ns.OnClick(b, function(self)
      if self.part and self.part.click then return self.part.click() end
      return false
    end, nil, "status part")
    ns.OnHover(b, function(tt, self)
      local p = self.part
      if not p then return false end
      tt:AddLine(p.title or p.text, 1, 1, 1)
      if p.body then tt:AddLine(p.body, 0.8, 0.8, 0.8, true) end
      if p.hint then tt:AddLine(p.hint, 0.4, 1, 0.4, true) end
    end, "ANCHOR_TOP")
    bar.buttons[i] = b
    bar.labels[i] = bar:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    local sep = bar:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    sep:SetText("|")
    sep:SetTextColor(0.35, 0.35, 0.35)
    bar.seps[i] = sep
  end
  statusBar = bar
  return bar
end

local statusCurrent = {}

local function setStatus(parts)
  local bar = statusBar
  if not bar then return end
  statusCurrent = parts
  for i = 1, STATUS_SLOTS do bar.buttons[i]:Hide(); bar.labels[i]:Hide(); bar.seps[i]:Hide() end
  local maxW = bar:GetWidth()
  local nb, nl, x, line = 0, 0, 0, 0
  for i, p in ipairs(parts) do
    if i > STATUS_SLOTS then break end
    local obj, fs
    if p.click then
      nb = nb + 1
      obj, fs = bar.buttons[nb], bar.buttons[nb].text
      obj.part = p
    else
      nl = nl + 1
      obj, fs = bar.labels[nl], bar.labels[nl]
    end
    fs:SetText(p.text)
    local w = (fs:GetStringWidth() or 0) + (p.click and 4 or 0)
    if x > 0 and x + STATUS_SEP + w > maxW then x, line = 0, line + 1 end
    if line >= 2 then break end -- two lines is all the window has room for
    if x > 0 then
      local sep = bar.seps[nb + nl]
      sep:ClearAllPoints()
      sep:SetPoint("TOPLEFT", bar, "TOPLEFT", x + 4, -(line * STATUS_LINE_H) - 1)
      sep:Show()
      x = x + STATUS_SEP
    end
    obj:ClearAllPoints()
    obj:SetPoint("TOPLEFT", bar, "TOPLEFT", x, -(line * STATUS_LINE_H))
    if p.click then obj:SetSize(w, 12) end
    obj:Show()
    x = x + w
  end
end

-- The status line as one text (for tests and /crank debug-style output).
function ns.StatusText()
  local out = {}
  for _, p in ipairs(statusCurrent) do out[#out + 1] = p.text end
  return table.concat(out, "  |  ")
end

-- The parts of the status line of the current tab.

ns.UIStatus = { Build = buildStatusBar, Set = setStatus }
