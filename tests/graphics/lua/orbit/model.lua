local model = {}

function model.limit(text)
    local digits = text and text:gsub("\r?\n$", "")
    assert(digits and digits:match("^%d%d?%d?$") and tonumber(digits) > 0,
        "Expected a number from 1 to 999 in assets/limit.txt")
    return tonumber(digits)
end

function model.counter(limit)
    local count = 0
    return function(action)
        if action == "add" then
            count = math.min(count + 1, limit)
        elseif action == "undo" then
            count = math.max(count - 1, 0)
        elseif action == "reset" then
            count = 0
        else
            error("Unknown tally action")
        end
        return count
    end
end

function model.motion(seconds)
    local function reflect(period)
        return 1 - math.abs(2 * (seconds % period) / period - 1)
    end
    local angle = (seconds % 6) * math.pi / 3
    return angle, (1 - math.cos(angle)) / 2, reflect(4), reflect(3)
end

function model.timing(samples)
    local sorted, total = {}, 0
    for i, dt in ipairs(samples) do
        sorted[i], total = dt * 1000, total + dt
    end
    table.sort(sorted)
    local n = #sorted
    local median = (sorted[math.ceil(n / 2)] + sorted[math.floor(n / 2) + 1]) / 2
    return n / total, median, sorted[math.ceil(n * 0.95)]
end

return model
