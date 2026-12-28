using System;

class Program
{
    static void Main()
    {
        int total = 0;
        Console.WriteLine("Muraho!");
        for (int n = 1; n <= 5; n++)
        {
            int square = n * n;
            Console.WriteLine(square);
            total += square;
        }
        Console.WriteLine($"Sum: {total}");
    }
}
