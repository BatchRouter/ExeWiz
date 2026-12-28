using System;
using System.IO;

public static class ExeWizSdk
{
    public static bool Available
    {
        get { return Environment.GetEnvironmentVariable("EXEWIZ_SDK_VERSION") == "1"; }
    }

    public static string Get(string name)
    {
        if (!Available) throw new InvalidOperationException("ExeWiz SDK v1 is unavailable.");
        var value = Environment.GetEnvironmentVariable(name);
        if (value == null) throw new InvalidOperationException("Missing ExeWiz SDK field " + name + ".");
        return value;
    }

    private static bool IsLetterOrDigit(char character)
    {
        return (character >= 'a' && character <= 'z') || (character >= '0' && character <= '9');
    }

    public static string SavePath(string slot)
    {
        if (string.IsNullOrEmpty(slot) || slot.Length > 64 || !IsLetterOrDigit(slot[0]))
            throw new ArgumentException("Invalid ExeWiz save slot.", "slot");

        foreach (var character in slot)
        {
            if (!IsLetterOrDigit(character) && character != '-' && character != '_')
                throw new ArgumentException("Invalid ExeWiz save slot.", "slot");
        }

        return Path.Combine(Get("EXEWIZ_SAVE_DIR"), "slot-" + slot + ".txt");
    }
}
