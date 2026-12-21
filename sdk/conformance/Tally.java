import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;

class Tally {
    public static void main(String[] args) throws java.io.IOException {
        if (!ExeWizSdk.savePath("tally").getFileName().toString().equals("slot-tally.txt"))
            System.exit(2);
        try { ExeWizSdk.savePath("../escape"); System.exit(2); }
        catch (IllegalArgumentException expected) {}
        int n = Integer.parseInt(args[0]);
        switch (args[1]) {
            case "http": {
                var ascii = java.nio.charset.StandardCharsets.US_ASCII;
                try (var socket = new java.net.Socket("127.0.0.1", n)) {
                    socket.getOutputStream().write("GET /probe HTTP/1.0\r\n\r\n".getBytes(ascii));
                    byte[] data = socket.getInputStream().readNBytes(128);
                    byte[] header = "HTTP/1.0 200 OK\r\nContent-Length: 8\r\n\r\n".getBytes(ascii);
                    if (data.length != header.length + 8 ||
                        !java.util.Arrays.equals(data, 0, header.length, header, 0, header.length))
                        System.exit(2);
                    System.out.write(data, header.length, 8);
                    System.out.flush();
                }
                break;
            }
            case "media":
                byte[] b = Files.readAllBytes(Path.of("input.bin"));
                if (b.length != 2000) System.exit(2);
                for (int i = 16; i < 1040; i += 4)
                    for (int j = i; j < i + 3; j++)
                        b[j] = (byte)(((b[j] & 255) * (b[i+3] & 255) + 127) / 255);
                ByteBuffer pcm = ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN);
                for (int i = 1040; i < b.length; i += 2)
                    pcm.putShort(i, (short)(pcm.getShort(i) * 0.5));
                Files.write(Path.of("output.bin"), b);
                break;
            case "add": System.out.println(Math.min(999, n + 1)); break;
            case "undo": System.out.println(Math.max(0, n - 1)); break;
            case "reset": System.out.println(0); break;
            default: System.exit(2);
        }
    }
}
