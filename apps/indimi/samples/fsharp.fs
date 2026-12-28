[<EntryPoint>]
let main _ =
    printfn "Muraho!"
    let squares = [ for n in 1 .. 5 -> n * n ]
    squares |> List.iter (printfn "%d")
    printfn "Sum: %d" (List.sum squares)
    0
