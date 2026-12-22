local g = love.graphics
local model = require("orbit.model")
local newShape = require("orbit.shape")
local Trial = require("orbit.trial")

local shape, planet, change, renderer, start, previous
local count, fonts, recent = 0, {}, {}
local trial, measured, failed
local status = "Ready. Use Right to add, Left to undo and R to reset."
local scene, track, buttons, split
local mint, white, muted = {0.49, 0.97, 0.88}, {0.95, 0.97, 1}, {0.69, 0.76, 0.86}
local panel = {0.082, 0.118, 0.196}

local function layout(w, h)
    split = math.floor(w * 0.57)
    scene = {x = 40, y = 148, w = split - 72, h = h - 286}
    track = {x = split + 28, y = 354, w = w - split - 72, h = h - 492}
    buttons = {{id = "run", label = "Run all tests", x = w - 202, y = 24, w = 178}}
    local width = math.floor((track.w - 16) / 3)
    for i, id in ipairs({"add", "undo", "reset"}) do
        local captions = {add = "Add  >", undo = "Undo  <", reset = "Reset  R"}
        buttons[#buttons + 1] = {
            id = id, label = captions[id], x = track.x + (i - 1) * (width + 8), y = 218, w = width,
        }
    end
end

function love.load()
    local before = love.timer.getTime()
    io.stdout:setvbuf("line")
    change = model.counter(model.limit(love.filesystem.read("assets/limit.txt")))
    planet = g.newImage("assets/planet.png")
    shape = newShape()
    for _, size in ipairs({14, 16, 18, 30, 52}) do fonts[size] = g.newFont(size) end
    local api, version, vendor, device = g.getRendererInfo()
    local name = device:lower()
    local software = name:find("llvmpipe") or name:find("softpipe") or name:find("swiftshader")
    renderer = (software and "Software  /  " or "") .. api .. "  /  " .. device
    layout(g.getDimensions())
    start = love.timer.getTime()
    print("Lua / LÖVE " .. love._version .. " / " .. renderer .. " / " .. vendor .. " / " .. version)
    print(string.format("Setup including shader compilation %.1f ms", (start - before) * 1000))
end

local function action(id)
    if id == "run" then
        trial, measured, failed = Trial.new(), nil, false
    else
        count = change(id)
    end
end

function love.resize(w, h)
    layout(w, h)
    if trial then trial = Trial.new() end
end

function love.keypressed(key)
    local keys = {right = "add", left = "undo", r = "reset", ["return"] = "run"}
    if key == "escape" then love.event.quit()
    elseif keys[key] then action(keys[key]) end
end

local function inside(button, x, y)
    return x >= button.x and x < button.x + button.w and y >= button.y and y < button.y + 48
end

function love.mousepressed(x, y, button)
    if button ~= 1 then return end
    for _, item in ipairs(buttons) do
        if inside(item, x, y) then action(item.id) end
    end
end

local function label(text, x, y, size, color)
    g.setColor(color or white)
    g.print(text, fonts[size or 16], x, y)
end

local function box(x, y, w, h, color)
    g.setColor(color or panel)
    g.rectangle("fill", x, y, w, h, 14)
end

function love.draw()
    local now = love.timer.getTime()
    if previous and now > previous then
        recent[#recent + 1] = now - previous
        if #recent > 120 then table.remove(recent, 1) end
    end
    previous = now
    local elapsed = now - start
    local angle, morph, x, y = model.motion(elapsed)
    local w, h = g.getDimensions()
    g.clear(0.047, 0.067, 0.13, 1, true, true)
    label("Orbit Lab", 24, 27, 30)
    label("Lua  /  LÖVE", 200, 37, 16, muted)
    box(24, 94, split - 36, h - 220)
    box(split + 8, 94, w - split - 32, 192)
    box(split + 8, 304, w - split - 32, h - 430)
    label(string.format("Shape    %.0f%% sphere", morph * 100), 44, 112, 16, mint)
    label("Tally", track.x, 110, 16, muted)
    label(tostring(count), track.x, 140, 52)
    label("Image motion", track.x, 320, 16, muted)
    shape(scene.x + scene.w / 2, scene.y + scene.h / 2, math.min(scene.w, scene.h) * 0.28, angle, morph)
    g.setColor(white)
    g.draw(planet, track.x + x * (track.w - planet:getWidth()), track.y + y * (track.h - planet:getHeight()))
    for _, button in ipairs(buttons) do
        local primary = button.id == "run"
        local hover = inside(button, love.mouse.getPosition())
        local fill = primary and mint or {0.16, 0.24, 0.36}
        if hover then fill = primary and {0.68, 1, 0.95} or {0.24, 0.34, 0.50} end
        box(button.x, button.y, button.w, 48, fill)
        local left = button.x + (button.w - fonts[16]:getWidth(button.label)) / 2
        label(button.label, math.floor(left), button.y + 14, 16, primary and panel or white)
    end
    if trial then
        local duration = trial:observe(now, scene, track)
        status = string.format("Testing animation   %.1f / 6 s", duration)
        if duration >= 6 and trial.second then
            status, measured, failed = trial:report(planet)
            print(string.format("%s | %d frames | %.1f fps | median %.1f ms | p95 %.1f ms",
                status, #trial.samples, unpack(measured)))
            trial = nil
        end
    end
    local timing = measured or (#recent > 0 and {model.timing(recent)} or {0, 0, 0})
    label(string.format("%.1f s     %.1f FPS     Median %.1f ms     p95 %.1f ms", elapsed, unpack(timing)), 24, h - 104)
    label(status, 24, h - 71, 16, failed and {1, 0.57, 0.55} or mint)
    label(renderer, 24, h - 37, 14, muted)
end
