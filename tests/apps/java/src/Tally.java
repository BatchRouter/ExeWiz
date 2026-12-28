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
            case "media": app.Media.transform(); break;
            default:
                int next = app.Counter.next(n, args[1]);
                if (next < 0) System.exit(2);
                System.out.println(next);
        }
    }
}
