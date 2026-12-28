package main

import "fmt"

func main() {
	total := 0
	fmt.Println("Muraho!")
	for n := 1; n <= 5; n++ {
		square := n * n
		fmt.Println(square)
		total += square
	}
	fmt.Println("Sum:", total)
}
