# Orbit Lab for TypeScript

Use Node.js 24 and npm. Run these commands in this directory.

```sh
npm install
npm test
npm start
```

The test and start commands compile the TypeScript modules into `dist/`.
Run `npm run build` for a compile-only check. Electron opens the desktop
window. WebGL 2 draws a subdivided cube and morphs its vertices into a
sphere. The second canvas displays the decoded SVG.

Right adds one, Left undoes and R resets. Escape closes the window.
**Run all tests** collects frame intervals over six seconds, compares actual
pixels on both canvases and checks the tally. The result remains on screen
until you start another run. Physical GPU and audio checks require separate
hardware tests.
