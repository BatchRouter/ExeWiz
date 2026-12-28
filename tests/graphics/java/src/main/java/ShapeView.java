import com.jogamp.opengl.*;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.util.zip.CRC32;

final class ShapeView implements GLEventListener {
    private int program, vertexArray, angle, morph, scale;
    private final String vertexSource, fragmentSource;
    String renderer = "Initializing OpenGL";
    double seconds;
    boolean sample;
    long fingerprint;

    ShapeView() throws IOException {
        vertexSource = Scene.text("shape.vert");
        fragmentSource = Scene.text("shape.frag");
    }

    private int compile(GL3 gl, int type, String source) {
        int shader = gl.glCreateShader(type);
        gl.glShaderSource(shader, 1, new String[] { source }, null);
        gl.glCompileShader(shader);
        int[] ok = new int[1];
        gl.glGetShaderiv(shader, GL3.GL_COMPILE_STATUS, ok, 0);
        if (ok[0] == 0) {
            byte[] log = new byte[2048];
            gl.glGetShaderInfoLog(shader, log.length, null, 0, log, 0);
            throw new GLException("Shader compilation failed: " + new String(log).trim());
        }
        return shader;
    }

    public void init(GLAutoDrawable drawable) {
        GL3 gl = drawable.getGL().getGL3();
        renderer = gl.glGetString(GL.GL_RENDERER);
        System.out.println("OpenGL " + gl.glGetString(GL.GL_VERSION) + " / " + renderer);
        program = gl.glCreateProgram();
        int vert = compile(gl, GL3.GL_VERTEX_SHADER, vertexSource);
        int frag = compile(gl, GL3.GL_FRAGMENT_SHADER, fragmentSource);
        gl.glAttachShader(program, vert);
        gl.glAttachShader(program, frag);
        gl.glLinkProgram(program);
        gl.glDeleteShader(vert);
        gl.glDeleteShader(frag);
        int[] ok = new int[1];
        gl.glGetProgramiv(program, GL3.GL_LINK_STATUS, ok, 0);
        if (ok[0] == 0) throw new GLException("Cannot link shape shaders");
        angle = gl.glGetUniformLocation(program, "angle");
        morph = gl.glGetUniformLocation(program, "morph");
        scale = gl.glGetUniformLocation(program, "scale");
        int[] arrays = new int[1];
        gl.glGenVertexArrays(1, arrays, 0);
        vertexArray = arrays[0];
        gl.glEnable(GL.GL_DEPTH_TEST);
        gl.glClearColor(0.075f, 0.11f, 0.18f, 1);
    }

    public void display(GLAutoDrawable drawable) {
        GL3 gl = drawable.getGL().getGL3();
        int w = drawable.getSurfaceWidth(), h = drawable.getSurfaceHeight();
        if (w == 0 || h == 0) return;
        float side = Math.min(w, h);
        gl.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT);
        gl.glUseProgram(program);
        gl.glUniform1f(angle, Scene.angle(seconds));
        gl.glUniform1f(morph, Scene.morph(seconds));
        gl.glUniform2f(scale, side / w, side / h);
        gl.glBindVertexArray(vertexArray);
        gl.glDrawArrays(GL.GL_TRIANGLES, 0, 6 * 6 * 48 * 48);
        if (sample) {
            int size = Math.min(256, Math.min(w, h));
            var buffer = ByteBuffer.allocateDirect(size * size * 4);
            gl.glReadPixels((w - size) / 2, (h - size) / 2, size, size, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, buffer);
            var crc = new CRC32();
            crc.update(buffer);
            fingerprint = crc.getValue();
            sample = false;
        }
    }

    public void reshape(GLAutoDrawable d, int x, int y, int w, int h) {
        d.getGL().glViewport(0, 0, w, h);
    }

    public void dispose(GLAutoDrawable drawable) {
        GL3 gl = drawable.getGL().getGL3();
        gl.glDeleteVertexArrays(1, new int[] {vertexArray}, 0);
        gl.glDeleteProgram(program);
    }
}
