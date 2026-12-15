using System;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace ExeWiz.Editor
{
    public sealed class ExeWizExport : EditorWindow
    {
        private static readonly string[] Targets =
        {
            "windows-x64", "windows-arm64", "linux-x64",
            "linux-arm64", "macos-x64", "macos-arm64"
        };

        private int selected;

        [MenuItem("Tools/ExeWiz/Stage Desktop Export")]
        public static void ShowExporter()
        {
            GetWindow<ExeWizExport>("ExeWiz Export");
        }

        private void OnGUI()
        {
            EditorGUILayout.HelpBox(
                "Choose a label that matches the active Unity build profile and architecture. " +
                "ExeWiz checks the actual executable when creating the package.", MessageType.Info);
            selected = EditorGUILayout.Popup("ExeWiz target", selected, Targets);
            if (!GUILayout.Button("Build and Stage…"))
                return;
            var stage = EditorUtility.OpenFolderPanel("Choose staging folder outside the Unity project", "", "");
            if (string.IsNullOrEmpty(stage))
                return;
            try
            {
                Stage(Targets[selected], stage);
            }
            catch (Exception error)
            {
                Debug.LogException(error);
                EditorUtility.DisplayDialog("ExeWiz export failed", error.Message, "Close");
            }
        }

        // Unity -batchmode -quit -executeMethod ExeWiz.Editor.ExeWizExport.StageFromCommandLine …
        public static void StageFromCommandLine()
        {
            var args = Environment.GetCommandLineArgs();
            Stage(Argument(args, "-ewizTarget"), Argument(args, "-ewizStage"));
        }

        private static string Argument(string[] args, string name)
        {
            int index = Array.IndexOf(args, name);
            if (index < 0 || index + 1 == args.Length)
                throw new BuildFailedException("Expected " + name + " followed by a value.");
            return args[index + 1];
        }

        private static void Stage(string target, string stage)
        {
            if (!Targets.Contains(target))
                throw new BuildFailedException("Unknown ExeWiz target " + target);

            var platform = target.Split('-')[0];
            var (unityTarget, entry) = platform switch
            {
                "windows" => (BuildTarget.StandaloneWindows64, "Game.exe"),
                "linux" => (BuildTarget.StandaloneLinux64, "Game"),
                "macos" => (BuildTarget.StandaloneOSX, "Game.app"),
                _ => throw new BuildFailedException("Unsupported desktop platform " + platform),
            };
            if (EditorUserBuildSettings.activeBuildTarget != unityTarget)
                throw new BuildFailedException("Activate the Unity build profile for " + platform + " first.");
            if (!BuildPipeline.IsBuildTargetSupported(BuildTargetGroup.Standalone, unityTarget))
                throw new BuildFailedException("The selected desktop build module is unavailable.");

            var scenes = EditorBuildSettings.scenes.Where(scene => scene.enabled).Select(scene => scene.path).ToArray();
            if (scenes.Length == 0)
                throw new BuildFailedException("Add an enabled scene to the project's scene list.");

            var root = Path.GetFullPath(stage);
            var project = Path.GetFullPath(Path.Combine(Application.dataPath, ".."));
            var relative = Path.GetRelativePath(project, root);
            if (relative == "." || (!Path.IsPathRooted(relative) && relative != ".." &&
                !relative.StartsWith(".." + Path.DirectorySeparatorChar, StringComparison.Ordinal)))
                throw new BuildFailedException("Choose a staging folder outside the Unity project.");

            Directory.CreateDirectory(root);
            var destination = Path.Combine(root, target);
            var marker = Path.Combine(root, target + ".entry");
            if (Directory.Exists(destination) || File.Exists(destination) || File.Exists(marker))
                throw new BuildFailedException("That target already exists in this stage. Choose a fresh folder.");

            var work = Path.Combine(root, ".unity-stage-" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(work);
            var entryPath = Path.Combine(work, entry);
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = scenes,
                target = unityTarget,
                subtarget = (int)StandaloneBuildSubtarget.Player,
                locationPathName = entryPath,
            });
            if (report.summary.result != BuildResult.Succeeded || (!File.Exists(entryPath) && !Directory.Exists(entryPath)))
                throw new BuildFailedException("Unity did not create an ExeWiz export. See " + work);

            // Start the handoff only after the engine reports a complete build.
            Directory.Move(work, destination);
            using (var stream = new FileStream(marker, FileMode.CreateNew, FileAccess.Write))
            using (var text = new StreamWriter(stream, new UTF8Encoding(false)))
                text.Write(entry + "\n");
            Debug.Log("Staged " + target + " for ExeWiz at " + destination);
        }
    }
}
