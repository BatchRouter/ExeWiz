Option Strict On
Imports System.IO
Imports System.Numerics
Imports Raylib_cs
Imports Raylib_cs.Raylib

Public Class OrbitWindow
    Private ReadOnly background As New Color(17, 18, 30, 255)
    Private ReadOnly card As New Color(33, 35, 51, 255)
    Private ReadOnly accent As New Color(255, 195, 106, 255)
    Private ReadOnly ink As New Color(247, 245, 240, 255)
    Private ReadOnly tally As Scene
    Private ReadOnly surface As Shader
    Private ReadOnly angle, fraction As Integer
    Private ReadOnly target As RenderTexture2D
    Private ReadOnly sprite As Texture2D
    Private ReadOnly intervals As New List(Of Double)
    Private ReadOnly camera As New Camera3D(New Vector3(0, 2.4F, 5), Vector3.Zero, Vector3.UnitY, 3.2F, CameraProjection.Orthographic)
    Private started As Double = -1
    Private previous As Double
    Private firstGeometry, firstImage As Integer
    Private shapeChanged, imageChanged As Boolean
    Private status As String = "4 untested"
    Private timing As String = "Run a cycle for intervals"

    Public Sub New(assets As String, model As Scene)
        tally = model
        surface = LoadShader(Path.Combine(assets, "surface.vert"), Path.Combine(assets, "surface.frag"))
        angle = GetShaderLocation(surface, "angle")
        fraction = GetShaderLocation(surface, "fraction")
        If surface.Id = Rlgl.GetShaderIdDefault() OrElse angle < 0 OrElse fraction < 0 Then
            Throw New InvalidDataException("Cannot compile the surface shaders")
        End If
        sprite = LoadTexture(Path.Combine(assets, "orbit.png"))
        If Not CBool(IsTextureValid(sprite)) Then Throw New InvalidDataException("Cannot decode orbit.png")
        target = LoadRenderTexture(512, 512)
        If Not CBool(IsRenderTextureValid(target)) Then Throw New Exception("Cannot create render target")
    End Sub

    Public Sub Run()
        Dim origin = GetTime()
        Try
            While Not CBool(WindowShouldClose())
                Dim t = GetTime() - origin
                DrawSurface(t)
                BeginDrawing()
                DrawPanel(t)
                EndDrawing()
            End While
        Finally
            UnloadRenderTexture(target)
            UnloadShader(surface)
            UnloadTexture(sprite)
        End Try
    End Sub

    Private Sub DrawSurface(t As Double)
        SetShaderValue(surface, angle, Scene.Turn(t), ShaderUniformDataType.Float)
        SetShaderValue(surface, fraction, Scene.Roundness(t), ShaderUniformDataType.Float)
        BeginTextureMode(target)
        ClearBackground(card)
        BeginMode3D(camera)
        BeginShaderMode(surface)
        DrawSphereEx(Vector3.Zero, 1, 64, 80, ink)
        EndShaderMode()
        EndMode3D()
        EndTextureMode()
    End Sub

    Private Function Button(caption As String, x As Integer, y As Integer, width As Integer) As Boolean
        Dim bounds As New Rectangle(x, y, width, 46)
        Dim hover As Boolean = CheckCollisionPointRec(GetMousePosition(), bounds)
        DrawRectangleRounded(bounds, 0.3F, 8, If(hover, ink, accent))
        DrawText(caption, x + (width - MeasureText(caption, 20)) \ 2, y + 13, 20, background)
        Return hover AndAlso CBool(IsMouseButtonPressed(MouseButton.Left))
    End Function

    Private Sub DrawPanel(t As Double)
        Dim w = GetScreenWidth(), h = GetScreenHeight(), x = w - 390
        Dim size = Math.Min(x - 64, h - 172), left = (x - size) \ 2, top = (h + 36 - size) \ 2
        ClearBackground(background)
        DrawText("Orbit Lab", 32, 28, 42, ink)
        DrawText("Visual Basic  /  .NET  /  OpenGL", 272, 42, 18, accent)
        Dim begin = Button(If(started < 0, "Run all tests", "Measuring..."), w - 214, 26, 182)
        DrawRectangle(32, 104, x - 64, h - 172, card)
        DrawTexturePro(target.Texture, New Rectangle(0, 0, 512, -512),
                       New Rectangle(left, top, size, size), Vector2.Zero, 0, ink)
        DrawText("TALLY", x, 114, 20, accent)
        If Button("Add", x, 220, 110) OrElse CBool(IsKeyPressed(KeyboardKey.Right)) Then tally.Add()
        If Button("Undo", x + 124, 220, 110) OrElse CBool(IsKeyPressed(KeyboardKey.Left)) Then tally.Undo()
        If Button("Reset", x + 248, 220, 110) OrElse CBool(IsKeyPressed(KeyboardKey.R)) Then tally.Reset()
        DrawText(tally.Count.ToString(), x, 147, 56, ink)
        DrawText("Right to add   Left to undo   R to reset", x, 282, 16, ink)
        DrawText("IMAGE MOTION", x, 336, 18, accent)
        Dim imageHeight = h - 544
        DrawRectangle(x, 370, 358, imageHeight, card)
        Dim position As New Vector2(x + 294 * Scene.Wave(t, 4), 370 + (imageHeight - 64) * Scene.Wave(t, 3))
        DrawTextureEx(sprite, position, 0, 0.5F, Color.White)
        DrawText($"{GetFPS()} FPS     {t:F1} s", x, h - 144, 24, ink)
        DrawText(timing, x, h - 104, 18, accent)
        DrawText(status, 32, h - 44, 18, ink)
        If begin AndAlso started < 0 Then
            started = t
            intervals.Clear()
            shapeChanged = False
            imageChanged = False
            status = "Measuring one six-second cycle..."
        End If
        If started >= 0 Then
            Dim elapsed = t - started
            If elapsed > 0 Then intervals.Add(1000 * (t - previous))
            If elapsed = 0 OrElse (elapsed > 1.5 AndAlso Not (shapeChanged AndAlso imageChanged)) Then
                Rlgl.DrawRenderBatchActive()
                Dim screen = LoadImageFromScreen()
                Dim shape = Sample(screen, left, top, size, size)
                Dim image = Sample(screen, x, 370, 358, imageHeight)
                UnloadImage(screen)
                If elapsed = 0 Then
                    firstGeometry = shape
                    firstImage = image
                Else
                    shapeChanged = shapeChanged OrElse firstGeometry <> shape
                    imageChanged = imageChanged OrElse firstImage <> image
                End If
            End If
            If elapsed >= 6 Then Finish(elapsed)
        End If
        previous = t
    End Sub

    Private Function Sample(screen As Image, x As Integer, y As Integer, w As Integer, h As Integer) As Integer
        Dim hash As New HashCode()
        For row As Integer = y To y + h - 1 Step 9
            For col As Integer = x To x + w - 1 Step 9
                hash.Add(GetImageColor(screen, col, row))
            Next
        Next
        Return hash.ToHashCode()
    End Function

    Private Sub Finish(elapsed As Double)
        intervals.Sort()
        Dim n = intervals.Count
        Dim median = intervals((n - 1) \ 2), p95 = intervals(CInt(Math.Ceiling(n * 0.95)) - 1)
        timing = $"Median {median:F1} ms    p95 {p95:F1} ms"
        Dim results As New Dictionary(Of String, Boolean) From {
            {"Counter", Checks.Counter()}, {"Motion", Checks.Motion()}, {"Shape", shapeChanged}, {"Image", imageChanged}}
        Dim passed = results.Values.Where(Function(ok) ok).Count()
        status = $"{passed} passed   {4 - passed} failed   0 untested    "
        For Each pair In results
            status &= "    " & pair.Key & If(pair.Value, " OK", " FAILED")
        Next
        Console.WriteLine($"{status} | {n / elapsed:F1} FPS | {timing}")
        started = -1
    End Sub
End Class
