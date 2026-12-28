package.path = "./?.lua"
local model = require("orbit.model")
local settings = assert(io.open("assets/limit.txt", "rb"))
assert(model.limit(settings:read("*a")) == 999)
settings:close()
assert(not pcall(model.limit, nil))
for _, value in ipairs({"0", "1000", "7.0", "7\n\n", "-7", " 7", "7\r", ""}) do
    assert(not pcall(model.limit, value))
end
local change = model.counter(model.limit("7\r\n"))
assert(change("undo") == 0)
for i = 1, 9 do assert(change("add") == math.min(i, 7)) end
assert(not pcall(change, "other"))
assert(change("undo") == 6 and change("reset") == 0)
local angle, morph, x, y = model.motion(120000000)
assert(angle == 0 and morph == 0 and x == 0 and y == 0)
assert(select(2, model.motion(3)) == 1)
assert(select(3, model.motion(2)) == 1)
assert(select(4, model.motion(1.5)) == 1)
local fps, median, p95 = model.timing({0.01, 0.03, 0.02})
assert(math.abs(fps - 50) < 0.001 and median == 20 and p95 == 30)
print("PASS Lua settings, bounds, actions, motion and timing")
