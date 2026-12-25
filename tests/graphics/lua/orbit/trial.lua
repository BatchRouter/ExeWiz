local model = require("orbit.model")
local Trial = {}
Trial.__index = Trial

function Trial.new()
    return setmetatable({samples = {}}, Trial)
end

-- Read only the two animated regions. Labels and the clock cannot satisfy either check.
local function sample(image, area)
    local ratio = image:getWidth() / love.graphics.getWidth()
    local pixels = {}
    for y = area.y, area.y + area.h - 1, 5 do
        for x = area.x, area.x + area.w - 1, 5 do
            local r, g, b = image:getPixel(math.floor(x * ratio), math.floor(y * ratio))
            pixels[#pixels + 1] = r + 256 * g + 65536 * b
        end
    end
    return pixels
end

local function changed(first, second)
    if #first ~= #second then return false end
    local different = 0
    for i, pixel in ipairs(first) do
        if pixel ~= second[i] then different = different + 1 end
    end
    return different > 20
end

function Trial:observe(now, scene, track)
    if self.last then
        self.samples[#self.samples + 1] = now - self.last
    else
        self.start = now
    end
    self.last = now
    local duration = now - self.start
    if not self.pending and (not self.first or (duration >= 1.5 and not self.second)) then
        self.pending = true
        love.graphics.captureScreenshot(function(image)
            local snapshot = {sample(image, scene), sample(image, track)}
            if self.first then self.second = snapshot else self.first = snapshot end
            self.pending = false
        end)
    end
    return duration
end

function Trial:report(planet)
    local change = model.counter(1)
    local results = {
        tally = change("undo") == 0 and change("add") == 1 and change("add") == 1 and change("reset") == 0,
        decode = planet:getWidth() == 72 and planet:getHeight() == 56,
        geometry = changed(self.first[1], self.second[1]),
        motion = changed(self.first[2], self.second[2]),
    }
    local failures = {}
    for name, ok in pairs(results) do
        print(name, ok and "PASS" or "FAIL")
        if not ok then failures[#failures + 1] = name end
    end
    local status = string.format("%d passed   %d failed   2 untested (physical GPU and audio)",
        4 - #failures, #failures)
    if #failures > 0 then status = status .. "   " .. table.concat(failures, ", ") end
    return status, {model.timing(self.samples)}, #failures > 0
end

return Trial
