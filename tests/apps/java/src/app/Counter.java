package app;

import java.nio.file.Files;
import java.nio.file.Path;

public final class Counter {
    public static int next(int n, String action) {
        try {
            int limit = Integer.parseInt(Files.readString(Path.of("assets/counter/limit.txt")).trim());
            return switch (action) {
                case "add" -> Math.min(limit, n + 1);
                case "undo" -> Math.max(0, n - 1);
                case "reset" -> 0;
                default -> -1;
            };
        } catch (java.io.IOException | NumberFormatException invalid) {
            return -1;
        }
    }
}
