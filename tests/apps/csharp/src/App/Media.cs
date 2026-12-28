using System;
using System.Buffers.Binary;
using System.IO;

static class Media {
    public static int Transform() {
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
        return 0;
    }
}
