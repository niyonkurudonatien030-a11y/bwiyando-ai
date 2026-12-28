// The class must not be "public" here, because the file is named prog.java.
class Main {
    public static void main(String[] args) {
        int total = 0;
        System.out.println("Muraho!");
        for (int n = 1; n <= 5; n++) {
            int square = n * n;
            System.out.println(square);
            total += square;
        }
        System.out.println("Sum: " + total);
    }
}
