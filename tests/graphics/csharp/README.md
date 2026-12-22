# Orbit Lab for C#

Use the .NET 10 SDK and a desktop with OpenGL 3.3. Restore the locked Raylib-cs 7.0.2 package, build, then run either the console checks or the window.

```sh
dotnet restore --locked-mode
dotnet build -c Release --no-restore
dotnet bin/Release/net10.0/Scene.dll --self-test
dotnet bin/Release/net10.0/Scene.dll
```

Keep the output folder together when moving the build. The program resolves the settings, PNG and fragment shader beside the assembly. It logs the OpenGL driver during startup. Mesa llvmpipe is software rendering.

Right adds, Left undoes and R resets. Escape closes the window. **Run all tests** measures six seconds after startup and checks the counter, timing formulas and changes in two regions of the rendered frame. The terminal prints the results with the frame rate and intervals. These four checks exclude audio and hardware certification.
