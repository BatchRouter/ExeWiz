open System
open System.IO

[<EntryPoint>]
let main args =
    try
        let asset name = Path.Combine(AppContext.BaseDirectory, "assets", name)
        let tally = Scene.load (asset "limit.txt")
        if args = [|"--self-test"|] then Checks.run ()
        else Window.show asset tally
        0
    with error ->
        eprintfn "%s" error.Message
        2
