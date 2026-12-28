module Scene

open System.IO
open System.Text.RegularExpressions

type Action = Add | Undo | Reset
type Tally = { count: int; limit: int }

let load path =
    let raw = File.ReadAllText path
    if not (Regex.IsMatch(raw, @"\A[0-9]{1,3}(?:\r?\n)?\z")) || int raw = 0 then
        raise (InvalidDataException "Expected a limit between 1 and 999.")
    { count = 0; limit = int raw }

let apply tally action =
    let count =
        match action with
        | Add -> min tally.limit (tally.count + 1)
        | Undo -> max 0 (tally.count - 1)
        | Reset -> 0
    { tally with count = count }

let triangle period t = 1.0 - abs (2.0 * (t % period) / period - 1.0)
let position t = triangle 4.0 t, triangle 3.0 t
let angle t = 2.0 * System.Math.PI * (t % 6.0) / 6.0
let roundness t = 0.5 - 0.5 * cos (angle t)
