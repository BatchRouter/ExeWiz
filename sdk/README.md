# Languages for the graphical EWZ test app

These 79 directories cover languages with a concrete graphics route to investigate. Eight have a working sample that uses the shared ExeWiz renderer. Lua has an example. The other 70 are proposals. No language has passed every check with its own graphics binding.

## What qualifies

An application must drive its own frame loop, input and shader parameters. A library or engine can supply the window and graphics API. The test must animate a textured cube into a sphere, move images, update the counter, play audio, save state, perform a loopback HTTP request and record frame timing. A language used only to describe data, assets, queries, configuration or shaders is outside this list.

Keep execution and graphics separate. A native executable, a runtime-based program and an engine project can each pass a graphics check. Only a verified target-native build counts as native. A shared ExeWiz frame does not demonstrate a language-specific graphics binding.

[Build the samples](conformance/README.md) · [Standalone projects](../tests/apps/README.md) · [Machine-readable inventory](languages.json)

## Graphics experiments

The binding links are starting points. Check current maintenance, platform coverage, licensing and features before adopting one. For each experiment, test on the target OS and CPU and capture the renderer, output frames and timing. Rerun after relocating the EWZ, changing a bundled asset and removing it.

| Language | Current evidence | Graphics route to try |
| --- | --- | --- |
| [Ada](ada/README.md) | Proposed | [raylib](https://github.com/Fabien-Chouteau/raylib-ada) |
| [APL](apl/README.md) | Proposed | [raylib](https://github.com/Brian-ED/raylib-apl) |
| [Assembly](assembly/README.md) | Proposed | [raylib](https://github.com/gAndy50/ASMRay) |
| [Beef](beef/README.md) | Proposed | [raylib](https://github.com/Starpelly/raylib-beef) |
| [BlitzMax](blitzmax/README.md) | Proposed | [BlitzMax GLMax2D](https://blitzmax.org/docs/en/api/brl/brl.glmax2d/) |
| [BQN](bqn/README.md) | Proposed | [raylib](https://github.com/Brian-ED/raylib-bqn) |
| [C](c/README.md) | Shared renderer | [raylib](https://github.com/raysan5/raylib) |
| [C#](csharp/README.md) | Shared renderer | [raylib](https://github.com/raylib-cs/raylib-cs) |
| [C++](cpp/README.md) | Shared renderer | [raylib](https://github.com/raysan5/raylib) |
| [C3](c3/README.md) | Proposed | [raylib](https://github.com/c3lang/vendor/tree/main/libraries/raylib6.c3l) |
| [Clojure](clojure/README.md) | Proposed | [LWJGL on the JVM](https://www.lwjgl.org/) |
| [COBOL](cobol/README.md) | Proposed | [raylib](https://codeberg.org/glowiak/raylib-cobol) |
| [Common Lisp](common-lisp/README.md) | Proposed | [raylib](https://github.com/longlene/cl-raylib) |
| [Crystal](crystal/README.md) | Proposed | [raylib](https://github.com/sol-vin/raylib-cr) |
| [D](d/README.md) | Proposed | [raylib](https://github.com/o3o/bindbc-raylib3) |
| [Dart](dart/README.md) | Proposed | [raylib](https://gitlab.com/wolfenrain/dart-raylib) |
| [Delphi](delphi/README.md) | Proposed | [raylib](https://github.com/turborium/TurboRaylib) |
| [Elixir](elixir/README.md) | Proposed | [raylib](https://github.com/shiryel/rayex) |
| [Erlang](erlang/README.md) | Proposed | [Erlang wxGLCanvas](https://www.erlang.org/doc/apps/wx/wxglcanvas.html) |
| [Euphoria](euphoria/README.md) | Proposed | [raylib](https://github.com/gAndy50/EuRaylib6) |
| [F#](fsharp/README.md) | Proposed | [OpenTK on .NET](https://opentk.net/) |
| [Factor](factor/README.md) | Proposed | [raylib](https://github.com/factor/factor/blob/master/extra/raylib/raylib.factor) |
| [Fennel](fennel/README.md) | Proposed | [raylib](https://github.com/0riginaln0/fnl-raylib) |
| [Forth](forth/README.md) | Proposed | [raylib](https://github.com/cthulhuology/raylib.f) |
| [Fortran](fortran/README.md) | Proposed | [raylib](https://github.com/interkosmos/fortran-raylib) |
| [FreeBASIC](freebasic/README.md) | Proposed | [raylib](https://codeberg.org/mudhairless/raylib4fb) |
| [Game Maker Language](game-maker-language/README.md) | Proposed | [GameMaker shader API](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Asset_Management/Shaders/Shaders.htm) |
| [GDScript](gdscript/README.md) | Proposed | [Godot shader and input APIs](https://docs.godotengine.org/en/stable/tutorials/shaders/introduction_to_shaders.html) |
| [Gleam](gleam/README.md) | Proposed | [Erlang interop with wxGLCanvas](https://www.erlang.org/doc/apps/wx/wxglcanvas.html) |
| [Go](go/README.md) | Shared renderer | [raylib](https://github.com/gen2brain/raylib-go) |
| [Goose](goose/README.md) | Proposed | [raylib](https://github.com/lamweilun/raygoose) |
| [Groovy](groovy/README.md) | Proposed | [LWJGL on the JVM](https://www.lwjgl.org/) |
| [Hare](hare/README.md) | Proposed | [raylib](https://git.sr.ht/~evantj/hare-raylib) |
| [Haskell](haskell/README.md) | Proposed | [raylib](https://github.com/Anut-py/h-raylib) |
| [Haxe](haxe/README.md) | Proposed | [Heaps graphics framework](https://heaps.io/) |
| [Jai](jai/README.md) | Proposed | [raylib](https://github.com/ahmedqarmout2/raylib-jai) |
| [Janet](janet/README.md) | Proposed | [raylib](https://github.com/janet-lang/jaylib) |
| [Java](java/README.md) | Shared renderer | [raylib](https://github.com/electronstudio/jaylib/) |
| [JavaScript](js/README.md) | Shared renderer | [raylib](https://github.com/RobLoach/node-raylib) |
| [Julia](julia/README.md) | Proposed | [raylib](https://github.com/chengchingwen/Raylib.jl) |
| [Kotlin](kotlin/README.md) | Proposed | [raylib](https://codeberg.org/Kenta/KaylibKit) |
| [Lean 4](lean-4/README.md) | Proposed | [raylib](https://github.com/KislyjKisel/Raylib.lean) |
| [Lua](lua/README.md) | Example only | [raylib](https://github.com/TSnake41/raylib-lua) |
| [Luau](luau/README.md) | Proposed | [Luau embedded in a C++ graphics host](https://luau.org/getting-started/) |
| [MATLAB](matlab/README.md) | Proposed | [Psychtoolbox OpenGL interface](https://psychtoolbox.org/docs/InitializeMatlabOpenGL) |
| [Modula-2](modula-2/README.md) | Proposed | [raylib](https://github.com/RobertFlexx/raymod) |
| [Mojo](mojo/README.md) | Proposed | [raylib](https://github.com/willGuimont/raylib_mojo) |
| [Nim](nim/README.md) | Proposed | [Nim bindings for OpenGL](https://github.com/nim-lang/opengl) |
| [Oberon](oberon/README.md) | Proposed | [raylib](https://github.com/RobertFlexx/Rayberon) |
| [Objective-C](objective-c/README.md) | Proposed | [SDL through the C interface](https://wiki.libsdl.org/SDL3/SDL_GL_CreateContext) |
| [Objective-C++](objective-cpp/README.md) | Proposed | [SDL through the C interface](https://wiki.libsdl.org/SDL3/SDL_GL_CreateContext) |
| [OCaml](ocaml/README.md) | Proposed | [raylib](https://github.com/tjammer/raylib-ocaml) |
| [Octave](octave/README.md) | Proposed | [Psychtoolbox OpenGL interface](https://psychtoolbox.org/docs/InitializeMatlabOpenGL) |
| [Odin](odin/README.md) | Proposed | [raylib](https://github.com/odin-lang/Odin/tree/master/vendor/raylib) |
| [Pascal](pascal/README.md) | Proposed | [raylib](https://github.com/GuvaCode/Ray4Laz) |
| [Perl](perl/README.md) | Proposed | [Perl OpenGL bindings](https://metacpan.org/pod/OpenGL) |
| [PHP](php/README.md) | Proposed | [raylib](https://github.com/joseph-montanez/raylib-php) |
| [Processing](processing/README.md) | Proposed | [Processing P3D and PShader](https://processing.org/reference/PShader.html) |
| [PureBasic](purebasic/README.md) | Proposed | [OpenGLGadget](https://www.purebasic.com/documentation/gadget/openglgadget.html) |
| [Python](python/README.md) | Shared renderer | [raylib](https://github.com/electronstudio/raylib-python-cffi) |
| [R](r/README.md) | Proposed | [raylib](https://github.com/jeroenjanssens/raylibr) |
| [Racket](racket/README.md) | Proposed | [raylib](https://github.com/eutro/racket-raylib) |
| [Raku](raku/README.md) | Proposed | [raylib](https://github.com/vushu/raylib-raku) |
| [Reason](reason/README.md) | Proposed | [OCaml OpenGL bindings via Tgls](https://erratique.ch/software/tgls) |
| [Ruby](ruby/README.md) | Proposed | [raylib](https://github.com/vaiorabbit/raylib-bindings) |
| [Rust](rust/README.md) | Shared renderer | [raylib](https://github.com/ewpratten/raylib-ffi) |
| [Scala](scala/README.md) | Proposed | [raylib](https://github.com/RobertFlexx/rayscal) |
| [Scheme](scheme/README.md) | Proposed | [raylib](https://github.com/meowstr/chicken-raylib) |
| [Squirrel](squirrel/README.md) | Proposed | [Squirrel embedded in an SDL host](https://squirrel-lang.org/) |
| [Swift](swift/README.md) | Proposed | [raylib](https://github.com/STREGAsGate/Raylib) |
| [Tcl](tcl/README.md) | Proposed | [Togl for Tk](https://togl.sourceforge.net/) |
| [TypeScript](typescript/README.md) | Proposed | [raylib](https://github.com/JJLDonley/Deno-Raylib) |
| [Uiua](uiua/README.md) | Proposed | [raylib](https://github.com/uiua-lang/rayua) |
| [UnrealScript](unrealscript/README.md) | Proposed | [Unreal scripting and material parameters in a matching engine](https://docs.unrealengine.com/udk/Three/UnrealScriptReference.html) |
| [V](v/README.md) | Proposed | [raylib](https://github.com/vlang/raylib) |
| [Vala](vala/README.md) | Proposed | [raylib](https://github.com/lxmcf/raylib-vapi) |
| [Visual Basic .NET](vbnet/README.md) | Proposed | [OpenTK on .NET](https://opentk.net/) |
| [Wren](wren/README.md) | Proposed | [raylib](https://github.com/TSnake41/raylib-wren) |
| [Zig](zig/README.md) | Proposed | [raylib](https://github.com/raylib-zig/raylib-zig) |

## Inventory sources

Language names and extensions come from [GitHub Linguist](https://github.com/github-linguist/linguist/blob/ebda35ed17a8c60935e25f0a9845507b1417e479/lib/linguist/languages.yml) and the project research. See the [license](LINGUIST-LICENSE.txt). We used the [raylib binding list](https://github.com/raysan5/raylib/blob/bb2c3a0dae548ad3eee3117acf8629f08a5e337b/BINDINGS.md) and the other linked graphics APIs to select candidates. Revisit a missing language when a project can demonstrate a practical way to run this test.
