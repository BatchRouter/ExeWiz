module Window

open System
open System.Numerics
open Raylib_cs
open Scene

let private flag (value: CBool) : bool = CBool.op_Implicit value
let private dark = Color(11, 14, 28, 255)
let private panel = Color(22, 27, 45, 255)
let private blue = Color(144, 215, 255, 255)
let private white = Color(242, 242, 255, 255)
let private text x y size color (label: string) = Raylib.DrawText(label, x, y, size, color)

let private button x y width (label: string) =
    let area = Rectangle(float32 x, float32 y, float32 width, 46f)
    let hover = Raylib.CheckCollisionPointRec(Raylib.GetMousePosition(), area) |> flag
    Raylib.DrawRectangleRounded(area, 0.4f, 6, if hover then white else blue)
    text (x + (width - Raylib.MeasureText(label, 20)) / 2) (y + 13) 20 dark label
    hover && flag (Raylib.IsMouseButtonPressed(MouseButton.Left))

let private readPixels x y width height =
    Rlgl.DrawRenderBatchActive()
    let image = Raylib.LoadImageFromScreen()
    try
        [| for row in y .. 10 .. y + height - 1 do
               for col in x .. 10 .. x + width - 1 do
                   yield Raylib.GetImageColor(image, col, row) |]
    finally Raylib.UnloadImage image

let private loop initial shader location (planet: Texture2D) (target: RenderTexture2D) =
    let mutable tally = initial
    let mutable result = "4 untested"
    let mutable timings = "Run a cycle for intervals"
    let samples = ResizeArray<float>()
    let mutable testing = None
    let mutable previous = 0.
    let start = Raylib.GetTime()
    while not (flag (Raylib.WindowShouldClose())) do
        let t = Raylib.GetTime() - start
        let w, h = Raylib.GetScreenWidth(), Raylib.GetScreenHeight()
        let x = w - 386
        let side = min (x - 60) (h - 180)
        let left, top = (x - side) / 2, (h - side) / 2 + 16
        Raylib.SetShaderValue(shader, location, Vector2(float32 (angle t), float32 (roundness t)), ShaderUniformDataType.Vec2)
        Raylib.BeginTextureMode target
        Raylib.BeginShaderMode shader
        Raylib.DrawRectangle(0, 0, 384, 384, white)
        Raylib.EndShaderMode()
        Raylib.EndTextureMode()
        Raylib.BeginDrawing()
        Raylib.ClearBackground dark
        text 30 30 40 white "Orbit Lab"
        text 262 45 18 blue "F#  /  .NET  /  OpenGL"
        let label = if testing.IsSome then "Measuring..." else "Run all tests"
        let run = button (w - 216) 28 186 label
        Raylib.DrawRectangle(30, 106, x - 60, h - 176, panel)
        let bounds = Rectangle(float32 left, float32 top, float32 side, float32 side)
        Raylib.DrawTexturePro(target.Texture, Rectangle(0f,0f,384f,-384f), bounds, Vector2.Zero, 0f, white)
        text x 115 18 blue "TALLY"
        [ "Add", Add, KeyboardKey.Right; "Undo", Undo, KeyboardKey.Left; "Reset", Reset, KeyboardKey.R ]
        |> List.iteri (fun i (name, action, key) ->
            if button (x + i * 122) 216 110 name || flag (Raylib.IsKeyPressed key) then
                tally <- apply tally action)
        text x 147 52 white (string tally.count)
        text x 276 16 white "Right to add   Left to undo   R to reset"
        text x 333 18 blue "IMAGE MOTION"
        let imageHeight = h - 548
        Raylib.DrawRectangle(x, 370, 354, imageHeight, panel)
        let u, v = position t
        let pos = Vector2(float32 x + float32 u * 290f, 370f + float32 v * float32 (imageHeight - 64))
        Raylib.DrawTextureEx(planet, pos, 0f, 0.5f, white)
        text x (h - 143) 23 white (sprintf "%d FPS     %.1f s" (Raylib.GetFPS()) t)
        text x (h - 103) 18 blue timings
        text 30 (h - 45) 18 white result
        match testing with
        | None when run ->
            samples.Clear()
            result <- "Measuring one six-second cycle..."
            testing <- Some (t, readPixels left top side side, readPixels x 370 354 imageHeight, false, false)
        | Some (began, shape, sprite, moved, bounced) ->
            samples.Add((t - previous) * 1000.)
            let elapsed = t - began
            let changed = moved || (elapsed > 1.25 && shape <> readPixels left top side side)
            let reflected = bounced || (elapsed > 1.25 && sprite <> readPixels x 370 354 imageHeight)
            if elapsed >= 6. then
                let ordered = samples.ToArray() |> Array.sort
                let percentile p = ordered[int (ceil (p * float ordered.Length)) - 1]
                timings <- sprintf "Median %.1f ms    p95 %.1f ms" (percentile 0.5) (percentile 0.95)
                let tests = ["Counter", Checks.bounds (); "Motion", Checks.motion (); "Shape", changed; "Image", reflected]
                let passes = tests |> List.filter snd |> List.length
                let details = tests |> List.map (fun (n, ok) -> n + (if ok then " OK" else " FAILED")) |> String.concat "    "
                result <- sprintf "%d passed   %d failed   0 untested       %s" passes (4 - passes) details
                printfn "%s | %.1f FPS | %s" result (float samples.Count / elapsed) timings
                testing <- None
            else testing <- Some (began, shape, sprite, changed, reflected)
        | None -> ()
        previous <- t
        Raylib.EndDrawing()

let show (asset: string -> string) initial =
    Raylib.SetConfigFlags ConfigFlags.ResizableWindow
    Raylib.InitWindow(1120, 760, "Orbit Lab")
    try
        Raylib.SetWindowMinSize(920, 680)
        Raylib.SetTargetFPS 60
        let shader = Raylib.LoadShader((null: string), asset "orbit.frag")
        let location = Raylib.GetShaderLocation(shader, "phase")
        if shader.Id = Rlgl.GetShaderIdDefault() || location < 0 then failwith "Cannot compile orbit.frag"
        let planet = Raylib.LoadTexture(asset "orbit.png")
        if not (flag (Raylib.IsTextureValid planet)) then failwith "Cannot load orbit.png"
        let target = Raylib.LoadRenderTexture(384, 384)
        if not (flag (Raylib.IsRenderTextureValid target)) then failwith "Cannot create render target"
        try loop initial shader location planet target
        finally
            Raylib.UnloadRenderTexture target
            Raylib.UnloadTexture planet
            Raylib.UnloadShader shader
    finally Raylib.CloseWindow()
