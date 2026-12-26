module Checks

open System.IO
open Scene

let bounds () =
    let zero = { count = 0; limit = 7 }
    let full = List.replicate 9 Add |> List.fold apply zero
    apply zero Undo = zero && full.count = 7 && (apply full Undo).count = 6 && apply full Reset = zero

let motion () =
    angle 86400. = 0. && roundness 3. = 1. && position 3. = (0.5, 0.) && position 12. = (0., 0.)

let run () =
    if not (bounds () && motion ()) then failwith "Tally or motion check failed"
    let path = Path.GetTempFileName()
    try
        File.WriteAllText(path, "7\r\n")
        if (load path).limit <> 7 then failwith "Setting ignored"
        for bad in [""; "0"; "-1"; "1000"; "7x"; "7\n\n"] do
            File.WriteAllText(path, bad)
            try
                load path |> ignore
                failwith "Invalid setting accepted"
            with :? InvalidDataException -> ()
    finally File.Delete path
    try
        load path |> ignore
        failwith "Missing setting accepted"
    with :? FileNotFoundException -> ()
    printfn "Passed counter, motion and settings checks."
