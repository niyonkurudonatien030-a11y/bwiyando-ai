fn main() {
    let mut total = 0;
    println!("Muraho!");
    for n in 1..=5 {
        let square = n * n;
        println!("{square}");
        total += square;
    }
    println!("Sum: {total}");
}
