# Orbit Lab for JavaScript

Use Node.js 24 and npm. From this folder, install Electron, run the model tests and start the desktop app.

```sh
npm install
npm test
npm start
```

The fragment shader traces a rotating rounded box in WebGL 2. A second canvas
animates the bundled SVG planet. The app displays an error if WebGL 2 or a
resource is unavailable.

Press Right to add, Left to undo, R to reset and Escape to quit.
**Run all tests** collects six seconds of frame timings, compares the WebGL
scanline and image pixels at two times, and checks decoding and tally bounds.
The displayed metrics stay fixed after the run. Physical GPU and audio tests
require separate hardware checks.
