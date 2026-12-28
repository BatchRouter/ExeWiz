import java.io.FileNotFoundException;
import javax.imageio.ImageIO;

public class SceneTest {
    public static void main(String[] args) throws Exception {
        if (!Scene.checkCounter() || Scene.morph(3) != 1 || Scene.morph(6) != 0 ||
            Scene.angle(86400) != 0 || Scene.wave(2, 4) != 1 || Scene.wave(2.25, 3) != .5)
            throw new AssertionError("Motion or tally mismatch");
        for (var input : new String[] {"", "0", "1000", "7x", "-1", "7\n\n"}) {
            try {
                new Scene(input);
                throw new AssertionError("Accepted " + input);
            } catch (IllegalArgumentException expected) { }
        }
        try {
            Scene.text("missing.txt");
            throw new AssertionError("Missing resource accepted");
        } catch (FileNotFoundException expected) { }
        try (var stream = Scene.resource("orbit.png")) {
            if (ImageIO.read(stream).getWidth() != 128) throw new AssertionError("PNG decode");
        }
        System.out.println("Passed tally, motion, settings and image checks.");
    }
}
