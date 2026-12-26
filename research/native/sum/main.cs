using System;
using System.Globalization;
using System.IO;
using System.Text;

static long Sum(Stream input)
{
    byte[] data = new byte[4097];
    int length = input.ReadAtLeast(data, data.Length, throwOnEndOfStream: false);
    if (length == data.Length) throw new FormatException();

    string[] tokens = Encoding.ASCII.GetString(data, 0, length)
        .Split(new[] { ' ', '\t', '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries);
    if (tokens.Length == 0) throw new FormatException();

    long total = 0;
    foreach (string token in tokens)
    {
        // Integer parsing can accept a plus sign or trailing NUL. The file format rejects both.
        var digits = token.AsSpan(token[0] == '-' ? 1 : 0);
        if (digits.IsEmpty || digits.ContainsAnyExceptInRange('0', '9'))
            throw new FormatException();
        total += int.Parse(token, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture);
    }
    return total;
}

try
{
    using Stream input = args.Length switch
    {
        0 => Console.OpenStandardInput(),
        1 => File.OpenRead(args[0]),
        _ => throw new FormatException()
    };
    Console.Write(Sum(input).ToString(CultureInfo.InvariantCulture) + "\n");
    return 0;
}
catch (Exception error) when (error is IOException or UnauthorizedAccessException
    or ArgumentException or FormatException or OverflowException)
{
    Console.Error.Write("invalid\n");
    return 2;
}
