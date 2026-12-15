local visits = tonumber(ewiz.read_save("visits")) or 0
visits = visits + 1
ewiz.write_save("visits", tostring(visits))
print("Hello from " .. ewiz.name)
print("You opened this app " .. visits .. " time(s).")
