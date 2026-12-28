import com.jogamp.opengl.*;
import com.jogamp.opengl.awt.GLCanvas;
import java.awt.*;
import java.awt.event.*;
import java.awt.image.BufferedImage;
import java.awt.image.DataBufferInt;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import javax.imageio.ImageIO;
import javax.swing.*;
import javax.swing.border.EmptyBorder;

public final class Main {
    private static final Color BG = new Color(10, 17, 30), CARD = new Color(19, 28, 46),
        INK = new Color(238, 247, 255), MUTED = new Color(167, 193, 223), AQUA = new Color(101, 236, 208);
    private final JFrame window = new JFrame("Orbit Lab");
    private final Scene scene = new Scene(Scene.text("limit.txt"));
    private final ShapeView shape = new ShapeView();
    private final GLCanvas canvas = new GLCanvas(new GLCapabilities(GLProfile.get(GLProfile.GL3)));
    private final JLabel tally = label("0", 42), speed = label("Starting…", 20),
        timing = label("Run a cycle for intervals", 17), result = label("4 untested", 18),
        device = label("Java  /  JVM  /  OpenGL", 15);
    private final JButton run = button("Run all tests", this::startTests);
    private final BufferedImage planet;
    private BufferedImage frame;
    private final JPanel motion = new JPanel() {
        protected void paintComponent(Graphics g) {
            super.paintComponent(g);
            if (frame != null) g.drawImage(frame, 0, 0, null);
        }
    };
    private final ArrayList<Double> intervals = new ArrayList<>();
    private long firstShape;
    private int firstImage, frames;
    private double start, previous, fpsStart, testStart = -1;
    private boolean geometryChanged, imageChanged;

    private Main() throws IOException {
        try (var input = Scene.resource("orbit.png")) {
            planet = ImageIO.read(input);
            if (planet == null) throw new IOException("Cannot decode orbit.png");
        }
        canvas.addGLEventListener(shape);
        canvas.setFocusable(false);
        var root = panel(new BorderLayout(24, 24));
        root.setBorder(new EmptyBorder(24, 32, 24, 32));
        window.setContentPane(root);
        var header = panel(new BorderLayout(32, 0));
        header.add(label("Orbit Lab", 36), BorderLayout.WEST);
        header.add(device);
        header.add(run, BorderLayout.EAST);
        root.add(header, BorderLayout.NORTH);
        root.add(canvas, BorderLayout.CENTER);
        var side = panel(new BorderLayout(0, 16));
        side.setPreferredSize(new Dimension(354, 550));
        var controls = panel(new GridLayout(5, 1, 0, 6));
        controls.setPreferredSize(new Dimension(354, 290));
        controls.add(label("TALLY", 16));
        controls.add(tally);
        var buttons = panel(new GridLayout(1, 3, 10, 0));
        buttons.add(button("Add", scene::add));
        buttons.add(button("Undo", scene::undo));
        buttons.add(button("Reset", scene::reset));
        controls.add(buttons);
        controls.add(label("Right to add    Left to undo    R to reset", 16));
        controls.add(label("IMAGE MOTION", 16));
        side.add(controls, BorderLayout.NORTH);
        motion.setBackground(CARD);
        side.add(motion);
        var stats = panel(new GridLayout(2, 1, 0, 10));
        stats.add(speed);
        stats.add(timing);
        side.add(stats, BorderLayout.SOUTH);
        root.add(side, BorderLayout.EAST);
        root.add(result, BorderLayout.SOUTH);
        result.setForeground(AQUA);
        KeyboardFocusManager.getCurrentKeyboardFocusManager().addKeyEventDispatcher(event -> {
            if (!window.isFocused() || event.getID() != KeyEvent.KEY_PRESSED) return false;
            switch (event.getKeyCode()) {
                case KeyEvent.VK_RIGHT -> scene.add();
                case KeyEvent.VK_LEFT -> scene.undo();
                case KeyEvent.VK_R -> scene.reset();
                case KeyEvent.VK_ESCAPE -> window.dispatchEvent(new WindowEvent(window, WindowEvent.WINDOW_CLOSING));
                default -> { return false; }
            }
            return true;
        });
        window.setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);
        window.setMinimumSize(new Dimension(900, 680));
        window.setSize(1120, 760);
        window.setLocationRelativeTo(null);
        window.setVisible(true);
        canvas.display();
        device.setText("Java  /  JVM  /  " + shape.renderer);
        start = System.nanoTime() / 1e9;
        new Timer(16, e -> draw()).start();
    }

    private static JPanel panel(LayoutManager layout) {
        var p = new JPanel(layout);
        p.setBackground(BG);
        return p;
    }

    private static JLabel label(String text, int size) {
        var l = new JLabel(text);
        l.setForeground(size > 18 ? INK : MUTED);
        l.setFont(new Font(Font.SANS_SERIF, Font.BOLD, size));
        return l;
    }

    private static JButton button(String name, Runnable action) {
        var b = new JButton(name);
        b.setBackground(AQUA);
        b.setForeground(BG);
        b.setFont(new Font(Font.SANS_SERIF, Font.BOLD, 17));
        b.addActionListener(e -> action.run());
        return b;
    }

    private void startTests() {
        testStart = System.nanoTime() / 1e9 - start;
        geometryChanged = imageChanged = false;
        intervals.clear();
        run.setEnabled(false);
        result.setText("Measuring one six-second cycle…");
    }

    private void draw() {
        double seconds = System.nanoTime() / 1e9 - start;
        var w = motion.getWidth();
        var h = motion.getHeight();
        if (w < 1 || h < 1) return;
        if (frame == null || frame.getWidth() != w || frame.getHeight() != h)
            frame = new BufferedImage(w, h, BufferedImage.TYPE_INT_RGB);
        var g = frame.createGraphics();
        g.setColor(CARD);
        g.fillRect(0, 0, w, h);
        int size = Math.min(68, Math.min(w, h));
        int x = (int)((w - size) * Scene.wave(seconds, 4));
        int y = (int)((h - size) * Scene.wave(seconds, 3));
        g.setRenderingHint(RenderingHints.KEY_INTERPOLATION, RenderingHints.VALUE_INTERPOLATION_BILINEAR);
        g.drawImage(planet, x, y, size, size, null);
        g.dispose();
        motion.repaint();
        tally.setText(Integer.toString(scene.count()));
        shape.seconds = seconds;
        boolean sample = testStart >= 0 && (intervals.isEmpty() || (seconds - testStart >= 1.5 && (!imageChanged || !geometryChanged)));
        shape.sample = sample;
        canvas.display();
        frames++;
        if (seconds - fpsStart >= 0.5) {
            speed.setText("%.1f FPS     %.1f s".formatted(frames / (seconds - fpsStart), seconds));
            frames = 0;
            fpsStart = seconds;
        }
        if (testStart >= 0) {
            if (sample) {
                int hash = Arrays.hashCode(((DataBufferInt)frame.getRaster().getDataBuffer()).getData());
                if (intervals.isEmpty()) {
                    firstShape = shape.fingerprint;
                    firstImage = hash;
                } else {
                    geometryChanged |= shape.fingerprint != firstShape;
                    imageChanged |= hash != firstImage;
                }
            }
            if (previous >= testStart) intervals.add(1000 * (seconds - previous));
            if (seconds - testStart >= 6 && !intervals.isEmpty()) finishTests(seconds);
        }
        previous = seconds;
    }

    private void finishTests(double seconds) {
        intervals.sort(null);
        int n = intervals.size();
        timing.setText("Median %.1f ms    p95 %.1f ms".formatted(
            intervals.get((n - 1) / 2), intervals.get((int)Math.ceil(n * .95) - 1)));
        boolean motionOK = Scene.angle(6) == 0 && Scene.morph(3) == 1 && Scene.wave(2, 4) == 1;
        var checks = new boolean[] {Scene.checkCounter(), motionOK, geometryChanged, imageChanged};
        String[] names = {"Counter", "Motion", "Shape", "Image"};
        var status = new StringBuilder();
        int passed = 0;
        for (int i = 0; i < checks.length; i++) {
            if (checks[i]) passed++;
            status.append("     ").append(names[i]).append(checks[i] ? " OK" : " FAILED");
        }
        result.setText("%d passed   %d failed   0 untested  ".formatted(passed, 4 - passed) + status);
        System.out.printf("%s | %.1f fps | %s%n", result.getText(), n / (seconds - testStart), timing.getText());
        testStart = -1;
        run.setEnabled(true);
    }

    public static void main(String[] args) throws Exception {
        UIManager.put("Button.gradient", null);
        SwingUtilities.invokeAndWait(() -> {
            try { new Main(); }
            catch (Exception error) {
                error.printStackTrace();
                System.exit(2);
            }
        });
    }
}
