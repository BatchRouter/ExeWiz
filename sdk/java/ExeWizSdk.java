import java.nio.file.Path;

public final class ExeWizSdk {
    private ExeWizSdk() {}

    public static boolean available() {
        return "1".equals(System.getenv("EXEWIZ_SDK_VERSION"));
    }

    public static String get(String name) {
        if (!available()) {
            throw new IllegalStateException("ExeWiz SDK v1 is unavailable");
        }
        String value = System.getenv(name);
        if (value == null) {
            throw new IllegalStateException("Missing ExeWiz SDK field " + name);
        }
        return value;
    }

    public static Path savePath(String slot) {
        if (slot == null || !slot.matches("[a-z0-9][a-z0-9_-]{0,63}")) {
            throw new IllegalArgumentException("Invalid ExeWiz save slot");
        }
        return Path.of(get("EXEWIZ_SAVE_DIR"), "slot-" + slot + ".txt");
    }
}
