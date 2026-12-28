# Orbit Lab for Lua

Use LÖVE 11.5 with a desktop OpenGL driver. Lua 5.4 runs the model tests
without opening a window. From this directory run

```sh
lua5.4 tests/model.lua
love .
```

Press Right to add, Left to undo, R to reset and Escape to quit.
The tally reads its maximum from `assets/limit.txt` at startup.

Click **Run all tests** or press Enter. The app samples both animated regions
of the rendered window, checks image dimensions and tally bounds, and measures
six seconds of frame intervals. Resizing restarts an active measurement.
The latest result stays visible. The terminal prints each check and the
renderer name. Physical GPU and audio checks require separate hardware tests.
