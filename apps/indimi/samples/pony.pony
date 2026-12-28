actor Main
  new create(env: Env) =>
    var total: U32 = 0
    var n: U32 = 1
    env.out.print("Muraho!")
    while n <= 5 do
      let square = n * n
      env.out.print(square.string())
      total = total + square
      n = n + 1
    end
    env.out.print("Sum: " + total.string())
