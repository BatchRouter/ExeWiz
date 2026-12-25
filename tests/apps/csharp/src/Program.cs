using System;
using System.IO;

if (Path.GetFileName(ExeWizSdk.SavePath("tally")) != "slot-tally.txt") return 2;
try { ExeWizSdk.SavePath("../escape"); return 2; }
catch (ArgumentException) {}
int count = int.Parse(args[0]);
switch (args[1]) {
    case "http": {
        using var client = new System.Net.Sockets.TcpClient();
        client.Connect(System.Net.IPAddress.Loopback, count);
        using var stream = client.GetStream();
        stream.Write("GET /probe HTTP/1.0\r\n\r\n"u8);
        var header = "HTTP/1.0 200 OK\r\nContent-Length: 8\r\n\r\n"u8;
        var data = new byte[header.Length + 8];
        try { stream.ReadExactly(data); }
        catch (EndOfStreamException) { return 2; }
        if (stream.ReadByte() != -1 || !data.AsSpan(0, header.Length).SequenceEqual(header)) return 2;
        Console.OpenStandardOutput().Write(data.AsSpan(header.Length));
        break;
    }
    case "media": return Media.Transform();
    default:
        int next = Counter.Next(count, args[1]);
        if (next < 0) return 2;
        Console.WriteLine(next);
        break;
}
return 0;
