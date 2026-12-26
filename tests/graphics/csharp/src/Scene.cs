using System.Globalization;

sealed class Scene(int limit)
{
    internal int Count { get; private set; }

    internal static int LoadLimit(string path)
    {
        var raw = File.ReadAllText(path);
        if (raw.EndsWith("\r\n")) raw = raw[..^2];
        else if (raw.EndsWith('\n')) raw = raw[..^1];
        if (!int.TryParse(raw, NumberStyles.None, CultureInfo.InvariantCulture, out var value)
            || value is < 1 or > 999 || !raw.All(char.IsAsciiDigit))
            throw new InvalidDataException("Expected a limit between 1 and 999.");
        return value;
    }

    internal void Add() => Count = Math.Min(Count + 1, limit);
    internal void Undo() => Count = Math.Max(0, Count - 1);
    internal void Reset() => Count = 0;
    internal static float Wave(double t, int period) => (float)(1 - Math.Abs(2 * (t % period) / period - 1));
    internal static float Morph(double t) => (float)(0.5 - 0.5 * Math.Cos(t % 6 * Math.Tau / 6));
    internal static float Angle(double t) => (float)(t % 6 * Math.Tau / 6);
}
