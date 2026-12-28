using Raylib_cs;
using static Raylib_cs.Raylib;

try
{
    var model = new Scene(Scene.LoadLimit(Path.Combine(AppContext.BaseDirectory, "assets/limit.txt")));
    if (args is ["--self-test"]) return Checks.Run();
    SetConfigFlags(ConfigFlags.ResizableWindow);
    InitWindow(1120, 760, "Orbit Lab");
    try
    {
        SetWindowMinSize(920, 680);
        SetTargetFPS(60);
        using var view = new Display(model);
        while (!WindowShouldClose()) view.Draw();
    }
    finally { CloseWindow(); }
    return 0;
}
catch (Exception error)
{
    Console.Error.WriteLine(error.Message);
    return 2;
}
