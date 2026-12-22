# Orbit Lab for Visual Basic .NET

Use a desktop with OpenGL 3.3 and the .NET 10 SDK. The build restores Raylib-cs 7.0.2 and copies the settings, PNG and shaders alongside the program.

```sh
dotnet restore --locked-mode
dotnet build -c Release --no-restore
dotnet bin/Release/net10.0/Scene.dll --self-test
dotnet bin/Release/net10.0/Scene.dll
```

Right adds one, Left subtracts one, R resets and Escape closes the window. The vertex shader projects a sphere mesh onto a cube and interpolates between the two surfaces.

**Run all tests** measures six seconds of animation and checks tally bounds, motion formulas, shape pixels and the moving image. Results appear in the footer and terminal. Read the startup log for the OpenGL driver. Mesa llvmpipe uses software rendering. The four checks exclude audio and hardware certification.
