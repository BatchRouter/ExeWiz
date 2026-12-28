# Orbit Lab for F#

Build with the .NET 10 SDK. The lockfile pins Raylib-cs and FSharp.Core. The window needs an OpenGL 3.3 desktop.

```sh
dotnet restore --locked-mode
dotnet build -c Release --no-restore
dotnet bin/Release/net10.0/Scene.dll --self-test
dotnet bin/Release/net10.0/Scene.dll
```

Move the complete output folder to keep the shader, limit and PNG beside the program. The fragment shader blends the distance fields of a cube and a sphere. The startup log identifies the OpenGL renderer. Mesa llvmpipe renders in software.

Use Right to add, Left to undo, R to reset and Escape to quit. **Run all tests** collects six seconds of frame intervals, checks the tally and motion formulas, and compares pixel samples in the shape and image panels. The window lists the four results. Hardware and audio checks require separate tests.
