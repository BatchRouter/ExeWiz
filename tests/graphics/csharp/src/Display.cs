using Raylib_cs;
using System.Numerics;
using static Raylib_cs.Raylib;

sealed class Display : IDisposable
{
    static readonly Color Ink = new(239, 248, 255, 255), Accent = new(101, 236, 208, 255),
        Ground = new(10, 17, 30, 255), Panel = new(19, 28, 46, 255), Muted = new(167, 193, 223, 255);
    readonly Shader shader;
    readonly Texture2D planet;
    readonly RenderTexture2D target;
    readonly int angle, morph;
    readonly Scene model;
    readonly double start;
    readonly List<double> samples = [];
    double? run;
    double previous;
    string results = "4 untested", timing = "Run a cycle for intervals";
    (int shape, int sprite)? first;
    bool shapeChanged, spriteChanged;

    internal Display(Scene model)
    {
        this.model = model;
        string asset = Path.Combine(AppContext.BaseDirectory, "assets");
        shader = LoadShader(null, Path.Combine(asset, "shape.fs"));
        angle = GetShaderLocation(shader, "angle");
        morph = GetShaderLocation(shader, "morph");
        if (!IsShaderValid(shader) || shader.Id == Rlgl.GetShaderIdDefault() || angle < 0 || morph < 0)
            throw new InvalidDataException("Cannot compile assets/shape.fs");
        planet = LoadTexture(Path.Combine(asset, "orbit.png"));
        if (!IsTextureValid(planet)) throw new InvalidDataException("Cannot decode assets/orbit.png");
        SetTextureFilter(planet, TextureFilter.Bilinear);
        target = LoadRenderTexture(448, 448);
        if (!IsRenderTextureValid(target)) throw new InvalidOperationException("Cannot create render target");
        start = GetTime();
    }

    static bool Button(string label, int x, int y, int width, bool primary = false)
    {
        Rectangle area = new(x, y, width, 46);
        bool over = CheckCollisionPointRec(GetMousePosition(), area);
        var fill = primary ? Accent : new Color(44, 63, 90, 255);
        DrawRectangleRounded(area, 0.3f, 6, over ? Muted : fill);
        DrawText(label, x + (width - MeasureText(label, 20)) / 2, y + 13, 20, primary || over ? Ground : Ink);
        return over && IsMouseButtonPressed(MouseButton.Left);
    }

    static int Fingerprint(Image image, int x, int y, int width, int height)
    {
        var hash = new HashCode();
        for (int i = x; i < x + width; i += 9)
            for (int j = y; j < y + height; j += 9)
                hash.Add(GetImageColor(image, i, j));
        return hash.ToHashCode();
    }

    void Measure(double now, int side, int top, int right, int bottom)
    {
        if (run is not double begin) return;
        var elapsed = now - begin;
        if (now > previous) samples.Add((now - previous) * 1000);
        previous = now;
        if (first == null || (elapsed >= 1.4 && (!shapeChanged || !spriteChanged)))
        {
            Rlgl.DrawRenderBatchActive();
            var image = LoadImageFromScreen();
            var shape = Fingerprint(image, 32 + (right - 58 - side) / 2, top, side, side);
            var sprite = Fingerprint(image, right, 370, 366, bottom - 370);
            UnloadImage(image);
            first ??= (shape, sprite);
            shapeChanged |= shape != first.Value.shape;
            spriteChanged |= sprite != first.Value.sprite;
        }
        if (elapsed < 6 || samples.Count == 0) return;
        samples.Sort();
        double percentile(double p) => samples[(int)Math.Ceiling(p * samples.Count) - 1];
        timing = $"Median {percentile(.5):F1} ms   p95 {percentile(.95):F1} ms";
        var checks = new[] { Checks.Counter(), Checks.Motion(), shapeChanged, spriteChanged };
        int passed = checks.Count(x => x);
        results = $"{passed} passed   {4 - passed} failed   0 untested";
        Console.WriteLine($"{results} | {samples.Count / elapsed:F1} fps | {timing} | shape {shapeChanged} | image {spriteChanged}");
        run = null;
    }

    internal void Draw()
    {
        double t = GetTime() - start;
        int w = GetScreenWidth(), h = GetScreenHeight(), right = w - 398;
        int side = Math.Min(right - 58, h - 176), top = (h + 36 - side) / 2;
        SetShaderValue(shader, angle, Scene.Angle(t), ShaderUniformDataType.Float);
        SetShaderValue(shader, morph, Scene.Morph(t), ShaderUniformDataType.Float);
        BeginTextureMode(target);
        BeginShaderMode(shader);
        DrawRectangle(0, 0, 448, 448, Color.White);
        EndShaderMode();
        EndTextureMode();

        BeginDrawing();
        ClearBackground(Ground);
        DrawText("Orbit Lab", 32, 30, 38, Ink);
        DrawText("C#   /   .NET   /   OpenGL", 232, 43, 19, Muted);
        if (Button(run == null ? "Run all tests" : $"Testing {Math.Max(0, 6 - (t - run.Value)):F1} s",
                   w - 216, 26, 184, true) && run == null)
        {
            run = previous = t;
            samples.Clear();
            first = null;
            shapeChanged = spriteChanged = false;
        }
        DrawRectangleRounded(new(32, 100, right - 58, h - 166), .03f, 8, Panel);
        DrawTexturePro(target.Texture, new(0, 0, 448, -448), new(32 + (right - 58 - side) / 2, top, side, side),
                       Vector2.Zero, 0, Color.White);
        DrawText("TALLY", right, 114, 20, Muted);
        if (Button("Add", right, 215, 112, true) || IsKeyPressed(KeyboardKey.Right)) model.Add();
        if (Button("Undo", right + 126, 215, 112) || IsKeyPressed(KeyboardKey.Left)) model.Undo();
        if (Button("Reset", right + 252, 215, 112) || IsKeyPressed(KeyboardKey.R)) model.Reset();
        DrawText(model.Count.ToString(), right, 142, 60, Ink);
        DrawText("Right to add    Left to undo    R to reset", right, 276, 16, Muted);
        DrawText("IMAGE MOTION", right, 334, 20, Muted);
        int bottom = h - 182;
        DrawRectangleRounded(new(right, 370, 366, bottom - 370), .08f, 8, Panel);
        DrawTextureEx(planet, new(right + Scene.Wave(t, 4) * 302, 370 + Scene.Wave(t, 3) * (bottom - 434)), 0, .5f, Color.White);
        DrawText($"{GetFPS()} FPS    {t:F1} s", right, h - 154, 24, Ink);
        DrawText(timing, right, h - 116, 19, Muted);
        DrawText(run == null ? results : "Measuring one six-second cycle...", 32, h - 45, 20, Accent);
        DrawText("Counter   /   Motion   /   Shape   /   Image", right, h - 46, 16, Muted);
        Measure(t, side, top, right, bottom);
        EndDrawing();
    }

    public void Dispose()
    {
        UnloadRenderTexture(target);
        UnloadTexture(planet);
        UnloadShader(shader);
    }
}
