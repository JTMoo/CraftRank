local _, ns = ...

-- Ways to open the window besides /crank:
--   1. Own minimap button (drag to move around the minimap, hide with /crank minimap)
--   2. The client's addon menu on the minimap (AddonCompartmentFunc in the .toc)

local ICON = "Interface\\AddOns\\CraftRank\\Media\\LogoMinimap"
local button

local function showTooltip(owner)
  GameTooltip:SetOwner(owner, "ANCHOR_LEFT")
  GameTooltip:AddLine("CraftRank " .. ns.version)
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
  button:RegisterForDrag("LeftButton")
  button:SetHighlightTexture("Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight")

  local icon = button:CreateTexture(nil, "BACKGROUND")
  icon:SetTexture(ICON)
  icon:SetSize(20, 20)
  icon:SetPoint("TOPLEFT", 7, -5)
  icon:SetTexCoord(0.04, 0.96, 0.04, 0.96)

  local border = button:CreateTexture(nil, "OVERLAY")
  border:SetTexture("Interface\\Minimap\\MiniMap-TrackingBorder")
  border:SetSize(53, 53)
  border:SetPoint("TOPLEFT")

  ns.OnClick(button, function() ns.ToggleUI() end, function() ns.ToggleUI() end) -- both buttons toggle (it registered "AnyUp" before)
  ns.OnScript(button, "OnEnter", showTooltip)
  ns.OnScript(button, "OnLeave", function() GameTooltip:Hide() end)
  ns.OnScript(button, "OnDragStart", function(self)
    GameTooltip:Hide()
    ns.OnScript(self, "OnUpdate", onDragUpdate)
  end)
  ns.OnScript(button, "OnDragStop", function(self) ns.OnScript(self, "OnUpdate", nil) end)

  place()
  ns.UpdateMinimapButton()
end

-- Addon menu on the minimap (named in CraftRank.toc). Globals by design.
CraftRank_OnAddonCompartmentClick = ns.Safe(function()
  ns.ToggleUI()
end, "addon menu click")

CraftRank_OnAddonCompartmentEnter = ns.Safe(function(_, btn)
  showTooltip(btn)
end, "addon menu hover")

CraftRank_OnAddonCompartmentLeave = ns.Safe(function()
  GameTooltip:Hide()
end, "addon menu leave")
