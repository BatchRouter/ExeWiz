using System;
using System.IO;

if (Path.GetFileName(ExeWizSdk.SavePath("tally")) != "slot-tally.txt") return 2;
try { ExeWizSdk.SavePath("../escape"); return 2; }
catch (ArgumentException) {}
int count = int.Parse(args[0]);
switch (args[1]) {
    case "add": Console.WriteLine(Math.Min(999, count + 1)); break;
    case "undo": Console.WriteLine(Math.Max(0, count - 1)); break;
    case "reset": Console.WriteLine(0); break;
    default: return 2;
}
return 0;
