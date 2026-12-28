@main def run(): Unit =
  println("Muraho!")
  val squares = (1 to 5).map(n => n * n)
  squares.foreach(println)
  println(s"Sum: ${squares.sum}")
