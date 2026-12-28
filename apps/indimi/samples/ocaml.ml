let () =
  print_endline "Muraho!";
  let total = ref 0 in
  for n = 1 to 5 do
    let square = n * n in
    Printf.printf "%d\n" square;
    total := !total + square
  done;
  Printf.printf "Sum: %d\n" !total
