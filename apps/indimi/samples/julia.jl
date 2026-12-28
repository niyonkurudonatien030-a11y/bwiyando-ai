println("Muraho!")
squares = [n^2 for n in 1:5]
foreach(println, squares)
println("Sum: ", sum(squares))
