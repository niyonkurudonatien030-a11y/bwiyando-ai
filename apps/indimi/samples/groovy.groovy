println "Muraho!"
def squares = (1..5).collect { it * it }
squares.each { println it }
println "Sum: ${squares.sum()}"
