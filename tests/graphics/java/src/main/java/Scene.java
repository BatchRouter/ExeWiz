import java.io.*;
import java.nio.charset.StandardCharsets;

final class Scene {
    private final int limit;
    private int count;

    Scene(String raw) {
        if (!raw.matches("[0-9]{1,3}(?:\\r?\\n)?") || (limit = Integer.parseInt(raw.strip())) == 0)
            throw new IllegalArgumentException("Expected a limit between 1 and 999");
    }

    static InputStream resource(String name) throws IOException {
        var stream = Scene.class.getResourceAsStream("/" + name);
        if (stream == null) throw new FileNotFoundException(name);
        return stream;
    }

    static String text(String name) throws IOException {
        try (var stream = resource(name)) {
            return new String(stream.readAllBytes(), StandardCharsets.UTF_8);
        }
    }

    int count() { return count; }
    void add() { if (count < limit) count++; }
    void undo() { if (count > 0) count--; }
    void reset() { count = 0; }

    static double wave(double time, double period) {
        return 1 - Math.abs(2 * (time % period) / period - 1);
    }

    static float angle(double seconds) { return (float)(seconds % 6 * Math.PI / 3); }
    static float morph(double seconds) { return (float)((1 - Math.cos(angle(seconds))) / 2); }

    static boolean checkCounter() {
        var scene = new Scene("7\r\n");
        scene.undo();
        if (scene.count() != 0) return false;
        for (int i = 0; i < 10; i++) scene.add();
        if (scene.count() != 7) return false;
        scene.undo();
        if (scene.count() != 6) return false;
        scene.reset();
        return scene.count() == 0;
    }
}
