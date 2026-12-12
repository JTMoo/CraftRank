-- Loaded before the addon by tests/snapshot_mock.py only. Lua 5.4 and later seed their hash per process, so pairs()
-- visits the keys in another order from one run to the next, and rows that tie would swap places between runs. Here
-- pairs() visits the keys in a fixed order (numbers ascending, then strings ascending, then the rest by tostring), so
-- a snapshot never depends on the seed. The addon itself is unchanged.
local rawNext = next
local function keyLess(a, b)
  local ta, tb = type(a), type(b)
  if ta ~= tb then return ta < tb end
  if ta == "number" or ta == "string" then return a < b end
  return tostring(a) < tostring(b)
end
function pairs(t)
  local mt = getmetatable(t)
  if mt and mt.__pairs then return mt.__pairs(t) end
  local keys, n = {}, 0
  for k in rawNext, t do n = n + 1; keys[n] = k end
  table.sort(keys, keyLess)
  local i = 0
  return function()
    while true do
      i = i + 1
      local k = keys[i]
      if k == nil then return nil end
      local v = t[k]
      if v ~= nil then return k, v end
    end
  end
end
