# Stage a Godot or Unity game

ExeWiz packages the game you already export. Keep the engine's executable, game data and libraries together. Choose a staging folder outside the project. Give each target its own subfolder and a text file naming its entry point.

| ExeWiz target | Native export |
|---|---|
| `windows-x64`, `windows-arm64` | `Game.exe` and its data and DLLs |
| `linux-x64`, `linux-arm64` | `Game` or `Game.x86_64` and its data and libraries |
| `macos-x64`, `macos-arm64` | The unpacked `Game.app` bundle |

Build on a host with your engine version, export modules, compilers and licenses. The same universal Mac app can be staged under both Mac target names. Native exports need all six targets. ExeWiz checks architecture headers, executable flags, package contents and extraction. Launch each game on the target systems to check driver and runtime dependencies.

## Godot 4

Install export templates for your editor version. In **Project → Export**, create release presets with the appropriate platform and architecture. Name them after the ExeWiz targets. Use a standard desktop export rather than a dedicated-server export. For projects that require Godot .NET or native extensions, verify that the export template and toolchain support each architecture.

For the editor menu, copy [the add-on](../integrations/godot/addons/exewiz/) to your project's `addons/exewiz/` folder. Copy [stage_export.py](../integrations/stage_export.py) into that same folder. Enable **ExeWiz export** in **Project Settings → Plugins**. Use **Project → Tools → ExeWiz: Stage [target]** and choose a staging folder outside the project. The editor saves open scenes and waits for the headless export. Follow the output panel for errors. The menu uses `python` on Windows and `python3` elsewhere. Set `EXEWIZ_PYTHON` before starting the editor if Python 3.12+ has a different command or path.

The same operation works in a terminal:

~~~text
python integrations/stage_export.py godot --project path/to/project --godot /path/to/godot --stage stage --target linux-arm64
~~~

Supply `--preset CustomPresetName` if a preset is named differently. Export the two Mac targets on macOS, where the editor can produce an unpacked `.app`. The helper saves an entry marker only after a successful export. [Godot command-line exports](https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html#exporting) · [Godot macOS export](https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_macos.html)

## Unity 6

Copy [ExeWizExport.cs](../integrations/unity/Assets/Editor/ExeWizExport.cs) to your project's `Assets/Editor/` folder. Activate the existing desktop build profile, choose its CPU architecture and enable the scenes you want in the project scene list. Select **Tools → ExeWiz → Stage Desktop Export**, label the build with its matching target and choose an external staging folder. The helper uses the selected project's player settings and enabled scene list. If the project needs custom build hooks or a profile-specific scene list, use your existing build and then stage its entire output.

For a batch build, use your installed editor executable and select the target or existing profile on startup:

~~~text
Unity -batchmode -quit -projectPath "/absolute/game-project" -buildTarget StandaloneWindows64 -executeMethod ExeWiz.Editor.ExeWizExport.StageFromCommandLine -ewizTarget windows-x64 -ewizStage "/absolute/stage" -logFile "/absolute/unity.log"
~~~

The architecture must be supported by that Unity Editor version, target module, player backend and plug-ins. Choosing an ExeWiz label cannot add missing engine support. Some Unity/toolchain combinations lack one of the ARM64 players. Assemble the full native package only when you have compatible builds for all six targets. For a web release, pick a browser build that launches from local HTML with relative assets. Standard Unity WebGL server exports may require HTTP, compression headers, or fetch permissions and need adaptation before use as a local web entry. [Unity batch builds](https://docs.unity3d.com/6000.0/Documentation/Manual/build-command-line.html) · [Unity desktop targets](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/BuildTarget.html)

## Stage an existing export

If you already exported with either engine or another pipeline, collect the existing directory with the helper:

~~~text
python integrations/stage_export.py stage --source build-output --entry Game.exe --target windows-x64 --stage stage
~~~

Source paths inside the export must use portable ASCII names. Use regular files and directories. If a framework relies on symlinks, produce an engine-supported standalone export that preserves functionality and valid native signatures before packaging. The helper refuses to overwrite a staged target.

Place all six finished targets together, then build:

~~~text
ewiz build stage -o Game.ewz --test --compression zipwiz --id org.studio.game --name "My Game" --version 1.0.0
~~~

For a browser game exported as a folder that can directly open `index.html`, use `ewiz build web-folder -o Game.ewz --test`. For builds spread across computers, see [Collect builds from separate machines](distributed.md).
