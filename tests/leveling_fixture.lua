-- Fixture: a synthetic profession (line 999) with six crafts and made-up thresholds, mats from the mock items
NAMES[201] = "Alpha Cloak"; NAMES[202] = "Bravo Belt"; NAMES[204] = "Delta Gem"; NAMES[205] = "Echo Cap"; NAMES[206] = "Foxtrot Robe"; NAMES[203] = "Charlie Boots"
AH[201] = 1000; AH[202] = 600; AH[203] = 400; AH[204] = 5000; AH[205] = 500; AH[206] = 2000
local db = NS.recipeDB
db.lines[999] = "Testing Craft"
local function add(id, out, learn, name, mats) db.all[id] = { 999, out, 1, 1, learn, name, mats } end
add(9001, 201, 50, "Alpha Cloak", { 1, 2, 2, 1 })
add(9002, 202, 60, "Bravo Belt", { 3, 1 })
add(9003, 203, 20, "Charlie Boots", { 1, 1 })
add(9004, 204, 70, "Delta Gem", { 5, 1 })
add(9005, 205, 40, "Echo Cap", { 1, 2 })
add(9006, 206, 60, "Foxtrot Robe", { 3, 1 })
db.skill = db.skill or {}
db.skill[9001] = { 90, 100, 110 }
db.skill[9002] = { 105, 115, 125 }
db.skill[9003] = { 80, 90, 100 }
db.skill[9004] = { 110, 120, 130 }
db.skill[9005] = { 95, 110, 125 }
db.skill[9006] = { 110, 120, 130 }
db.trainer[9006] = { 5000, 60, 77, "Test Trainer" }
