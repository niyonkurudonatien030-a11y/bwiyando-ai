Imports System

Module Program
    Sub Main()
        Dim total As Integer = 0
        Console.WriteLine("Muraho!")
        For n As Integer = 1 To 5
            Dim square As Integer = n * n
            Console.WriteLine(square)
            total += square
        Next
        Console.WriteLine("Sum: " & total)
    End Sub
End Module
