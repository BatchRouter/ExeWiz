-- Portable Lua SDK starter. Open the same package again to load its save.
local previous = ewiz.read_save("checkpoint")
if previous then
    print(ewiz.name .. " loaded " .. previous)
else
    print("Hello from " .. ewiz.name)
end
ewiz.write_save("checkpoint", "level-1")
