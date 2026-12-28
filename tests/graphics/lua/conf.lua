function love.conf(t)
    t.version = "11.5"
    t.identity = "orbit-lab"
    t.window.title = "Orbit Lab"
    t.window.width, t.window.height = 1120, 760
    t.window.minwidth, t.window.minheight = 800, 600
    t.window.resizable = true
    t.window.highdpi = true
    t.window.depth = 24
    t.modules.audio, t.modules.sound = false, false
    t.modules.physics, t.modules.joystick = false, false
end
