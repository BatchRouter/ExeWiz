using System;
using System.IO;

static class Counter {
    public static int Next(int count, string action) {
        string path = "assets/counter/limit.txt";
        if (!File.Exists(path) || !int.TryParse(File.ReadAllText(path), out int limit)) return -1;
        return action switch {
            "add" => Math.Min(limit, count + 1),
            "undo" => Math.Max(0, count - 1),
            "reset" => 0,
            _ => -1
        };
    }
}
