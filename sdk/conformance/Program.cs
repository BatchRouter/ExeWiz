using System.Buffers.Binary;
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
    case "media":
        byte[] b = File.ReadAllBytes("input.bin");
        if (b.Length != 2000) return 2;
        for (int i = 16; i < 1040; i += 4)
            for (int j = i; j < i + 3; j++)
                b[j] = (byte)((b[j] * b[i + 3] + 127) / 255);
        for (int i = 1040; i < b.Length; i += 2) {
            short sample = BinaryPrimitives.ReadInt16LittleEndian(b.AsSpan(i));
            BinaryPrimitives.WriteInt16LittleEndian(b.AsSpan(i), (short)(sample * 0.5));
        }
        File.WriteAllBytes("output.bin", b);
        break;
    case "add": Console.WriteLine(Math.Min(999, count + 1)); break;
    case "undo": Console.WriteLine(Math.Max(0, count - 1)); break;
    case "reset": Console.WriteLine(0); break;
    default: return 2;
}
return 0;
