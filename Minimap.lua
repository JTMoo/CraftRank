local _, ns = ...

-- Ways to open the window besides /crank:
--   1. Own minimap button (drag to move around the minimap, hide with /crank minimap)
--   2. The client's addon menu on the minimap (AddonCompartmentFunc in the .toc)

local ICON = "Interface\\Icons\\INV_Misc_Coin_02"
local button

local function showTooltip(owner)
  GameTooltip:SetOwner(owner, "ANCHOR_LEFT")
  GameTooltip:AddLine("CraftRank")
  GameTooltip:AddLine("Click: open or close the window", 1, 1, 1)
  GameTooltip:AddLine("Drag: move this button", 1, 1, 1)
  GameTooltip:AddLine("/crank minimap hides it", 0.6, 0.6, 0.6)
  GameTooltip:Show()
end

local function place()
  local a = math.rad(ns.db.settings.minimap.angle or 200)
  local r = (Minimap:GetWidth() / 2) + 5
  button:ClearAllPoints()
  button:SetPoint("CENTER", Minimap, "CENTER", math.cos(a) * r, math.sin(a) * r)
end

local function onDragUpdate()
  local mx, my = Minimap:GetCenter()
  local scale = Minimap:GetEffectiveScale()
  local cx, cy = GetCursorPosition()
  cx, cy = cx / scale, cy / scale
  ns.db.settings.minimap.angle = math.deg(math.atan2(cy - my, cx - mx)) % 360
  place()
end

function ns.UpdateMinimapButton()
  if not button then return end
  button:SetShown(not ns.db.settings.minimap.hide)
end

function ns.InitMinimap()
  if button or not Minimap then return end
  button = CreateFrame("Button", "CraftRankMinimapButton", Minimap)
  button:SetSize(31, 31)
  button:SetFrameStrata("MEDIUM")
  button:SetFrameLevel(8)
  button:RegisterForClicks("AnyUp")
  button:RegisterForDrag("LeftButton")
  button:SetHighlightTexture("Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight")

  local icon = button:CreateTexture(nil, "BACKGROUND")
  icon:SetTexture(ICON)
  icon:SetSize(20, 20)
  icon:SetPoint("TOPLEFT", 7, -5)
  icon:SetTexCoord(0.05, 0.95, 0.05, 0.95)

  local border = button:CreateTexture(nil, "OVERLAY")
  border:SetTexture("Interface\\Minimap\\MiniMap-TrackingBorder")
  border:SetSize(53, 53)
  border:SetPoint("TOPLEFT")

  button:SetScript("OnClick", function() ns.ToggleUI() end)
  button:SetScript("OnEnter", showTooltip)
  button:SetScript("OnLeave", function() GameTooltip:Hide() end)
  button:SetScript("OnDragStart", function(self)
    GameTooltip:Hide()
    self:SetScript("OnUpdate", onDragUpdate)
  end)
  button:SetScript("OnDragStop", function(self) self:SetScript("OnUpdate", nil) end)

  place()
  ns.UpdateMinimapButton()
end

-- Addon menu on the minimap (named in CraftRank.toc). Globals by design.
function CraftRank_OnAddonCompartmentClick()
  ns.ToggleUI()
end

function CraftRank_OnAddonCompartmentEnter(_, btn)
  showTooltip(btn)
end

function CraftRank_OnAddonCompartmentLeave()
  GameTooltip:Hide()
end
