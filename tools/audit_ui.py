#!/usr/bin/env python3
"""Audits CraftRank's mouse handling in every UI state of the preview tool (tools/render_preview.py STATES).

    python3 tools/audit_ui.py [--only shopping] [--list]

For each state the addon runs in the mock WoW runtime (tests/wow_mock.lua), the frame tree is dumped and checked:

  click-no-mouse      a frame has OnClick/OnMouseUp but does not take the mouse
  click-no-hover      it reacts to a click but nothing changes under the mouse (no highlight, no template look,
                      no row to keep highlighted)
  hover-no-click      it has a highlight texture but no click action ("looks clickable, does nothing")
  right-unregistered  it handles the right button (ns.OnClick with a right handler) without RegisterForClicks
                      for RightButtonUp, or reacts to a right click it never registered for
  link-text           a text colored like a link is not inside something clickable
  covered             a clickable frame lies under a higher, mouse-enabled frame that is not its own child
  disabled-no-reason  a disabled button has no tooltip that says why
  proxy-hover         a hover zone does not keep its row highlighted while the mouse is on it
  no-feedback         pressing it changes nothing: no sound, no chat line, no visible change
  press-error         the click handler raised an error
  (static)            OnClick set or clicks registered outside Interact.lua

The preview states are shared on purpose: a new state added for a screenshot is audited too.
Exit status 1 when anything is found.
"""
import argparse, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import render_preview as rp  # noqa: E402

# Templates whose own art reacts to the mouse (Blizzard's buttons, tabs, check buttons, boxes, dropdowns).
BUILTIN_HOVER = ("UIPanelButtonTemplate", "PanelTabButtonTemplate", "AuctionHouseFrameTabTemplate", "AuctionHouseFrameDisplayModeTabTemplate", "UICheckButtonTemplate", "WowStyle1DropdownTemplate",
                 "SearchBoxTemplate", "InputBoxTemplate", "FauxScrollFrameTemplate", "BasicFrameTemplateWithInset")

AUDIT_LUA = r'''
function AuditDynamic()
  local out = { disabled = {}, proxy = {} }
  local ids = {}
  for i, f in ipairs(ALL) do ids[f] = i end
  for i, f in ipairs(ALL) do
    if f:IsVisible() and f._kind ~= "FontString" and f._kind ~= "Texture" then
      if (f._kind == "Button") and f._enabled == false and not (f._template or ""):find("TabTemplate", 1, true) and not (f._template or ""):find("PanelTabButtonTemplate", 1, true) then
        local fn = f._scripts.OnEnter
        local ok = false
        if fn then
          TIPDATA = {}; TIPLINES = {}
          fn(f)
          ok = #TIPDATA > 0 or #TIPLINES > 0
          if f._scripts.OnLeave then f._scripts.OnLeave(f) end
        end
        out.disabled[#out.disabled + 1] = { id = i, reason = ok }
      end
      if f.craftRankProxy and f._scripts.OnEnter then
        f.craftRankProxy._locked = false
        f._scripts.OnEnter(f)
        local locked = f.craftRankProxy._locked and true or false
        if f._scripts.OnLeave then f._scripts.OnLeave(f) end
        out.proxy[#out.proxy + 1] = { id = i, ok = locked and not f.craftRankProxy._locked }
      end
    end
  end
  return out
end

-- A short fingerprint of what is on screen: shown flags and texts of every frame.
function AuditSignature()
  local parts = {}
  for i, f in ipairs(ALL) do
    parts[#parts + 1] = (f._shown and "1" or "0") .. (f._text or "") .. tostring(f._enabled) .. tostring(f._checked) .. tostring(f._locked)
  end
  return table.concat(parts, "\1") .. "#" .. tostring(#ALL)
end

-- Presses frame number `id` with the given button the way the client would not: straight into the script.
-- Returns "error:<msg>" when it threw, else the feedback seen.
function AuditPress(id, button)
  local f = ALL[id]
  local fn = f._scripts.OnClick
  TIME = (TIME or 0) + 1   -- two presses in one instant would play one sound
  local before = AuditSignature()
  local sounds, prints, menu = #SOUNDS, #PRINTS, MENU
  local ok, err = pcall(fn, f, button)
  if not ok then return "error:" .. tostring(err) end
  local fb = {}
  if #SOUNDS > sounds then fb[#fb + 1] = "sound" end
  if #PRINTS > prints then fb[#fb + 1] = "chat" end
  if MENU ~= menu then fb[#fb + 1] = "menu" end
  if AuditSignature() ~= before then fb[#fb + 1] = "screen" end
  return table.concat(fb, ",")
end
'''


class Audit:
    def __init__(self, name, L):
        self.name, self.L = name, L
        self.findings = []
        self.nodes = rp.dump(L)
        for n in self.nodes:
            n.setdefault("kind", "Frame")
            if not isinstance(n.get("scripts"), list):
                n["scripts"] = []
            # the mock answers unknown fields (an AH frame's tab list) with a function: such anchors count as the parent
            for pt in n.get("points") if isinstance(n.get("points"), list) else []:
                for k in ("x", "y"):
                    if not isinstance(pt.get(k), (int, float, type(None))):
                        pt[k] = 0
        self.lay = rp.Layout(self.nodes)
        self.by = self.lay.nodes

    def add(self, rule, nid, detail=""):
        n = self.by[nid]
        self.findings.append({"state": self.name, "rule": rule, "element": self.describe(nid), "detail": detail})

    def describe(self, nid):
        n = self.by[nid]
        label = n.get("name") or n["kind"]
        txt = (n.get("text") or "").replace("\n", " ")[:30]
        parent = self.by.get(n.get("parent"))
        pl = ""
        if parent:
            pl = (parent.get("name") or parent["kind"]) + "#" + str(parent["id"]) + "/"
        return "%s%s#%d%s" % (pl, label, nid, (' "%s"' % txt) if txt else "")

    def visible(self, nid):
        return self.lay.visible(nid)

    def is_clickable(self, n):
        return "OnClick" in n["scripts"] or "OnMouseUp" in n["scripts"]

    def builtin(self, n):
        tpl = n.get("template") or ""
        return any(b in tpl for b in BUILTIN_HOVER)

    def ancestors(self, nid):
        out = set()
        p = self.by[nid].get("parent")
        while p is not None:
            out.add(p)
            p = self.by[p].get("parent")
        return out

    # -- stacking order (strata, level, creation order), like the preview painter
    def z_keys(self):
        order = {}
        seq = [0]

        def eff(nid):
            n = self.by[nid]
            p = n.get("parent")
            if p is not None and p != self.lay.uiparent:
                ps, pl = eff(p)
            else:
                ps, pl = "MEDIUM", 0
            return (n.get("strata") or ps), (n["level"] if n.get("level") is not None else pl + 1)

        def walk(nid):
            seq[0] += 1
            s, lv = eff(nid)
            order[nid] = (rp.STRATA.get(s, 2), lv, seq[0])
            for c in self.lay.kids.get(nid, []):
                walk(c)
        for r in self.lay.kids.get(None, []):
            walk(r)
        return order

    def static_checks(self):
        clickable = []
        for n in self.nodes:
            if n["kind"] in ("FontString", "Texture") or not self.visible(n["id"]):
                continue
            if self.is_clickable(n):
                clickable.append(n)
        z = self.z_keys()
        for n in clickable:
            nid = n["id"]
            decl = n.get("clicksDecl")
            if not n["mouse"]:
                self.add("click-no-mouse", nid, "has OnClick but EnableMouse is off")
            if not (n["highlight"] or self.builtin(n) or n.get("proxy") or n["kind"] == "EditBox"):
                self.add("click-no-hover", nid, "no highlight, template look or row proxy")
            clicks = n.get("clicks") or []
            registered_right = "RightButtonUp" in clicks or "AnyUp" in clicks
            if decl is not None and decl.get("right") and not registered_right:
                self.add("right-unregistered", nid, "declares a right-click handler but registered %s" % (clicks or "only the default (left)"))
            # covered by a higher mouse-enabled frame that is not its own descendant
            r = self.lay.rect(nid)
            area = r[2] * r[3]
            if area <= 0 or n["kind"] == "Slider":
                continue
            anc = self.ancestors(nid)
            if n.get("name") == "CraftRankMinimapButton" or any(self.by[a].get("name") == "Minimap" for a in anc):
                continue  # the mock's Minimap has no screen position; in game the button sits on its rim
            for g in self.nodes:
                gid = g["id"]
                if gid == nid or g["kind"] in ("FontString", "Texture") or not g["mouse"] or not self.visible(gid):
                    continue
                if gid in anc or nid in self.ancestors(gid):
                    continue
                if g.get("name") == "CraftRankTour":
                    continue  # the tour callout is a temporary overlay the player steps through or closes with Escape
                if z.get(gid, (0, 0, 0)) <= z.get(nid, (0, 0, 0)):
                    continue
                gr = self.lay.rect(gid)
                ox = min(r[0] + r[2], gr[0] + gr[2]) - max(r[0], gr[0])
                oy = min(r[1] + r[3], gr[1] + gr[3]) - max(r[1], gr[1])
                if ox > 0 and oy > 0 and ox * oy > 0.5 * area:
                    self.add("covered", nid, "%.0f%% lies under %s" % (100 * ox * oy / area, self.describe(gid)))
                    break
        # highlight without an action
        for n in self.nodes:
            if n["kind"] in ("FontString", "Texture") or not self.visible(n["id"]):
                continue
            if n["highlight"] and not self.is_clickable(n) and not self.builtin(n):
                self.add("hover-no-click", n["id"], "has a highlight texture but no OnClick")
            if n["kind"] == "FontString" and n.get("link"):
                p = n.get("parent")
                if not (p is not None and self.is_clickable(self.by[p]) and self.by[p]["mouse"]) and self.visible(n["id"]):
                    self.add("link-text", n["id"], "link-colored text outside a clickable button")

    def dynamic_checks(self):
        res = rp.lua_to_py(self.L.eval("AuditDynamic()"))
        for e in res.get("disabled", []) if isinstance(res.get("disabled"), list) else []:
            if not e["reason"]:
                self.add("disabled-no-reason", e["id"], "disabled button without a tooltip that says why")
        for e in res.get("proxy", []) if isinstance(res.get("proxy"), list) else []:
            if not e["ok"]:
                self.add("proxy-hover", e["id"], "hover zone does not keep its row highlighted")

    def press_checks(self, max_zone_rows=2):
        """Presses every visible clickable frame (left, and right where declared or where it reacts anyway)."""
        L = self.L
        # presses can change what is shown, so walk a snapshot of the ids
        targets = []
        zone_rows = {}
        for n in self.nodes:
            nid = n["id"]
            if n["kind"] in ("FontString", "Texture") or not self.is_clickable(n) or not self.visible(nid) or not n["mouse"]:
                continue
            if n.get("enabled") is False:
                continue
            par = n.get("parent")
            if par is not None and self.by[par].get("isRow"):  # a hover zone: two rows are enough
                zone_rows.setdefault(par, 0)
                if len(zone_rows) > max_zone_rows:
                    continue
            targets.append(n)
        for n in targets:
            nid = n["id"]
            if not L.eval("ALL[%d]:IsVisible() and ALL[%d]._enabled ~= false" % (nid, nid)):
                continue
            fb = L.eval('AuditPress(%d, "LeftButton")' % nid)
            if str(fb).startswith("error:"):
                self.add("press-error", nid, str(fb)[6:120])
                continue
            if not fb:
                self.add("no-feedback", nid, "a left click changes nothing (no sound, chat line or visible change)")
            clicks = n.get("clicks") or []
            registered_right = "RightButtonUp" in clicks or "AnyUp" in clicks
            if not registered_right and n["kind"] in ("Button", "CheckButton"):
                fb = L.eval('AuditPress(%d, "RightButton")' % nid)
                if fb and not str(fb).startswith("error:"):
                    self.add("right-unregistered", nid, "reacts to a right click (%s) but never registered for RightButtonUp" % fb)


    def run_all(self):
        self.static_checks()
        self.dynamic_checks()
        self.press_checks()
        return self.findings


def static_source_checks():
    """OnClick must go through ns.OnClick (Interact.lua): it registers the right button when a right handler is given."""
    findings = []
    for name in sorted(os.listdir(ROOT)):
        if not name.endswith(".lua") or name == "Interact.lua":
            continue
        for i, line in enumerate(open(os.path.join(ROOT, name), encoding="utf-8"), 1):
            code = line.split("--")[0]
            if re.search(r'"OnClick"', code) and re.search(r"OnScript|SetScript|HookScript|OnHook", code):
                findings.append({"state": "(source)", "rule": "static", "element": "%s:%d" % (name, i),
                                 "detail": "OnClick set outside ns.OnClick"})
            if "RegisterForClicks" in code:
                findings.append({"state": "(source)", "rule": "static", "element": "%s:%d" % (name, i),
                                 "detail": "RegisterForClicks outside ns.OnClick"})
            if re.search(r'==\s*"(Right|Left)Button"|button\s*==', code):
                findings.append({"state": "(source)", "rule": "static", "element": "%s:%d" % (name, i),
                                 "detail": "a handler looks at the mouse button itself: pass left and right handlers to ns.OnClick"})
    return findings


def run(only=None, static=True):
    findings = static_source_checks() if static else []
    for name, doc, fn in rp.STATES:
        if only and only not in name:
            continue
        L = rp.new_world()
        L.execute(AUDIT_LUA)
        L.execute("CRAFTRANK_RAISE = true")
        try:
            fn(L, {})
            L.execute("RunTimers()")
        except Exception as e:  # a state that cannot be built is a finding too
            findings.append({"state": name, "rule": "state-error", "element": name, "detail": repr(e)[:160]})
            continue
        findings.extend(Audit(name, L).run_all())
    # the same finding in several states is reported once
    seen, out = set(), []
    for f in findings:
        key = (f["rule"], re.sub(r"#\d+", "", f["element"]), f["detail"][:40])
        if key in seen:
            continue
        seen.add(key)
        out.append(f)
    return out


SELFTEST_LUA = r'''
local p = CreateFrame("Frame", "AuditHost", UIParent); p:SetSize(300, 200); p:SetPoint("CENTER"); p:Show()
local function btn(name, x, y, tpl) local b = CreateFrame("Button", name, p, tpl); b:SetSize(80, 20); b:SetPoint("TOPLEFT", x, y); return b end
local b1 = btn("NoMouse", 0, 0); b1:EnableMouse(false); b1:SetScript("OnClick", function() end)
local b2 = btn("NoHover", 90, 0); b2:SetScript("OnClick", function() print("x") end)
local b3 = btn("HoverOnly", 180, 0); NS.AddHighlight(b3)
local b4 = btn("RightNoReg", 0, -30); NS.AddHighlight(b4); b4:SetScript("OnClick", function(s, bt) print(bt) end); b4.craftRankClicks = { left = true, right = true }
local b5 = btn("Disabled", 90, -30, "UIPanelButtonTemplate"); b5:SetScript("OnClick", function() end); b5:Disable()
local b6 = btn("Silent", 180, -30); NS.AddHighlight(b6); b6:SetScript("OnClick", function() end)
local cover = CreateFrame("Frame", nil, p); cover:SetFrameLevel(50); cover:SetAllPoints(b6); cover:EnableMouse(true)
'''
SELFTEST_EXPECT = {"click-no-mouse", "click-no-hover", "right-unregistered", "covered", "hover-no-click", "disabled-no-reason", "no-feedback"}


def selftest():
    """Builds frames with known defects and returns the rules the audit reports for them (must be SELFTEST_EXPECT)."""
    L = rp.new_world()
    L.execute(AUDIT_LUA)
    L.execute("CRAFTRANK_RAISE = true")
    L.execute(SELFTEST_LUA)
    return {f["rule"] for f in Audit("selftest", L).run_all()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only")
    ap.add_argument("--list", action="store_true", help="list the states")
    args = ap.parse_args()
    if args.list:
        for name, doc, _ in rp.STATES:
            print("%-28s %s" % (name, doc))
        return
    out = run(args.only)
    for f in out:
        print("%-20s %-22s %-60s %s" % (f["state"], f["rule"], f["element"][:60], f["detail"]))
    print("%d finding(s) in %d state(s) checked" % (len(out), len([1 for n, _, _ in rp.STATES if not args.only or args.only in n])))
    sys.exit(1 if out else 0)


if __name__ == "__main__":
    main()
