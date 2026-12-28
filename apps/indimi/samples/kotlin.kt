fun main() {
    var total = 0
    println("Muraho!")
    for (n in 1..5) {
        val square = n * n
        println(square)
        total += square
    }
    println("Sum: $total")
}
