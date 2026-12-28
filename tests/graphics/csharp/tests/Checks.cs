static class Checks
{
    internal static bool Counter()
    {
        var model = new Scene(7);
        model.Undo();
        if (model.Count != 0) return false;
        for (int i = 0; i < 10; ++i) model.Add();
        if (model.Count != 7) return false;
        model.Undo();
        if (model.Count != 6) return false;
        model.Reset();
        return model.Count == 0;
    }

    internal static bool Motion() =>
        Scene.Angle(6) == 0 && Scene.Morph(0) == 0 && Scene.Morph(3) == 1
        && Scene.Morph(6) == 0 && Scene.Wave(2, 4) == 1 && Scene.Wave(3, 4) == 0.5
        && Scene.Wave(1.5, 3) == 1 && Scene.Wave(86400, 3) == 0;

    internal static int Run()
    {
        if (!Counter() || !Motion()) return 1;
        string path = Path.GetTempFileName();
        try
        {
            File.WriteAllText(path, "7\r\n");
            if (Scene.LoadLimit(path) != 7) return 1;
            foreach (var bad in new[] { "", "0", "1000", "7x", "7\n\n", "-2" })
            {
                File.WriteAllText(path, bad);
                try { Scene.LoadLimit(path); return 1; }
                catch (InvalidDataException) { }
            }
        }
        finally { File.Delete(path); }
        try { Scene.LoadLimit(path); return 1; }
        catch (FileNotFoundException) { }
        Console.WriteLine("Passed counter, motion and settings checks.");
        return 0;
    }
}
