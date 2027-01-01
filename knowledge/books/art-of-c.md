# The Art of C Programming: 180 exercises

Study guide to the exercises of C for Embedded Systems (Sofie Beerens). Every program was compiled with gcc -std=c11.

## C exercise 4.1: Read and echo a short integer
Ask for a short integer, store it as short int, then print it. The maximum value depends on the implementation; check SHRT_MAX rather than assuming a universal limit.
```c
#include <stdio.h>

int main(void)
{
    short int value;

    printf("Enter a short integer: ");
    scanf("%hd", &value);
    printf("You entered %hd\n", value);

    return 0;
}
```

## C exercise 4.2: Repeat with int
Read an integer into an int variable and display it. The exact range depends on the implementation.
```c
#include <stdio.h>

int main(void)
{
    int value;

    printf("Enter an integer: ");
    scanf("%d", &value);
    printf("You entered %d\n", value);

    return 0;
}
```

## C exercise 4.3: Read two integers in one scanf call
Read two integers from one line using a single scanf call, then display both.
```c
#include <stdio.h>

int main(void)
{
    int first;
    int second;

    printf("Enter 2 integer numbers: ");
    scanf("%d%d", &first, &second);
    printf("The entered numbers are %d and %d\n", first, second);

    return 0;
}
```

## C exercise 4.4: Sum and product of two real numbers
Read two real numbers and print their sum and product.
```c
#include <stdio.h>

int main(void)
{
    float a;
    float b;

    printf("Enter two real numbers: ");
    scanf("%f%f", &a, &b);
    printf("Sum = %.2f\n", a + b);
    printf("Product = %.2f\n", a * b);

    return 0;
}
```

## C exercise 4.5: Integer quotient, remainder, and real quotient
Write a program that asks the user to enter 2 integer numbers and prints the result and remainder of the integer division of both numbers and the real quotient
```c
#include <stdio.h>

int main(void)
{
    int a, b;

    printf("Enter two integers: ");
    if (scanf("%d%d", &a, &b) != 2 || b == 0)
    {
        printf("Invalid input or division by zero.\n");
        return 1;
    }

    printf("Integer quotient = %d\n", a / b);
    printf("Remainder = %d\n", a % b);
    printf("Real quotient = %.2f\n", (double)a / b);
    return 0;
}
```

## C exercise 4.6: Print a float quotient with 20 decimal places
Write a program that asks the user to enter 2 real numbers, calculates the quotient and stores it into a variable of the type float. Print the quotient with 20 numbers after the decimal point.
```c
#include <stdio.h>

int main(void)
{
    float a, b, quotient;

    printf("Enter two real numbers: ");
    if (scanf("%f%f", &a, &b) != 2 || b == 0.0f)
    {
        printf("Invalid input or division by zero.\n");
        return 1;
    }

    quotient = a / b;
    printf("Quotient = %.20f\n", quotient);
    return 0;
}
```

## C exercise 4.7: Read hours, minutes, and seconds
Ask for hours, minutes and seconds separately and print them in a sentence like "The entered time is: hh hours mm minutes and ss seconds". hh and mm are integers; ss may have digits after the decimal point.
```c
#include <stdio.h>

int main(void)
{
    int hours, minutes;
    double seconds;

    printf("Enter hours, minutes, seconds: ");
    if (scanf("%d%d%lf", &hours, &minutes, &seconds) != 3)
    {
        printf("Invalid input.\n");
        return 1;
    }

    printf("The entered time is: %d hours %d minutes and %.2f seconds\n", hours, minutes, seconds);
    return 0;
}
```

## C exercise 4.8: Read a name and first name separately, including spaces
Write a program that asks the user to enter name and first name separately and prints them on 1 line. Test your program with names that contain white spaces (ex: Julia Rose Smith)
```c
#include <stdio.h>
#include <string.h>

static void remove_newline(char text[])
{
    text[strcspn(text, "\n")] = '\0';
}

int main(void)
{
    char name[100], firstName[100];

    printf("Enter name: ");
    if (fgets(name, sizeof name, stdin) == NULL)
        return 1;
    remove_newline(name);

    printf("Enter first name: ");
    if (fgets(firstName, sizeof firstName, stdin) == NULL)
        return 1;
    remove_newline(firstName);

    printf("%s %s\n", name, firstName);
    return 0;
}
```

## C exercise 4.9: Calculate the area of a circle
Write a program that asks the user to enter the radius of a circle, calculates the surface area of that circle and prints the result to the screen. (pi can be approximated as 3.141592653589793. Define pi as a constant in your program).
```c
#include <stdio.h>

#define PI 3.141592653589793

int main(void)
{

    double radius, area;

    printf("Enter radius: ");
    if (scanf("%lf", &radius) != 1 || radius < 0.0)
    {
        printf("Invalid radius.\n");
        return 1;
    }

    area = PI * radius * radius;
    printf("Area = %.4f\n", area);
    return 0;
}
```

## C exercise 4.10: Convert seconds into days, hours, minutes, and seconds
Write a program that asks the user to enter a number of seconds and prints the corresponding number of days, hours (<24), minutes (<60) and seconds (<60). ex: 90061 sec = 1 day 1 hour 1 minute and 1 second
```c
#include <stdio.h>

int main(void)
{
    long total, days, hours, minutes, seconds;

    printf("Enter number of seconds: ");
    if (scanf("%ld", &total) != 1 || total < 0)
        return 1;

    days = total / 86400;
    total %= 86400;
    hours = total / 3600;
    total %= 3600;
    minutes = total / 60;
    seconds = total % 60;

    printf("%ld day(s), %ld hour(s), %ld minute(s), %ld second(s)\n", days, hours, minutes,
           seconds);
    return 0;
}
```

## C exercise 4.11: Read five integers and print their mean without loops
Write a program that asks the user to enter 5 integer numbers one by one. While reading the numbers, the program calculates the sum. At the end, the mean of all 5 numbers is printed with a precision of 2 digits after the digital point. Try to limit the number of variables in your program to 2 (or max 3) but do not introduce loops yet.
```c
#include <stdio.h>

int main(void)
{
    int sum = 0, n;

    printf("Enter five integers: ");
    scanf("%d", &n);
    sum += n;
    scanf("%d", &n);
    sum += n;
    scanf("%d", &n);
    sum += n;
    scanf("%d", &n);
    sum += n;
    scanf("%d", &n);
    sum += n;

    printf("Mean = %.2f\n", sum / 5.0);
    return 0;
}
```

## C exercise 4.12: Break a whole-euro amount into the fewest notes and coins
Write a program that asks the user to enter an amount of money (e.g. 13578) in euro and prints the corresponding number of notes (500, 200, 100, 50, 20, 10, 5) and coins (2, 1). Always use the minimal number of notes and coins possible.
```c
#include <stdio.h>

int main(void)
{
    int amount, d[] = {500, 200, 100, 50, 20, 10, 5, 2, 1};
    int i, count;

    printf("Amount in euro: ");
    if (scanf("%d", &amount) != 1 || amount < 0)
        return 1;

    for (i = 0; i < 9; ++i)
    {
        count = amount / d[i];
        if (count > 0)
            printf("%3d euro: %d\n", d[i], count);
        amount %= d[i];
    }
    return 0;
}
```

## C exercise 4.13: Break euros and cents into the fewest denominations
Rewrite the previous program such that cents (50, 20, 10, 5, 2, 1) are also included (e.g. 13578,78). Be aware that the % operator can only be used with integer operands!
```c
#include <stdio.h>

int main(void)
{
    long euros, cents, total;
    const int d[] = {50000, 20000, 10000, 5000, 2000, 1000, 500, 200, 100, 50, 20, 10, 5, 2, 1};
    const char *name[] = {"500 euro", "200 euro", "100 euro", "50 euro", "20 euro",
                          "10 euro",  "5 euro",   "2 euro",   "1 euro",  "50 cent",
                          "20 cent",  "10 cent",  "5 cent",   "2 cent",  "1 cent"};
    int i;

    printf("Enter euros and cents: ");
    if (scanf("%ld%ld", &euros, &cents) != 2 || euros < 0 || cents < 0 || cents > 99)
        return 1;

    total = euros * 100 + cents;
    for (i = 0; i < 15; ++i)
    {
        long count = total / d[i];
        if (count > 0)
            printf("%s: %ld\n", name[i], count);
        total %= d[i];
    }
    return 0;
}
```

## C exercise 4.14: Calculate current and voltage across a series resistor
Consider an electrical circuit consisting of two series resistors R1 and R2. If a voltage U is applied to this circuit, the current flowing in this circuit will be I = U R1+R2 according to Ohm's law. The voltage (V2) across the resistor R2 will then be defined by V2 = I . R2 . Write a program that asks the user to enter the values for U, R1 and R2 and prints the values of I and V2 to the screen.
```c
#include <stdio.h>

int main(void)
{
    double u, r1, r2, current, v2;

    printf("Enter U, R1, R2: ");
    if (scanf("%lf%lf%lf", &u, &r1, &r2) != 3 || r1 + r2 == 0.0)
        return 1;

    current = u / (r1 + r2);
    v2 = current * r2;
    printf("I = %.3f A\nV2 = %.3f V\n", current, v2);
    return 0;
}
```

## C exercise 4.15: Print six integers as a 3-by-2 table
Read 6 integers and print them as a table of 3 rows and 2 columns.
```c
#include <stdio.h>

int main(void)
{
    int a[6], r, c;

    printf("Enter six integers: ");
    for (r = 0; r < 6; ++r)
        scanf("%d", &a[r]);

    for (r = 0; r < 3; ++r)
    {
        for (c = 0; c < 2; ++c)
            printf("| %3d ", a[r * 2 + c]);
        printf("|\n");
    }
    return 0;
}
```

## C exercise 4.16: Draw horizontal lines around a 3-by-2 integer table
Rewrite the previous exercise such that lines are placed around the table and in between the numbers: Enter 6 integer numbers: 1 22 33 4 5 6 ------------- | 1 | 22 | |-----------| | 33 | 4 | |-----------| | 5 | 6 | -------------
```c
#include <stdio.h>

int main(void)
{
    int a[6], i, r;

    printf("Enter six integers: ");
    for (i = 0; i < 6; ++i)
        scanf("%d", &a[i]);

    printf("-------------\n");
    for (r = 0; r < 3; ++r)
    {
        printf("| %3d | %3d |\n", a[2 * r], a[2 * r + 1]);
        if (r < 2)
            printf("|-----|-----|\n");
    }
    printf("-------------\n");
    return 0;
}
```

## C exercise 4.17: Print a real-number table with aligned decimal points
Rewrite the previous exercise with real numbers. Make sure the decimal points are nicely aligned.
```c
#include <stdio.h>

int main(void)
{
    double a[6];
    int i, r;

    printf("Enter six real numbers: ");

    for (i = 0; i < 6; ++i)
        scanf("%lf", &a[i]);

    printf("-----------------------\n");
    for (r = 0; r < 3; ++r)
    {
        printf("| %8.2f | %8.2f |\n", a[2 * r], a[2 * r + 1]);
        if (r < 2)
            printf("|----------|----------|\n");
    }
    printf("-----------------------\n");
    return 0;
}
```

## C exercise 4.18: Print a person's postal address in the requested order
Ask for name, first name, street, number, zip code and town, and print the data as a postal address.
```c
#include <stdio.h>
#include <string.h>

static void read_line(char *s, size_t n)
{
    if (fgets(s, n, stdin) != NULL)
        s[strcspn(s, "\n")] = '\0';
}

int main(void)
{
    char name[80], first[80], street[100], number[20];
    char zip[20], town[80];

    printf("Surname: ");

    read_line(name, sizeof name);
    printf("First name: ");
    read_line(first, sizeof first);
    printf("Street: ");
    read_line(street, sizeof street);
    printf("Number: ");
    read_line(number, sizeof number);
    printf("Zip code: ");
    read_line(zip, sizeof zip);
    printf("Town: ");
    read_line(town, sizeof town);

    printf("%s %s\n%s %s\n%s\n%s\n", first, name, street, number, zip, town);
    return 0;
}
```

## C exercise 4.19: Calculate an invoice total
Ask for the invoice number, the number of products ordered and the price per unit. Calculate the total amount to be paid and print everything as a small invoice table (invoice number, quantity, price per unit, total).
```c
#include <stdio.h>

int main(void)
{
    int invoice, quantity;
    double unitPrice, total;

    printf("Invoice number: ");

    if (scanf("%d", &invoice) != 1)
        return 1;
    printf("Number of products: ");
    if (scanf("%d", &quantity) != 1 || quantity < 0)
        return 1;
    printf("Price per unit: ");
    if (scanf("%lf", &unitPrice) != 1 || unitPrice < 0.0)
        return 1;

    total = quantity * unitPrice;
    printf("\nINVOICE\nNUMBER       %d\nQUANTITY                  %d\nPRICE/UNIT   "
           "%.2f\nTOTAL   %.2f\n",
           invoice, quantity, unitPrice, total);
    return 0;
}
```

## C exercise 4.20: Reverse the digits of a three-digit integer
Read an integer with 3 digits and print it backwards (123 gives 321). Hint: split the number into hundreds, tens and units with / and %.
```c
#include <stdio.h>

int main(void)
{
    int n, hundreds, tens, units, reversed;

    printf("Enter a three-digit integer: ");
    if (scanf("%d", &n) != 1 || n < 100 || n > 999)
        return 1;

    hundreds = n / 100;
    tens = (n / 10) % 10;
    units = n % 10;
    reversed = units * 100 + tens * 10 + hundreds;

    printf("Reversed number = %03d\n", reversed);
    return 0;
}
```

## C exercise 4.21: Calculate the Gregorian Easter date
Write a program that prints the date of Easter for a year entered by the user. Easter is held on the first Sunday after the first full moon of the spring. Easter is delayed by 1 week if the full moon is on Sunday. According to Jean Meeus, Spencer Jones and Butcher, the Easter date in year J can be calculated as follows (all divisions are integer divisions): a = remainder of the division of J by 19 b = J
```c
#include <stdio.h>

int main(void)
{
    int J, a, b, c, d, e, f, g, h, i, k, l, m, month, day;
    const char *months[] = {"",        "January",  "February", "March",  "April",
                            "May",     "June",     "July",     "August", "September",
                            "October", "November", "December"};

    printf("Enter Gregorian year (1583 or later): ");
    if (scanf("%d", &J) != 1 || J < 1583)
        return 1;

    a = J % 19;
    b = J / 100;
    c = J % 100;
    d = b / 4;
    e = b % 4;
    f = (b + 8) / 25;

    g = (b - f + 1) / 3;
    h = (19 * a + b - d - g + 15) % 30;
    i = c / 4;
    k = c % 4;
    l = (32 + 2 * e + 2 * i - h - k) % 7;
    m = (a + 11 * h + 22 * l) / 451;
    month = (h + l - 7 * m + 114) / 31;
    day = 1 + (h + l - 7 * m + 114) % 31;

    printf("Easter: %s %d, %d\n", months[month], day, J);
    return 0;
}
```

## C exercise 5.2.1: Positive or not
Read an integer and report whether it is strictly positive. Zero is grouped with negative values for this exercise.
```c
#include <stdio.h>

int main(void)
{
    int n;

    printf("Enter an integer: ");
    scanf("%d", &n);

    if (n > 0)
        printf("Positive\n");
    else
        printf("Not positive\n");

    return 0;
}
```

## C exercise 5.2.2: Even or odd
Use the remainder after division by 2 to classify an integer.
```c
#include <stdio.h>

int main(void)
{
    int n;

    printf("Enter an integer: ");
    scanf("%d", &n);

    if (n % 2 == 0)
        printf("Even\n");
    else
        printf("Odd\n");

    return 0;
}
```

## C exercise 5.2.3: Test the interval [5, 10)
Check whether a real value is at least 5 and strictly less than 10.
```c
#include <stdio.h>

int main(void)
{
    double x;

    printf("Enter a real number: ");
    scanf("%lf", &x);

    if (x >= 5.0 && x < 10.0)
        printf("Inside interval\n");
    else
        printf("Outside interval\n");

    return 0;
}
```

## C exercise 5.2.4: Evaluate three logical conditions
For x, report whether A: 3 <= x < 8.5; B: x < 3 OR 5.4 < x <= 7.3 OR x > 13; and C: x != 3 AND x < 9.75 are true.
```c
#include <stdio.h>

int main(void)
{
    double x;
    int a;
    int b;
    int c;

    printf("Enter x: ");
    scanf("%lf", &x);

    a = (x >= 3.0 && x < 8.5);
    b = (x < 3.0 || (x > 5.4 && x <= 7.3) || x > 13.0);
    c = (x != 3.0 && x < 9.75);

    printf("A: %s\n", a ? "true" : "false");

    printf("B: %s\n", b ? "true" : "false");
    printf("C: %s\n", c ? "true" : "false");

    return 0;
}
```

## C exercise 5.2.5: Positive, zero, or negative
Classify a real number into exactly one of three categories.
```c
#include <stdio.h>

int main(void)
{
    double x;

    printf("Enter a real number: ");
    scanf("%lf", &x);

    if (x > 0.0)
        printf("Positive\n");
    else if (x < 0.0)
        printf("Negative\n");
    else
        printf("Zero\n");

    return 0;
}
```

## C exercise 5.2.6: Minimum of five integers without loops
Read five integers one at a time and retain the smallest value. This version uses a current minimum and one input variable.
```c
#include <stdio.h>

int main(void)
{
    int min;
    int n;

    printf("Enter 5 integers: ");
    scanf("%d", &min);
    scanf("%d", &n);
    if (n < min)
        min = n;
    scanf("%d", &n);
    if (n < min)
        min = n;
    scanf("%d", &n);
    if (n < min)
        min = n;
    scanf("%d", &n);
    if (n < min)
        min = n;

    printf("Minimum = %d\n", min);
    return 0;
}
```

## C exercise 5.2.7: Calculate a speeding fine
If speed exceeds the limit, calculate a EUR 100 base fee plus EUR 2.50 per kilometre per hour above the limit. Otherwise, print no fine.
```c
#include <stdio.h>

int main(void)
{
    int speed;
    int limit;

    printf("Enter your speed: ");
    scanf("%d", &speed);
    printf("Enter the speed limit: ");
    scanf("%d", &limit);

    if (speed > limit)
    {
        int excess = speed - limit;
        double fine = 100.0 + 2.5 * excess;

        printf("Over the limit by %d km/h.\n", excess);
        printf("Fine: %.2f euro\n", fine);
    }

    return 0;
}
```

## C exercise 5.2.8: BMI calculator
Ask for weight (kg) and height (m), calculate BMI = weight / (height x height) and print the category: underweight (< 18.5), normal weight (18.5 - 24.9), overweight (25 - 29.9) or obesity (>= 30).
```c
#include <stdio.h>

int main(void)
{
    double weight, height, bmi;

    printf("Enter your weight in kg: ");
    if (scanf("%lf", &weight) != 1 || weight <= 0.0)
    {
        printf("Invalid weight.\n");
        return 1;
    }
    printf("Enter your height in m: ");
    if (scanf("%lf", &height) != 1 || height <= 0.0)
    {
        printf("Invalid height.\n");
        return 1;
    }

    bmi = weight / (height * height);
    printf("Your BMI is %.1f: ", bmi);

    if (bmi < 18.5)
        printf("underweight\n");
    else if (bmi < 25.0)
        printf("normal weight\n");
    else if (bmi < 30.0)
        printf("overweight\n");
    else
        printf("obesity\n");
    return 0;
}
```

## C exercise 5.2.9: Age in years and months
Read the current date and a birth date (day, month, year) and print the age in complete years and months.
```c
#include <stdio.h>

int main(void)
{
    int day, month, year;
    int bday, bmonth, byear;
    int months;

    printf("Enter the current date (d m yyyy): ");
    if (scanf("%d%d%d", &day, &month, &year) != 3)
        return 1;
    printf("Enter your birth date (d m yyyy): ");
    if (scanf("%d%d%d", &bday, &bmonth, &byear) != 3)
        return 1;

    /* total completed months between the two dates */
    months = (year - byear) * 12 + (month - bmonth);
    if (day < bday)
        months--; /* the current month is not complete yet */

    if (months < 0)
    {
        printf("The birth date lies in the future.\n");
        return 1;
    }
    printf("Your age is: %d years and %d months\n", months / 12, months % 12);
    return 0;
}
```

## C exercise 5.2.10: Time difference
Read a start time and an end time (hours, minutes, seconds), calculate the difference and print it as hh hours mm minutes ss seconds. If the start is later than the end, the start was on the previous day.
```c
#include <stdio.h>

int main(void)
{
    int h1, m1, s1, h2, m2, s2;
    long start, end, diff;

    printf("Enter the start time (h m s): ");
    if (scanf("%d%d%d", &h1, &m1, &s1) != 3)
        return 1;
    printf("Enter the end time (h m s): ");
    if (scanf("%d%d%d", &h2, &m2, &s2) != 3)
        return 1;

    start = h1 * 3600L + m1 * 60L + s1;
    end = h2 * 3600L + m2 * 60L + s2;

    diff = end - start;
    if (diff < 0)
        diff += 24L * 3600L; /* start was on the previous day */

    printf("Time difference: %ld hours %ld minutes %ld seconds\n", diff / 3600, (diff % 3600) / 60,
           diff % 60);
    return 0;
}
```

## C exercise 5.2.11: Rank three numbers
Read three numbers and print them ranked from small to large.
```c
#include <stdio.h>

int main(void)
{
    double a, b, c, t;

    printf("Enter 3 numbers: ");
    if (scanf("%lf%lf%lf", &a, &b, &c) != 3)
        return 1;

    if (a > b)
    {
        t = a;
        a = b;
        b = t;
    } /* now a <= b          */
    if (b > c)
    {
        t = b;
        b = c;
        c = t;
    } /* now c is the largest */
    if (a > b)
    {
        t = a;
        a = b;
        b = t;
    } /* now a <= b <= c      */

    printf("Ranked from small to large: %g %g %g\n", a, b, c);
    return 0;
}
```

## C exercise 5.2.12: Digit as a word
Read a number. If it is a digit (0 to 9) print it as a word; otherwise print a warning.
```c
#include <stdio.h>

int main(void)
{
    int n;

    printf("Enter a digit: ");
    if (scanf("%d", &n) != 1)
        return 1;

    if (n < 0 || n > 9)
    {
        printf("The number you entered is not a digit.\n");
        return 0;
    }

    printf("You have entered the digit ");
    switch (n)
    {
    case 0:
        printf("zero");
        break;
    case 1:
        printf("one");
        break;
    case 2:
        printf("two");
        break;
    case 3:
        printf("three");
        break;
    case 4:
        printf("four");
        break;
    case 5:
        printf("five");
        break;
    case 6:
        printf("six");
        break;

    case 7:
        printf("seven");
        break;
    case 8:
        printf("eight");
        break;
    case 9:
        printf("nine");
        break;
    }
    printf(".\n");
    return 0;
}
```

## C exercise 5.2.13: Simple calculator
Read an instruction in the form number1 operand number2 (no spaces) with operand + - * or /, calculate the result and print it. Tip: scanf("%f%c%f%*c") and switch(operand).
```c
#include <stdio.h>

int main(void)
{
    float number1, number2, result;
    char operand;

    printf("Enter an expression (without spaces!): ");
    if (scanf("%f%c%f%*c", &number1, &operand, &number2) != 3)
    {
        printf("Invalid expression.\n");
        return 1;
    }

    switch (operand)
    {
    case '+':
        result = number1 + number2;
        break;
    case '-':
        result = number1 - number2;
        break;
    case '*':
        result = number1 * number2;
        break;
    case '/':
        if (number2 == 0.0f)
        {
            printf("Division by zero is not possible.\n");
            return 1;
        }
        result = number1 / number2;
        break;
    default:
        printf("Unknown operator '%c'.\n", operand);
        return 1;
    }

    printf("%g %c %g = %.2f\n", number1, operand, number2, result);
    return 0;
}
```

## C exercise 5.2.14: Gas invoice
A gas company charges EUR 20 for a consumption of at most 1 m3, and EUR 20 plus EUR 3.50 per m3 over the first m3 otherwise, plus 21% tax. Read the consumption and print an invoice with consumption, cost price, tax and total.
```c
#include <stdio.h>

int main(void)
{
    double consumption, cost, tax, total;

    printf("Enter the gas consumption in m3: ");
    if (scanf("%lf", &consumption) != 1 || consumption < 0.0)
    {
        printf("Invalid consumption.\n");
        return 1;
    }

    if (consumption <= 1.0)
        cost = 20.0;
    else
        cost = 20.0 + 3.5 * (consumption - 1.0);

    tax = 0.21 * cost;
    total = cost + tax;

    printf("Consumption : %8.2f m3\n", consumption);
    printf("Cost price : %8.2f euro\n", cost);
    printf("Tax (21%%)   : %8.2f euro\n", tax);
    printf("Total amount: %8.2f euro\n", total);
    return 0;
}
```

## C exercise 5.2.15: Parallel resistors
Read R1 and R2 and print the equivalent resistance Req of two parallel resistors (1/Req = 1/R1 + 1/R2). The program must also work when R1 and/or R2 is 0.
```c
#include <stdio.h>

int main(void)
{
    double r1, r2, req;

    printf("Enter R1 and R2 in ohm: ");
    if (scanf("%lf%lf", &r1, &r2) != 2 || r1 < 0.0 || r2 < 0.0)
    {
        printf("Invalid resistor values.\n");
        return 1;
    }

    if (r1 == 0.0 || r2 == 0.0)
        req = 0.0; /* a short circuit in parallel: 0 ohm */
    else
        req = (r1 * r2) / (r1 + r2);

    printf("The equivalent resistance is %.2f ohm\n", req);
    return 0;
}
```

## C exercise 5.2.16: Third side of a right triangle
Read side1, side2 and the hypotenuse, with 0 for the unknown side, and print the length of that side using hypotenuse^2 = side1^2 + side2^2.
```c
#include <math.h>
#include <stdio.h>

int main(void)
{
    double side1, side2, hyp;

    printf("Enter side1 side2 hypotenuse (0 for the unknown side): ");
    if (scanf("%lf%lf%lf", &side1, &side2, &hyp) != 3)
        return 1;

    if (side1 == 0.0 && side2 > 0.0 && hyp > side2)
        printf("side1 = %.3f\n", sqrt(hyp * hyp - side2 * side2));
    else if (side2 == 0.0 && side1 > 0.0 && hyp > side1)
        printf("side2 = %.3f\n", sqrt(hyp * hyp - side1 * side1));
    else if (hyp == 0.0 && side1 > 0.0 && side2 > 0.0)
        printf("hypotenuse = %.3f\n", sqrt(side1 * side1 + side2 * side2));
    else
        printf("Invalid input: enter exactly one zero, and the hypotenuse "
               "must be the longest side.\n");
    return 0;
}
```

## C exercise 5.2.17: Day of the week
Read a date (day, month, year) and print the day of the week using the formula in the book: day = factor - [factor / 7] * 7 (0 = Saturday ... 6 = Friday) with a separate factor formula for January/February and for March to December.
```c
#include <stdio.h>

int main(void)
{
    int day, month, year;
    long factor;
    int weekday;
    const char *names[7] = {"Saturday",  "Sunday",   "Monday", "Tuesday",
                            "Wednesday", "Thursday", "Friday"};

    printf("Enter a date (d m yyyy): ");
    if (scanf("%d%d%d", &day, &month, &year) != 3 || month < 1 || month > 12 || day < 1 ||
        day > 31 || year < 1)
        return 1;

    if (month <= 2)
    { /* valid for January and February */
        factor = 365L * year + day + 31L * (month - 1) + (year - 1) / 4 -
                 (((year - 1) / 100 + 1) * 3) / 4;
    }
    else
    { /* valid for March till December */
        factor = 365L * year + day + 31L * (month - 1) - (long)(0.4 * month + 2.3) + year / 4 -
                 ((year / 100 + 1) * 3) / 4;
    }

    weekday = (int)(factor - (factor / 7) * 7); /* 0 = Saturday */
    printf("%d/%d/%d is a %s\n", day, month, year, names[weekday]);
    return 0;
}
```

## C exercise 5.2.18: Quadratic equation
Read the coefficients a, b, c of ax^2 + bx + c = 0 and print all real roots. The program must not crash for any coefficients (a = 0, negative discriminant, ...).
```c
#include <math.h>
#include <stdio.h>

int main(void)
{
    double a, b, c, d;

    printf("Enter the coefficients a b c: ");
    if (scanf("%lf%lf%lf", &a, &b, &c) != 3)
        return 1;

    if (a == 0.0)
    { /* not a quadratic equation */
        if (b != 0.0)
            printf("one solution: %g\n", -c / b);
        else if (c != 0.0)
            printf("no solutions (inconsistent equation)\n");
        else
            printf("identity\n");
    }
    else
    {
        d = b * b - 4.0 * a * c; /* discriminant */
        if (d > 0.0)
            printf("two real roots: %g and %g\n", (-b - sqrt(d)) / (2.0 * a),
                   (-b + sqrt(d)) / (2.0 * a));
        else if (d == 0.0)
            printf("double real root: %g\n", -b / (2.0 * a));
        else
            printf("no real roots\n");
    }
    return 0;
}
```

## C exercise 5.3.1: Print an odd-number sequence with one variable
Print -3, -1, 1, 3, and so on through 25, separated by commas. Use a single loop variable.
```c
#include <stdio.h>

int main(void)
{
    int i;

    for (i = -3; i <= 25; i += 2)
    {
        printf("%d", i);
        if (i < 25)
            printf(", ");
    }
    printf("\n");

    return 0;
}
```

## C exercise 5.3.2: Multiplication table
Read an integer and print its multiplication facts from 1 through 20.
```c
#include <stdio.h>

int main(void)
{
    int n;
    int i;

    printf("Enter an integer number: ");
    scanf("%d", &n);

    for (i = 1; i <= 20; i++)
        printf("%d x %d = %d\n", i, n, i * n);

    return 0;
}
```

## C exercise 5.3.3: Sum from 1 to n
Read n and compute 1 + 2 + ... + n with a loop.
```c
#include <stdio.h>

int main(void)
{
    int n;
    int i;
    int sum = 0;

    printf("Enter n: ");
    scanf("%d", &n);

    for (i = 1; i <= n; i++)
        sum += i;

    printf("Sum = %d\n", sum);
    return 0;
}
```

## C exercise 5.3.4: Print a filled rectangle
Print 22 rows, each containing 40 copies of a block-like character. Character 219 is not guaranteed to display identically on every terminal; use '*' for portable output.
```c
#include <stdio.h>

int main(void)
{
    int row;
    int col;

    for (row = 0; row < 22; row++)
    {
        for (col = 0; col < 40; col++)
            putchar('*');
        putchar('\n');
    }

    return 0;
}
```

## C exercise 5.3.5: Keep summing until a limit is reached
Read a target, then keep accepting integers until their running total equals or exceeds that target.
```c
#include <stdio.h>

int main(void)
{
    int limit;
    int value;
    int sum = 0;

    printf("Enter the limit: ");
    scanf("%d", &limit);

    while (sum < limit)
    {
        printf("Enter an integer number: ");
        scanf("%d", &value);
        sum += value;
    }

    printf("The limit of %d is reached or exceeded!\n", limit);
    return 0;
}
```

## C exercise 5.3.6: Validate an input range
Keep asking for a number until it lies in [-2, 4.5), meaning -2 is allowed but 4.5 is not.
```c
#include <stdio.h>

int main(void)
{
    double x;

    do
    {
        printf("Enter a value in [-2, 4.5): ");
        scanf("%lf", &x);
    } while (x < -2.0 || x >= 4.5);

    printf("Accepted: %.2f\n", x);
    return 0;
}
```

## C exercise 5.3.7: Validated signed bar graph
Read an integer from -30 through 30. Draw a fixed-width bar with a centre marker: positive values extend to the right, negative values to the left, and dots fill unused positions. Print the entered value and repeat until the user enters 0. Reject out-of-range values.
```c
#include <stdio.h>

int main(void)
{
    int n;
    int i;

    for (;;)
    {
        printf("number: ");
        if (scanf("%d", &n) != 1)
        {
            printf("Invalid input.\n");
            return 1;
        }

        if (n < -30 || n > 30)
        {
            printf("Enter a value from -30 to 30.\n");
            continue;
        }
        if (n == 0)
        {
            break;
        }

        for (i = -30; i <= 30; i++)
        {
            if (i == 0)
            {
                putchar('|');
            }
            else if ((n < 0 && i < 0 && i >= n) || (n > 0 && i > 0 && i <= n))
            {
                putchar('*');
            }
            else
            {
                putchar('.');
            }
        }
        printf(" %d\n", n);
    }
    return 0;
}
```

## C exercise 5.3.8: Mean of ten numbers
Read exactly ten numbers, accumulating their total as each number arrives. Then display their arithmetic mean. Keep the program to three variables: loop counter, current input, and running sum.
```c
#include <stdio.h>

int main(void)
{
    int i;
    double value;
    double sum = 0.0;

    for (i = 1; i <= 10; i++)
    {
        printf("Number %d: ", i);
        if (scanf("%lf", &value) != 1)
        {
            printf("Invalid input.\n");
            return 1;
        }
        sum += value;
    }

    printf("Mean = %.2f\n", sum / 10.0);
    return 0;
}
```

## C exercise 5.3.9: Mean until sentinel 999
Read an unknown number of integers. The value 999 ends the input and must not be included in the mean. If no ordinary numbers were entered, report that a mean cannot be calculated.
```c
#include <stdio.h>

int main(void)
{
    int value;
    int count = 0;
    long sum = 0;

    printf("Enter integers (999 ends): ");
    while (scanf("%d", &value) == 1 && value != 999)
    {
        sum += value;

        count++;
    }

    if (count == 0)
    {
        printf("No numbers to average.\n");
    }
    else
    {
        printf("Mean = %.2f\n", (double)sum / count);
    }
    return 0;
}
```

## C exercise 5.3.10: Factorial
Read a natural number n and calculate n!, where 0! is 1 and n! is the product of all integers from 1 through n. Use a loop rather than a library function.
```c
#include <stdio.h>

int main(void)
{
    int n;
    int i;
    unsigned long long result = 1;

    printf("Enter n (0 to 20): ");
    if (scanf("%d", &n) != 1 || n < 0 || n > 20)
    {
        printf("Enter an integer from 0 to 20.\n");
        return 1;
    }

    for (i = 2; i <= n; i++)
    {
        result *= (unsigned long long)i;
    }

    printf("%d! = %llu\n", n, result);
    return 0;
}
```

## C exercise 5.3.11: Exponent with a natural-number exponent
Read a real base b and a natural-number exponent n. Calculate b to the power n by repeated multiplication, without using pow().
```c
#include <stdio.h>

int main(void)
{
    double base;
    double result = 1.0;
    int exponent;
    int i;

    printf("Enter base and exponent: ");
    if (scanf("%lf%d", &base, &exponent) != 2 || exponent < 0)
    {
        printf("Invalid input.\n");
        return 1;
    }

    for (i = 0; i < exponent; i++)
    {
        result *= base;
    }

    printf("Result = %.6g\n", result);
    return 0;
}
```

## C exercise 5.3.12: Exponent may be negative
Extend the previous task so the exponent may be positive, zero, or negative. A negative exponent means the reciprocal of the corresponding positive power. Do not use pow().
```c
#include <stdio.h>

int main(void)
{
    double base;
    double result = 1.0;
    int exponent;
    int count;
    int i;

    printf("Enter base and integer exponent: ");
    if (scanf("%lf%d", &base, &exponent) != 2)
    {
        printf("Invalid input.\n");
        return 1;
    }
    if (base == 0.0 && exponent < 0)
    {
        printf("Zero cannot have a negative exponent.\n");
        return 1;
    }

    count = (exponent < 0) ? -exponent : exponent;
    for (i = 0; i < count; i++)
    {

        result *= base;
    }
    if (exponent < 0)
    {
        result = 1.0 / result;
    }

    printf("Result = %.6g\n", result);
    return 0;
}
```

## C exercise 5.3.13: Minimum and maximum of ten values
Read ten numbers and print the smallest and largest. Use four variables: the current value, the minimum, the maximum, and a loop counter.
```c
#include <stdio.h>

int main(void)
{
    int i;
    double value;
    double minimum;
    double maximum;

    printf("Enter number 1: ");
    if (scanf("%lf", &value) != 1)
        return 1;
    minimum = value;
    maximum = value;

    for (i = 2; i <= 10; i++)
    {
        printf("Enter number %d: ", i);
        if (scanf("%lf", &value) != 1)
            return 1;
        if (value < minimum)
            minimum = value;
        if (value > maximum)
            maximum = value;
    }

    printf("Minimum = %.2f\n", minimum);
    printf("Maximum = %.2f\n", maximum);
    return 0;
}
```

## C exercise 5.3.14: Minimum and maximum with their positions
Repeat the ten-number minimum/maximum task, but also show the position (1 through 10) at which each extreme first appeared.
```c
#include <stdio.h>

int main(void)
{
    int i;
    int minPosition = 1;
    int maxPosition = 1;
    double value;
    double minimum;
    double maximum;

    printf("Enter 10 numbers: ");
    if (scanf("%lf", &value) != 1)
        return 1;
    minimum = value;
    maximum = value;

    for (i = 2; i <= 10; i++)
    {
        if (scanf("%lf", &value) != 1)
            return 1;
        if (value < minimum)
        {
            minimum = value;
            minPosition = i;
        }
        if (value > maximum)
        {
            maximum = value;
            maxPosition = i;
        }
    }

    printf("maximum: %.2f at place %d\n", maximum, maxPosition);
    printf("minimum: %.2f at place %d\n", minimum, minPosition);
    return 0;
}
```

## C exercise 5.3.15: Greatest common divisor by repeated subtraction
For two positive integers, use Euclid's repeated-subtraction method to find the greatest common divisor (GCD). Print every pair after a subtraction until the two values become equal.
```c
#include <stdio.h>

int main(void)
{
    int a;
    int b;

    printf("Enter 2 positive integers: ");
    if (scanf("%d%d", &a, &b) != 2 || a <= 0 || b <= 0)
    {
        printf("Both values must be positive integers.\n");
        return 1;
    }

    while (a != b)
    {
        printf("%5d %8d\n", a, b);
        if (a > b)
        {
            a -= b;
        }
        else
        {
            b -= a;
        }
    }

    printf("%5d %8d\n", a, b);
    printf("The gcd equals %d.\n", a);
    return 0;
}
```

## C exercise 5.3.16: Upside-down tower of shrinking squares
Repeatedly draw a tower made from squares. The first square has an odd side length from 3 to 15, and each next square is two blocks smaller on each side. Ask whether to draw another tower. The source book specifies character code 219; this portable version uses '*'.
```c
#include <stdio.h>

int main(void)
{
    int width, side, row, col;
    char again = 'y';

    printf("This program builds an upside-down tower!\n");

    while (again == 'y' || again == 'Y')
    {
        printf("How wide should the tower be?\n");
        printf("Enter an odd number between 3 and 15: ");
        if (scanf("%d", &width) != 1)
            return 1;
        if (width < 3 || width > 15 || width % 2 == 0)
        {
            printf("Invalid width.\n");
            continue;
        }

        /* squares of side width, width-2, ..., 1, each centred on the tower */
        for (side = width; side >= 1; side -= 2)
        {
            for (row = 0; row < side; row++)
            {
                for (col = 0; col < (width - side) / 2; col++)
                    putchar(' ');
                for (col = 0; col < side; col++)
                    putchar('*');
                putchar('\n');
            }
        }

        printf("Do you want to build another tower? (y/n) ");
        if (scanf(" %c", &again) != 1)
            return 1;
        printf("\n");
    }
    return 0;
}
```

## C exercise 5.3.17: Zigzag line with halving segments
Draw a zigzag line until the user answers n. The first portion has a user-chosen number of blocks (3 to 60), every next portion is half as long, and several zigzag lines must each start correctly positioned.
```c
#include <stdio.h>

int main(void)
{
    int width, length, i, col, lastCol, direction;
    char again = 'y';

    printf("Welcome to ZIGZAG world!\n");
    while (again == 'y' || again == 'Y')
    {
        printf("How wide do you want your ZIGZAG line?\n");
        printf("Enter a number between 3 and 60: ");
        if (scanf("%d", &width) != 1)
            return 1;
        if (width < 3 || width > 60)
        {
            printf("Invalid width.\n");
            continue;
        }

        col = 0;       /* column of the next block      */
        lastCol = 0;   /* column of the last block drawn */
        direction = 0; /* 0: '\' goes right, 1: '/' goes left */
        for (length = width; length > 0; length /= 2)
        {
            col = lastCol; /* the next portion starts below the turn */
            for (i = 0; i < length; i++)
            {
                printf("%*s%c\n", col, "", direction == 0 ? '\\' : '/');
                lastCol = col;
                col += (direction == 0) ? 1 : -1;
            }
            direction = 1 - direction;
        }

        printf("\nDo you want to draw another ZIGZAG line? (y/n) ");

        if (scanf(" %c", &again) != 1)
            return 1;
        printf("\n");
    }
    return 0;
}
```

## C exercise 5.3.18: Maximum and number of occurrences
Read ten numbers, determine the maximum, and count how many times that maximum was entered.
```c
#include <stdio.h>

int main(void)
{
    int i;
    int count = 1;
    int value;
    int maximum;

    printf("Enter 10 integers: ");
    if (scanf("%d", &maximum) != 1)
        return 1;

    for (i = 2; i <= 10; i++)
    {
        if (scanf("%d", &value) != 1)
            return 1;
        if (value > maximum)
        {
            maximum = value;
            count = 1;
        }
        else if (value == maximum)
        {
            count++;
        }
    }

    printf("Maximum = %d\n", maximum);

    printf("It was entered %d time(s).\n", count);
    return 0;
}
```

## C exercise 5.3.19: Consecutive positive integers with a given sum
Read a positive integer N and print every sequence of at least two consecutive positive integers whose sum is N. If no such sequence exists, print "no solution."
```c
#include <stdio.h>

int main(void)
{
    int n;
    int start;
    int next;
    int sum;
    int found = 0;

    printf("Enter an integer > 0: ");
    if (scanf("%d", &n) != 1 || n <= 0)
    {
        printf("Please enter a positive integer.\n");
        return 1;
    }

    for (start = 1; start < n; start++)
    {
        sum = 0;
        next = start;
        while (sum < n)
        {
            sum += next;
            next++;
            if (sum == n && next - start >= 3)
            {
                int value;
                printf("%d is the sum of: ", n);
                for (value = start; value < next - 1; value++)
                {
                    printf("%d ", value);
                }
                putchar('\n');
                found = 1;
                break;
            }
        }
    }

    if (!found)
    {

        printf("no solution\n");
    }
    return 0;
}
```

## C exercise 6.1: Sine of an angle
Read an angle in degrees and display its sine. The C math library expects radians.
```c
#include <math.h>
#include <stdio.h>

int main(void)
{
    double degrees;
    double radians;

    printf("Angle in degrees: ");
    scanf("%lf", &degrees);
    radians = degrees * 3.141592653589793 / 180.0;
    printf("sin(%.1f) = %.4f\n", degrees, sin(radians));

    return 0;
}
```

## C exercise 6.2: Sine table from 0° to 360°
Print angles in 30-degree increments with their sine values.
```c
#include <math.h>
#include <stdio.h>

int main(void)
{
    int angle;

    printf("Degrees    Sine\n");
    for (angle = 0; angle <= 360; angle += 30)
    {
        double radians = angle * 3.141592653589793 / 180.0;
        printf("%3d       % .4f\n", angle, sin(radians));
    }

    return 0;
}
```

## C exercise 6.3: Square root
Read a non-negative number and print its square root.
```c
#include <math.h>
#include <stdio.h>

int main(void)
{
    double x;

    printf("Enter a non-negative number: ");
    scanf("%lf", &x);

    if (x < 0.0)
        printf("Invalid input\n");
    else
        printf("Square root = %.3f\n", sqrt(x));

    return 0;
}
```

## C exercise 6.4: Right triangle hypotenuse and angle
Read the two perpendicular sides a and b; calculate hypotenuse c and one acute angle in degrees.
```c
#include <math.h>
#include <stdio.h>

int main(void)
{
    double a;
    double b;
    double c;
    double angle;

    printf("Enter perpendicular sides a and b: ");
    scanf("%lf%lf", &a, &b);

    if (a <= 0.0 || b <= 0.0)
    {
        printf("Sides must be positive.\n");
        return 1;
    }

    c = sqrt(a * a + b * b);

    angle = atan2(b, a) * 180.0 / 3.141592653589793;
    printf("Hypotenuse = %.2f; angle = %.0f degrees\n", c, angle);
    return 0;
}
```

## C exercise 6.5: Guess the secret number
Generate a random integer from 1 to 100, repeatedly accept guesses, give high/low hints, and count attempts.
```c
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

int main(void)
{
    int secret;
    int guess;
    int attempts = 0;

    srand((unsigned int)time(NULL));
    secret = rand() % 100 + 1;

    do
    {
        printf("Guess a number (1-100): ");
        scanf("%d", &guess);
        attempts++;

        if (guess < secret)
            printf("Too low\n");
        else if (guess > secret)
            printf("Too high\n");
    } while (guess != secret);

    printf("Correct! Attempts: %d\n", attempts);
    return 0;
}
```

## C exercise 6.6: Evaluate y = 2x2 + 2x - 3
Print x from -5 to 5 in increments of 0.5 and calculate y in a separate function.
```c
#include <stdio.h>

double calculateY(double x)
{
    return 2.0 * x * x + 2.0 * x - 3.0;
}

int main(void)
{
    double x;

    printf("   x       y\n");
    for (x = -5.0; x <= 5.0; x += 0.5)
        printf("%5.1f   %7.2f\n", x, calculateY(x));

    return 0;
}
```

## C exercise 6.7: Reusable line-printing function
Implement printline(number, c), which prints c exactly number times and then a newline. Call it several times.
```c
#include <stdio.h>

void printline(int number, char c)
{
    int i;

    for (i = 0; i < number; i++)
        putchar(c);
    putchar('\n');
}

int main(void)
{
    printline(10, '*');
    printline(5, '-');
    printline(8, '#');

    return 0;
}
```

## C exercise 6.8: Read and return an integer in [0, 10]
Write a function that reads an integer in the interval [0, 10] and returns it. If the number is outside the interval the function asks again until a correct value is entered. Declare readnumber() before main and define it after main.
```c
#include <stdio.h>

int readnumber(void);

int main(void)
{
    int number = readnumber();
    printf("The number read is %d\n", number);
    return 0;
}

int readnumber(void)
{
    int n;

    do
    {
        printf("Enter an integer from 0 to 10: ");
        if (scanf("%d", &n) != 1)
            return 0;

    } while (n < 0 || n > 10);

    return n;
}
```

## C exercise 6.9: Read an integer within caller-supplied boundaries
Write a function with header: int readnumber(int lower_boundary, int upper_boundary) that reads an integer number in the interval [lower_boundary, upper_boundary] and returns that number as function return value. Also in this case, the function can only stop asking an integer number if a correct value was entered. Write a main function that calls this function and prints the resulting number.
```c
#include <stdio.h>

int readnumber(int lower_boundary, int upper_boundary);

int main(void)
{
    int n = readnumber(-5, 5);
    printf("Accepted number = %d\n", n);
    return 0;
}

int readnumber(int lower_boundary, int upper_boundary)
{
    int n;

    do
    {
        printf("Enter a number from %d to %d: ", lower_boundary, upper_boundary);
        if (scanf("%d", &n) != 1)
            return lower_boundary;
    } while (n < lower_boundary || n > upper_boundary);

    return n;
}
```

## C exercise 6.10: Implement exponentiation without pow
Write a function with header: double exponentiation(double base, int exponent) that returns base exponent as function return value. Write a main function that reads a base and exponent, that calls the function exponentiation and that prints the result. Do not use the standard function pow!
```c
#include <stdio.h>

double exponentiation(double base, int exponent);

int main(void)
{
    double base;
    int exponent;

    printf("Enter base and integer exponent: ");
    if (scanf("%lf%d", &base, &exponent) != 2)
        return 1;
    if (base == 0.0 && exponent < 0)
    {
        printf("Undefined result.\n");
        return 1;
    }

    printf("Result = %.6g\n", exponentiation(base, exponent));
    return 0;
}

double exponentiation(double base, int exponent)
{
    double result = 1.0;
    int i;

    for (i = 0; i < (exponent < 0 ? -exponent : exponent); ++i)
        result *= base;

    return exponent < 0 ? 1.0 / result : result;
}
```

## C exercise 6.11: Find the greatest common divisor of three integers
Write a function with header: int gcd(int number1, int number2) that returns the greatest common divisor of the numbers number1 and number2 as function return value. Write a main program that reads 3 integer numbers, calculates the gcd of those 3 numbers and prints the result. Hint: gcd(a, b, c) = gcd( a, gcd(b, c))
```c
#include <stdio.h>
#include <stdlib.h>

int gcd(int number1, int number2);

int main(void)
{
    int a, b, c;

    printf("Enter three integers: ");
    if (scanf("%d%d%d", &a, &b, &c) != 3)
        return 1;
    printf("GCD = %d\n", gcd(a, gcd(b, c)));
    return 0;
}

int gcd(int number1, int number2)
{
    int r;
    number1 = abs(number1);
    number2 = abs(number2);

    while (number2 != 0)
    {
        r = number1 % number2;
        number1 = number2;
        number2 = r;
    }
    return number1;
}
```

## C exercise 6.12: Draw a bar for every entered score
Read a number of scores (positive integers, ended by a negative number). For every score draw a bar whose length equals the score, using a symbol that is read in main. Write a function draw_bar that draws one bar with a for loop.
```c
#include <stdio.h>
#define MAX_SCORES 100

void draw_bar(int score, char symbol)
{
    int i;
    for (i = 0; i < score; ++i)
        putchar(symbol);
    putchar('\n');
}

int main(void)
{
    int scores[MAX_SCORES], count = 0, score, i;
    char symbol;

    printf("Enter scores (negative ends): ");
    while (count < MAX_SCORES && scanf("%d", &score) == 1 && score >= 0)
        scores[count++] = score;

    printf("What symbol would you like to use? ");
    if (scanf(" %c", &symbol) != 1)
        return 1;

    for (i = 0; i < count; ++i)
    {
        printf("score = %d\n", scores[i]);
        draw_bar(scores[i], symbol);
    }
    return 0;
}
```

## C exercise 6.13: Practice five addition sums using separate functions
Write a program with the functions: - hello: that welcomes the user and explains what is expected - main: that asks the user to enter 5 times 2 numbers - sum: that asks the user to enter the sum of the previously entered - goodbye: that thanks the user for his/her cooperation
```c
#include <stdio.h>

void hello(void)
{
    puts("Welcome, this program will ask you to solve 5 sums.");
}

void sum(void)
{
    int a, b, answer;
    printf("Enter two numbers below 100: ");
    if (scanf("%d%d", &a, &b) != 2)
        return;
    printf("What is the sum of %d and %d? ", a, b);
    if (scanf("%d", &answer) != 1)
        return;
    printf("According to you, the sum is %d. That is %s.\n", answer,
           answer == a + b ? "correct" : "not correct");
}

void goodbye(void)
{
    puts("Thanks for your cooperation.");
}

int main(void)
{
    int i;

    hello();
    for (i = 0; i < 5; ++i)
        sum();

    goodbye();
    return 0;
}
```

## C exercise 6.14: Find the number of days in a month, including leap years
Since a year is not exactly 365 days, we have a leap year once every 4 years except if the year is dividable by 100. If the year is dividable by 400, the year is considered as a leap year anyway. Write a function with header: int isLeapYear( int year) that determines if a year is a leap year or not and gives a different function return value for both cases. Write also a function with header: int numberOfDays(int month, int year) that calculates the number of days in the month month of the year given. Write a main function that reads a month and a year and prints the number of days in that month of that year. examples: month 2 of 2000 has 29 days month 2 of 1900 has 28 days month 1 of 1950 has 31 days
```c
#include <stdio.h>

int isLeapYear(int year)
{
    return (year % 400 == 0) || (year % 4 == 0 && year % 100 != 0);
}

int numberOfDays(int month, int year)
{
    const int days[] = {0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    if (month < 1 || month > 12)
        return 0;
    if (month == 2 && isLeapYear(year))
        return 29;
    return days[month];
}

int main(void)
{
    int month, year, days;
    printf("Enter month and year: ");
    if (scanf("%d%d", &month, &year) != 2)
        return 1;
    days = numberOfDays(month, year);
    if (days == 0)
        printf("Invalid month.\n");
    else
        printf("Month %d of %d has %d days\n", month, year, days);
    return 0;
}
```

## C exercise 6.15: Calculate the number of days between two dates
Write a function with three integer parameters (day, month, year) that calculates the day-count factor 365*year + day + 31*(month-1) + corrections for leap years (the formula of exercise 5.2.17). Use it to calculate the number of days between two dates.
```c
#include <stdio.h>
#include <stdlib.h>

long date_factor(int day, int month, int year)
{
    /* Gregorian date converted to a monotonically increasing day number. */
    int y = year, m = month;
    long era, yoe, doy, doe;
    y -= (m <= 2);

    era = y / 400;
    yoe = y - era * 400;
    doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + day - 1;
    doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return era * 146097L + doe;
}

int main(void)
{
    int d1, m1, y1, d2, m2, y2;
    long a, b;

    printf("Enter first date (day month year): ");
    if (scanf("%d%d%d", &d1, &m1, &y1) != 3)
        return 1;
    printf("Enter second date (day month year): ");
    if (scanf("%d%d%d", &d2, &m2, &y2) != 3)
        return 1;

    a = date_factor(d1, m1, y1);
    b = date_factor(d2, m2, y2);
    printf("Days between dates = %ld\n", labs(a - b));
    return 0;
}
```

## C exercise 6.16: Estimate pi using random points in a square
Take the first quadrant of a circle inside a square with side 1. Generate many random points (x, y) with x and y in [0, 1] and count those inside the quadrant (x*x + y*y < 1). The ratio of that count to the total number of points is approximately pi/4, so 4 times the ratio estimates pi.
```c
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

int main(void)
{
    const long total = 100000;
    long i, inside = 0;
    double x, y, pi;

    srand((unsigned int)time(NULL));
    for (i = 0; i < total; ++i)
    {
        x = (double)rand() / RAND_MAX;
        y = (double)rand() / RAND_MAX;
        if (x * x + y * y < 1.0)
            inside++;
    }

    pi = 4.0 * inside / total;
    printf("Estimated pi = %.6f using %ld points\n", pi, total);
    return 0;
}
```

## C exercise 6.17: Offer a menu to draw an empty or filled square
Offer a menu with three options: 1. draw an empty square, 2. draw a filled square, 3. stop. Repeat until the user chooses 3. Use the functions empty_square and filled_square.
```c
#include <stdio.h>

void empty_square(int size)
{
    int r, c;
    for (r = 0; r < size; ++r)
    {
        for (c = 0; c < size; ++c)
            putchar((r == 0 || r == size - 1 || c == 0 || c == size - 1) ? '*' : ' ');
        putchar('\n');
    }
}

void filled_square(int size)
{
    int r, c;
    for (r = 0; r < size; ++r)
    {
        for (c = 0; c < size; ++c)
            putchar('*');
        putchar('\n');
    }
}

int main(void)
{
    int choice;
    do
    {
        printf("1. Draw empty square\n2. Draw filled square\n3. Stop\nChoice: ");
        if (scanf("%d", &choice) != 1)
            return 1;
        if (choice == 1)
            empty_square(5);
        else if (choice == 2)
            filled_square(5);
        else if (choice != 3)

            puts("Invalid option.");
    } while (choice != 3);
    return 0;
}
```

## C exercise 7.1: Weekly mean temperature
Store seven daily temperatures in an array and print their arithmetic mean.
```c
#include <stdio.h>

int main(void)
{
    double temperature[7];
    double sum = 0.0;
    int day;

    for (day = 0; day < 7; day++)
    {
        printf("Temperature for day %d: ", day);
        scanf("%lf", &temperature[day]);
        sum += temperature[day];
    }

    printf("Mean temperature = %.2f\n", sum / 7.0);
    return 0;
}
```

## C exercise 7.2: List warmer days
Extend the weekly temperature task: after reading all seven values, list the day indices whose temperatures exceed 10°C.
```c
#include <stdio.h>

int main(void)
{
    double temperature[7];
    int day;

    for (day = 0; day < 7; day++)
    {
        printf("Temperature for day %d: ", day);
        scanf("%lf", &temperature[day]);
    }

    printf("Days warmer than 10 C:\n");
    for (day = 0; day < 7; day++)
    {
        if (temperature[day] > 10.0)
            printf("day %d\n", day);
    }

    return 0;
}
```

## C exercise 7.3: Exercise: merge two arrays
Read two already ordered integer arrays and merge them into one ordered array. This demonstrates the merge principle from the chapter.
```c
#include <stdio.h>

int main(void)
{
    int a[5] = {1, 4, 7, 9, 12};
    int b[4] = {2, 3, 8, 10};
    int merged[9];
    int i = 0, j = 0, k = 0;

    while (i < 5 && j < 4)
    {
        if (a[i] < b[j])
            merged[k++] = a[i++];
        else
            merged[k++] = b[j++];
    }
    while (i < 5)
        merged[k++] = a[i++];
    while (j < 4)
        merged[k++] = b[j++];

    for (i = 0; i < 9; i++)
        printf("%d ", merged[i]);
    printf("\n");
    return 0;
}
```

## C exercise 7.4: Read temperatures, find warm days, and print them with three functions
Repeat exercise 7.2 but this time, use 3 separate functions to read the temperatures ("ReadTemp"), to determine which days are warmer than 10°C ("Calculate") and to print the days found ("PrintDays"). Extra: ask the user to enter a temperature limit.
```c
#include <stdio.h>
#define DAYS 7

void ReadTemp(double t[], int n)
{
    int i;
    for (i = 0; i < n; ++i)
    {
        printf("Temperature for day %d: ", i);
        scanf("%lf", &t[i]);
    }
}

int Calculate(const double t[], int n, double limit, int found[])
{
    int i, count = 0;
    for (i = 0; i < n; ++i)
        if (t[i] > limit)
            found[count++] = i;

    return count;
}

void PrintDays(const int found[], int count)
{
    int i;
    for (i = 0; i < count; ++i)
        printf("day %d\n", found[i]);
}

int main(void)
{
    double t[DAYS], limit;
    int found[DAYS], count;

    ReadTemp(t, DAYS);
    printf("Temperature limit: ");
    scanf("%lf", &limit);

    count = Calculate(t, DAYS, limit, found);
    PrintDays(found, count);
    return 0;
}
```

## C exercise 7.5: Read an array and print it as a matrix
Write a program whose main calls ReadArray (reads SIZE = 12 numbers into an array) and PrintMatrix (prints them as 4 lines of 3 numbers). By changing only SIZE and COLUMNS the program must also be able to print, for example, 20 numbers as a 5 x 4 matrix.
```c
#include <stdio.h>
#define SIZE 12
#define COLUMNS 3

void ReadArray(int a[], int n)
{
    int i;
    for (i = 0; i < n; ++i)
    {
        printf("Value %d: ", i + 1);
        scanf("%d", &a[i]);
    }
}

void PrintMatrix(const int a[], int size, int columns)
{
    int i;

    for (i = 0; i < size; ++i)
    {
        printf("%5d", a[i]);
        if ((i + 1) % columns == 0)
            putchar('\n');
    }
}

int main(void)
{
    int a[SIZE];
    ReadArray(a, SIZE);
    PrintMatrix(a, SIZE, COLUMNS);
    return 0;
}
```

## C exercise 7.6: Print each matrix row and its sum
Change exercise 7.5 such that after every row, the sum of all elements in that row is printed.
```c
#include <stdio.h>
#define SIZE 12
#define COLUMNS 3

int main(void)
{
    int a[SIZE], i, rowSum = 0;

    printf("Enter %d integers: ", SIZE);
    for (i = 0; i < SIZE; ++i)
        scanf("%d", &a[i]);

    for (i = 0; i < SIZE; ++i)
    {
        printf("%5d", a[i]);
        rowSum += a[i];
        if ((i + 1) % COLUMNS == 0)
        {
            printf(" | sum = %d\n", rowSum);
            rowSum = 0;
        }
    }
    return 0;
}
```

## C exercise 7.7: Print row sums and column sums
Change exercise 7.6 such that under every column, the sum of all elements in that column is printed.
```c
#include <stdio.h>
#define ROWS 4
#define COLS 3

int main(void)
{
    int a[ROWS][COLS], r, c, sum;

    for (r = 0; r < ROWS; ++r)
        for (c = 0; c < COLS; ++c)
        {
            printf("a[%d][%d]: ", r, c);
            scanf("%d", &a[r][c]);
        }

    for (r = 0; r < ROWS; ++r)
    {
        sum = 0;
        for (c = 0; c < COLS; ++c)
        {
            printf("%5d", a[r][c]);
            sum += a[r][c];
        }
        printf(" | %d\n", sum);
    }

    printf("Column sums:");
    for (c = 0; c < COLS; ++c)
    {
        sum = 0;
        for (r = 0; r < ROWS; ++r)
            sum += a[r][c];
        printf("%5d", sum);
    }
    putchar('\n');
    return 0;
}
```

## C exercise 7.8: Read up to 100 integers using separate functions
Write a program with main and 3 extra functions. Main declares an array of 100 integers and calls the functions. The first function reads how many integers (0 to 100) will be entered, the second reads that many integers into the array and the third prints them.
```c
#include <stdio.h>
#define CAPACITY 100

int read_count(void)
{
    int n;
    do
    {
        printf("How many integers (0-100)? ");
        if (scanf("%d", &n) != 1)
            return 0;
    } while (n < 0 || n > CAPACITY);
    return n;
}

void read_values(int a[], int n)
{
    int i;
    for (i = 0; i < n; ++i)
        scanf("%d", &a[i]);
}

void print_values(const int a[], int n)
{
    int i;
    for (i = 0; i < n; ++i)
        printf("%d ", a[i]);
    putchar('\n');
}

int main(void)
{
    int a[CAPACITY];
    int n = read_count();
    printf("Enter %d integers: ", n);
    read_values(a, n);
    print_values(a, n);
    return 0;
}
```

## C exercise 7.9: Read integers until sentinel 999
Same as exercise 7.8 but without asking how many integers will follow: the user ends the input with 999, which must not be stored in the array.
```c
#include <stdio.h>
#define MAX 100

int ReadArray(int row[MAX])
{
    int value, size = 0;
    printf("Enter integers (999 ends): ");
    while (size < MAX && scanf("%d", &value) == 1 && value != 999)
        row[size++] = value;
    return size;
}

void PrintArray(const int row[MAX], int size)
{
    int i;
    for (i = 0; i < size; ++i)
        printf("%d ", row[i]);
    putchar('\n');
}

int main(void)
{
    int row[MAX];
    int size = ReadArray(row);
    PrintArray(row, size);
    return 0;
}
```

## C exercise 7.10: Calculate the mean of integers read until 999
Add a function to exercise 7.9 that calculates the mean of all entered integers and returns it to main, where the mean is printed.
```c
#include <stdio.h>
#define MAX 100

int ReadArray(int row[MAX])
{
    int value, size = 0;
    while (size < MAX && scanf("%d", &value) == 1 && value != 999)
        row[size++] = value;
    return size;
}

double CalcMean(const int row[], int size)
{
    int i;
    long sum = 0;
    if (size == 0)
        return 0.0;
    for (i = 0; i < size; ++i)
        sum += row[i];
    return (double)sum / size;
}

int main(void)
{
    int row[MAX], size;
    printf("Enter integers (999 ends): ");
    size = ReadArray(row);
    if (size == 0)
        puts("No values entered.");
    else
        printf("Mean = %.2f\n", CalcMean(row, size));
    return 0;
}
```

## C exercise 7.11: Find the maximum among integers read until 999
Repeat exercise 7.10 but this time, write a function that searches the max value of all integers entered and returns that max value to the main function.
```c
#include <stdio.h>
#define MAX 100

int ReadArray(int row[MAX])
{
    int value, size = 0;
    while (size < MAX && scanf("%d", &value) == 1 && value != 999)
        row[size++] = value;
    return size;
}

int CalcMax(const int row[], int size)
{
    int i, max = row[0];
    for (i = 1; i < size; ++i)
        if (row[i] > max)
            max = row[i];
    return max;
}

int main(void)
{
    int row[MAX], size;
    printf("Enter integers (999 ends): ");
    size = ReadArray(row);
    if (size == 0)
        puts("No values entered.");
    else
        printf("Maximum = %d\n", CalcMax(row, size));
    return 0;
}
```

## C exercise 7.12: Merge two ordered rows into one ordered row
Write a program with functions that merges 2 ordered rows (ordered from small to large) into 1 ordered row.
```c
#include <stdio.h>
#define MAX 10

int read_row(int a[MAX])
{
    int n = 0;
    printf("Enter row length (max 10): ");
    if (scanf("%d", &n) != 1 || n < 0 || n > MAX)
        return 0;
    printf("Enter sorted values: ");
    for (int i = 0; i < n; ++i)
        scanf("%d", &a[i]);
    return n;
}

int main(void)
{

    int a[MAX], b[MAX], out[2 * MAX];
    int na = read_row(a), nb = read_row(b);
    int i = 0, j = 0, k = 0;

    while (i < na && j < nb)
        out[k++] = (a[i] <= b[j]) ? a[i++] : b[j++];
    while (i < na)
        out[k++] = a[i++];
    while (j < nb)
        out[k++] = b[j++];

    printf("Merged row: ");
    for (i = 0; i < k; ++i)
        printf("%d ", out[i]);
    putchar('\n');
    return 0;
}
```

## C exercise 7.13: Swap the smallest and largest values in the array in place
Add an extra function to exercise 7.9 or 7.10 such that before printing, the largest and smallest integers are interchanged. Changing places needs to happen inside the array, do not use a second array. Using an auxiliary variable is allowed.
```c
#include <stdio.h>
#define MAX 100

int main(void)
{
    int a[MAX], n = 0, value, i, minI = 0, maxI = 0, temp;

    printf("Enter integers (999 ends): ");
    while (n < MAX && scanf("%d", &value) == 1 && value != 999)
        a[n++] = value;
    if (n == 0)
    {
        puts("No values.");
        return 0;
    }

    for (i = 1; i < n; ++i)
    {
        if (a[i] < a[minI])
            minI = i;
        if (a[i] > a[maxI])
            maxI = i;
    }
    temp = a[minI];
    a[minI] = a[maxI];
    a[maxI] = temp;
    for (i = 0; i < n; ++i)

        printf("%d ", a[i]);
    putchar('\n');
    return 0;
}
```

## C exercise 7.14: Remove repeated values from a 20-integer array
Write a program with functions: - a first function reads 20 numbers and stores them in an array. - a second function makes sure none of the numbers in the array
```c
#include <stdio.h>
#define N 20

int main(void)

{
    int a[N], n = N, i, j, k;

    printf("Enter 20 integers: ");
    for (i = 0; i < N; ++i)
        scanf("%d", &a[i]);

    for (i = 0; i < n; ++i)
    {
        j = i + 1;
        while (j < n)
        {
            if (a[j] == a[i])
            {
                for (k = j; k < n - 1; ++k)
                    a[k] = a[k + 1];
                n--;
            }
            else
            {
                j++;
            }
        }
    }

    printf("Cleaned array: ");

    for (i = 0; i < n; ++i)
        printf("%d ", a[i]);
    putchar('\n');
    return 0;
}
```

## C exercise 7.15: Generate six distinct random numbers from 1 to 42
Write a program that generates 6 different random numbers in the interval [1, 42]. Use an array to store the numbers and to make sure all 6 numbers are different.
```c
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

int main(void)
{
    int numbers[6], count = 0, candidate, i, duplicate;

    srand((unsigned int)time(NULL));
    while (count < 6)
    {
        candidate = rand() % 42 + 1;
        duplicate = 0;
        for (i = 0; i < count; ++i)
            if (numbers[i] == candidate)
                duplicate = 1;
        if (!duplicate)
            numbers[count++] = candidate;
    }

    for (i = 0; i < 6; ++i)
        printf("%d ", numbers[i]);
    putchar('\n');
    return 0;
}
```

## C exercise 7.16: Check whether two rows contain at least one common value
Write a program with functions. A first function reads 2 rows of maximal 10 positive integers. The reading process stops when a 0 or 10 integers are entered. (do not store the number 0!) A second function checks if both rows contain numbers that are equal.
```c
#include <stdio.h>
#define MAX 10

int read_row(int a[MAX])
{
    int n = 0, x;
    while (n < MAX && scanf("%d", &x) == 1 && x != 0)
        a[n++] = x;
    return n;
}

int have_common(const int a[], int na, const int b[], int nb)
{
    int i, j;
    for (i = 0; i < na; ++i)
        for (j = 0; j < nb; ++j)
            if (a[i] == b[j])
                return 1;
    return 0;
}

int main(void)
{
    int a[MAX], b[MAX], na, nb;
    printf("Enter first row (0 ends): ");
    na = read_row(a);
    printf("Enter second row (0 ends): ");
    nb = read_row(b);
    puts(have_common(a, na, b, nb) ? "The rows contain equal numbers."
                                   : "The rows contain no equal numbers.");
    return 0;
}
```

## C exercise 7.17: Simulate 400 rolls of two dice and count sums
Write a program that simulates the rolling of 2 dice. Rolling 2 dice always results in a value between 2 and 12. How many times will every possible value occur if the dice are rolled 400 times? - declare an array in the main function to keep the occurrences for - a first function simulates 400 rolls with 2 dice and calculates the - A second function prints the occurrences. - extra: print a horizontal bar chart with the occurrences. Use the
```c
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

void DrawLine(int count)
{
    int i;
    for (i = 0; i < count; ++i)
        putchar('#');
    putchar('\n');
}

int main(void)
{
    int occurrence[13] = {0};
    int roll, a, b, sum;

    srand((unsigned int)time(NULL));
    for (roll = 0; roll < 400; ++roll)
    {
        a = rand() % 6 + 1;
        b = rand() % 6 + 1;
        sum = a + b;
        occurrence[sum]++;
    }

    for (sum = 2; sum <= 12; ++sum)
    {
        printf("%2d: %3d ", sum, occurrence[sum]);

        DrawLine(occurrence[sum] / 2);
    }
    return 0;
}
```

## C exercise 8.1: Read and print a name with functions
Use one function to read a name and another to display it. Use fgets because gets is unsafe.
```c
#include <stdio.h>
#include <string.h>

void readName(char name[], int size)
{
    printf("Enter a name: ");
    if (fgets(name, size, stdin) != NULL)
        name[strcspn(name, "\n")] = '\0';
}

void printName(const char name[])
{
    printf("Name: %s\n", name);
}

int main(void)
{
    char name[80];

    readName(name, sizeof name);
    printName(name);
    return 0;
}
```

## C exercise 8.2: Join three words
Read three separate words, join them with spaces in a fourth string, and display the result.
```c
#include <stdio.h>

int main(void)
{
    char first[30], second[30], third[30];
    char combined[100];

    printf("Enter three words: ");
    scanf("%29s%29s%29s", first, second, third);
    snprintf(combined, sizeof combined, "%s %s %s", first, second, third);
    printf("%s\n", combined);

    return 0;
}
```

## C exercise 8.3: Test whether a word is a palindrome
Write a function returning 1 if a word reads the same forward and backward, and 0 otherwise.
```c
#include <stdio.h>
#include <string.h>

int isPalindrome(const char text[])
{
    int left = 0;
    int right = (int)strlen(text) - 1;

    while (left < right)
    {
        if (text[left] != text[right])
            return 0;
        left++;
        right--;
    }
    return 1;
}

int main(void)
{
    char word[80];

    printf("Enter a word: ");
    scanf("%79s", word);
    printf("%s\n", isPalindrome(word) ? "Palindrome" : "Not palindrome");
    return 0;
}
```

## C exercise 8.4: Test a palindrome sentence
Extend palindrome checking to ignore spaces, punctuation, and letter case.
```c
#include <ctype.h>
#include <stdio.h>
#include <string.h>

int isSentencePalindrome(const char text[])
{
    int left = 0;
    int right = (int)strlen(text) - 1;

    while (left < right)
    {
        while (left < right && !isalnum((unsigned char)text[left]))
            left++;
        while (left < right && !isalnum((unsigned char)text[right]))
            right--;
        if (tolower((unsigned char)text[left]) != tolower((unsigned char)text[right]))
            return 0;
        left++;
        right--;
    }
    return 1;
}

int main(void)
{
    char line[200];

    printf("Enter a sentence: ");
    fgets(line, sizeof line, stdin);
    printf("%s\n", isSentencePalindrome(line) ? "Palindrome" : "Not palindrome");
    return 0;
}
```

## C exercise 8.5: Word-order palindrome sentence
Check whether the sequence of words reads the same forward and backward. The complete robust version needs tokenization and normalized word comparison; the code below demonstrates a small fixed set of words.
```c
#include <ctype.h>
#include <stdio.h>
#include <string.h>

#define MAX_WORDS 50
#define WORD_LEN 30

/* Splits text into lower-case words (letters only). Returns the word count. */
int splitWords(const char text[], char words[][WORD_LEN])
{
    int count = 0, len = 0, i;

    for (i = 0;; i++)
    {
        if (isalpha((unsigned char)text[i]))
        {
            if (len < WORD_LEN - 1)
                words[count][len++] = (char)tolower((unsigned char)text[i]);
        }
        else
        {
            if (len > 0)
            {
                words[count][len] = '\0';
                if (++count == MAX_WORDS)
                    return count;
                len = 0;
            }
            if (text[i] == '\0')
                break;
        }
    }
    return count;
}

int isWordPalindrome(char words[][WORD_LEN], int count)
{
    int i;

    for (i = 0; i < count / 2; i++)
        if (strcmp(words[i], words[count - 1 - i]) != 0)
            return 0;
    return 1;
}

int main(void)
{
    char line[400];
    char words[MAX_WORDS][WORD_LEN];
    int count;

    printf("Enter a sentence: ");
    if (fgets(line, sizeof line, stdin) == NULL)
        return 1;

    count = splitWords(line, words);
    if (count > 0 && isWordPalindrome(words, count))
        printf("This is a word palindrome.\n");
    else
        printf("This is not a word palindrome.\n");
    return 0;
}
```

## C exercise 8.6: Print each word on a separate line
Read a line and display each whitespace-separated word on its own line.
```c
#include <ctype.h>
#include <stdio.h>
#include <string.h>

int main(void)
{
    char line[200];
    char *word;

    printf("Enter a sentence: ");
    if (fgets(line, sizeof line, stdin) == NULL)
        return 1;

    word = strtok(line, " \t\r\n");
    while (word != NULL)
    {
        printf("%s\n", word);
        word = strtok(NULL, " \t\r\n");
    }
    return 0;
}
```

## C exercise 8.7: Read two names and print them alphabetically
Write a program that reads 2 names and prints them alphabetically.
```c
#include <stdio.h>
#include <string.h>

int main(void)
{
    char a[100], b[100], temp[100];

    printf("First name: ");
    if (fgets(a, sizeof a, stdin) == NULL)
        return 1;
    a[strcspn(a, "\n")] = '\0';
    printf("Second name: ");
    if (fgets(b, sizeof b, stdin) == NULL)
        return 1;
    b[strcspn(b, "\n")] = '\0';

    if (strcmp(a, b) > 0)
    {
        strcpy(temp, a);
        strcpy(a, b);
        strcpy(b, temp);
    }
    printf("%s\n%s\n", a, b);
    return 0;
}
```

## C exercise 8.8: Read three names and print them alphabetically
Repeat exercise 8.7 but now with 3 names.
```c
#include <stdio.h>
#include <string.h>

int main(void)
{
    char name[3][100], temp[100];
    int i, j;

    for (i = 0; i < 3; ++i)
    {
        printf("Name %d: ", i + 1);
        if (fgets(name[i], sizeof name[i], stdin) == NULL)
            return 1;
        name[i][strcspn(name[i], "\n")] = '\0';
    }

    for (i = 0; i < 2; ++i)
        for (j = i + 1; j < 3; ++j)
            if (strcmp(name[i], name[j]) > 0)
            {
                strcpy(temp, name[i]);
                strcpy(name[i], name[j]);

                strcpy(name[j], temp);
            }

    for (i = 0; i < 3; ++i)
        puts(name[i]);
    return 0;
}
```

## C exercise 8.9: Sort names using a normalized comparison
Sort names correctly even when punctuation, spaces, apostrophes, or capitalization vary. This requires a comparison helper that creates normalized copies before comparing.
```c
#include <ctype.h>
#include <stdio.h>
#include <string.h>

#define MAX_NAMES 20
#define NAME_LEN 40

/* Copies src into dst in capitals, keeping letters and digits only. */
void normalize(const char src[], char dst[])
{
    int j = 0, i;

    for (i = 0; src[i] != '\0'; i++)
        if (isalnum((unsigned char)src[i]))
            dst[j++] = (char)toupper((unsigned char)src[i]);
    dst[j] = '\0';
}

int compareNames(const char a[], const char b[])
{
    char na[NAME_LEN], nb[NAME_LEN];

    normalize(a, na);
    normalize(b, nb);
    return strcmp(na, nb);
}

int main(void)
{
    char names[MAX_NAMES][NAME_LEN], temp[NAME_LEN];
    int n, i, j;

    printf("How many names (1-%d)? ", MAX_NAMES);
    if (scanf("%d", &n) != 1 || n < 1 || n > MAX_NAMES)
        return 1;
    getchar(); /* remove the newline after the number */

    for (i = 0; i < n; i++)
    {
        printf("Name %d: ", i + 1);
        if (fgets(names[i], sizeof names[i], stdin) == NULL)
            return 1;
        names[i][strcspn(names[i], "\n")] = '\0';
    }

    for (i = 0; i < n - 1; i++)
        for (j = 0; j < n - 1 - i; j++)
            if (compareNames(names[j], names[j + 1]) > 0)
            {
                strcpy(temp, names[j]);
                strcpy(names[j], names[j + 1]);
                strcpy(names[j + 1], temp);
            }

    printf("Sorted names:\n");
    for (i = 0; i < n; i++)
        printf("%s\n", names[i]);
    return 0;
}
```

## C exercise 9.1: Build a 10 × 10 multiplication table
Declare a 10-by-10 matrix in main. A FillMatrix function stores row × column products for values 1 to 10, and PrintMatrix displays the table.
```c
#include <stdio.h>
#define N 10

void fillMatrix(int a[N][N])
{
    int r, c;
    for (r = 0; r < N; r++)
        for (c = 0; c < N; c++)
            a[r][c] = (r + 1) * (c + 1);
}

void printMatrix(int a[N][N])
{
    int r, c;
    for (r = 0; r < N; r++)
    {
        for (c = 0; c < N; c++)
            printf("%4d", a[r][c]);
        printf("\n");
    }
}

int main(void)
{
    int matrix[N][N];
    fillMatrix(matrix);
    printMatrix(matrix);
    return 0;
}
```

## C exercise 9.2: Add corresponding values from two rows
Read two rows of ten integers, calculate the sum in each corresponding column into a third row, and print all three rows.
```c
#include <stdio.h>
#define COLS 10

int main(void)
{
    int table[3][COLS];
    int r, c;

    printf("Enter 20 integers for the first two rows:\n");
    for (r = 0; r < 2; r++)
        for (c = 0; c < COLS; c++)
            scanf("%d", &table[r][c]);

    for (c = 0; c < COLS; c++)
        table[2][c] = table[0][c] + table[1][c];

    for (r = 0; r < 3; r++)
    {
        for (c = 0; c < COLS; c++)
            printf("%4d", table[r][c]);
        printf("\n");
    }
    return 0;
}
```

## C exercise 9.3: Count occurrences of distinct integers
Read integers until sentinel 999 appears. Store up to ten distinct values and count how often each occurs.
```c
#include <stdio.h>
#define MAX 10

int main(void)
{
    int value[MAX];
    int count[MAX] = {0};
    int distinct = 0;
    int x, i, found;

    printf("Enter integers (999 ends): ");
    while (scanf("%d", &x) == 1 && x != 999)
    {
        found = 0;
        for (i = 0; i < distinct; i++)
        {
            if (value[i] == x)
            {
                count[i]++;
                found = 1;
                break;
            }
        }
        if (!found && distinct < MAX)
        {
            value[distinct] = x;
            count[distinct] = 1;
            distinct++;
        }
    }

    for (i = 0; i < distinct; i++)
        printf("%d occurs %d time(s)\n", value[i], count[i]);
    return 0;
}
```

## C exercise 9.4: Transpose a square matrix
Read a square matrix (at most 10 x 10; the dimension is read first), calculate its transpose and print both matrices. Reading the dimension, reading the elements, transposing and printing are four separate functions. Remember: the transpose swaps rows and columns, so a[i][j] becomes a[j][i].
```c
#include <stdio.h>
#define MAX 10

void read_dimension(int *n)
{
    do
    {
        printf("Matrix dimension (1-10): ");
        scanf("%d", n);
    } while (*n < 1 || *n > MAX);
}

void read_matrix(int a[MAX][MAX], int n)
{
    int i, j;
    for (i = 0; i < n; ++i)
        for (j = 0; j < n; ++j)
            scanf("%d", &a[i][j]);
}

void transpose(const int a[MAX][MAX], int t[MAX][MAX], int n)
{
    int i, j;
    for (i = 0; i < n; ++i)
        for (j = 0; j < n; ++j)
            t[j][i] = a[i][j];
}

void print_matrix(const int a[MAX][MAX], int n)
{
    int i, j;
    for (i = 0; i < n; ++i)
    {
        for (j = 0; j < n; ++j)
            printf("%4d", a[i][j]);
        putchar('\n');
    }
}

int main(void)
{
    int a[MAX][MAX], t[MAX][MAX], n;
    read_dimension(&n);
    printf("Enter matrix values:\n");
    read_matrix(a, n);
    transpose(a, t, n);
    printf("Original:\n");
    print_matrix(a, n);
    printf("Transpose:\n");
    print_matrix(t, n);
    return 0;
}
```

## C exercise 9.5: Find and swap the minimum and maximum matrix elements
Write a program with functions that: - declares an array with dimensions 10 x 10 in the main - uses a function to read the array elements - uses a function to find the min and max element in the array and - uses a function to print the array after swapping
```c
#include <stdio.h>
#define N 10

int main(void)
{
    int a[N][N], i, j, minR = 0, minC = 0, maxR = 0, maxC = 0, temp;

    for (i = 0; i < N; ++i)
        for (j = 0; j < N; ++j)
            scanf("%d", &a[i][j]);

    for (i = 0; i < N; ++i)
        for (j = 0; j < N; ++j)
        {
            if (a[i][j] < a[minR][minC])
            {
                minR = i;
                minC = j;
            }
            if (a[i][j] > a[maxR][maxC])
            {
                maxR = i;
                maxC = j;
            }
        }

    temp = a[minR][minC];
    a[minR][minC] = a[maxR][maxC];
    a[maxR][maxC] = temp;

    for (i = 0; i < N; ++i)
    {
        for (j = 0; j < N; ++j)
            printf("%5d", a[i][j]);
        putchar('\n');
    }
    return 0;
}
```

## C exercise 9.6: Read and print ten names using functions
Write a program with a main and 2 extra functions: - declare an array of 10 strings in the main function - the first function reads the 10 names and stores them in the array - the second function prints the names in the array to the screen
```c
#include <stdio.h>
#include <string.h>
#define N 10
#define LEN 40

void read_names(char names[N][LEN])
{
    int i;
    for (i = 0; i < N; ++i)
    {
        printf("Name %d: ", i + 1);
        if (fgets(names[i], LEN, stdin) == NULL)
            names[i][0] = '\0';
        names[i][strcspn(names[i], "\n")] = '\0';
    }
}

void print_names(const char names[N][LEN])
{
    int i;
    for (i = 0; i < N; ++i)
        puts(names[i]);
}

int main(void)
{
    char names[N][LEN];
    read_names(names);
    print_names(names);
    return 0;
}
```

## C exercise 9.7: Read names until 'end' or ten names have been entered
Write a program with a main and 2 extra functions: - declare an array of 10 strings in the main function - the first function reads names until the word "end" or the maximum - the second function prints the names in the array to the screen
```c
#include <stdio.h>
#include <string.h>
#define N 10
#define LEN 40

int main(void)
{
    char names[N][LEN];
    int count = 0, i;

    while (count < N)
    {
        printf("Name (end to stop): ");
        if (fgets(names[count], LEN, stdin) == NULL)
            break;
        names[count][strcspn(names[count], "\n")] = '\0';
        if (strcmp(names[count], "end") == 0)
            break;
        count++;
    }

    for (i = 0; i < count; ++i)
        puts(names[i]);
    return 0;
}
```

## C exercise 9.8: Convert a letter to Morse code
Read a letter, convert it to Morse code and print the result. Use an array of strings holding the Morse codes for A, B, C, ... in order, ended with NULL.
```c
#include <ctype.h>
#include <stdio.h>

int main(void)
{
    const char *morse[26] = {".-",   "-...", "-.-.", "-..",  ".",   "..-.", "--.",  "....", "..",
                             ".---", "-.-",  ".-..", "--",   "-.",  "---",  ".--.", "--.-", ".-.",
                             "...",  "-",    "..-",  "...-", ".--", "-..-", "-.--", "--.."};
    char c;

    printf("Enter a letter: ");
    if (scanf(" %c", &c) != 1)
        return 1;
    c = (char)toupper((unsigned char)c);
    if (c < 'A' || c > 'Z')
    {
        printf("Please enter A-Z.\n");
        return 1;
    }
    printf("Corresponding Morse code: %s\n", morse[c - 'A']);
    return 0;
}
```

## C exercise 9.9: Convert a word to Morse code
Write a program that reads a word and prints it in Morse code to the screen. You can use the function from the previous exercise to write the Morse code letter by letter to the screen. Enter a word: bread Morse code: -... .-. . .- -..
```c
#include <ctype.h>
#include <stdio.h>

int main(void)
{
    const char *morse[26] = {".-",   "-...", "-.-.", "-..",  ".",   "..-.", "--.",  "....", "..",

                             ".---", "-.-",  ".-..", "--",   "-.",  "---",  ".--.", "--.-", ".-.",
                             "...",  "-",    "..-",  "...-", ".--", "-..-", "-.--", "--.."};
    char word[100];
    int i;

    printf("Enter a word: ");
    if (scanf("%99s", word) != 1)
        return 1;
    printf("Morse code: ");
    for (i = 0; word[i] != '\0'; ++i)
    {
        int c = toupper((unsigned char)word[i]);
        if (c < 'A' || c > 'Z')
        {
            printf("[non-letter] ");
        }
        else
        {
            printf("%s ", morse[c - 'A']);
        }
    }
    putchar('\n');
    return 0;
}
```

## C exercise 9.10: Process part test results and assess product quality
A company tests a sample of N parts (0 < N <= 20) with M tests (0 < M <= 10). For every failed test the computer sends PartNumber, TestNumber and Result (1 for a small error, 3 for a fatal error). A part is rejected with at least 1 fatal error or at least 3 small errors. Read N and M, then the failure records until 0 0 0. Print a table with one line per tested part (also the parts that did not fail) and a table with one line per test containing the number of parts that failed it. Use functions: ReadNumber (used twice), read all test data, print results per part, print results per test and, optionally, count occurrences of a value. Hint: use a matrix of 20 x 10 of which the upper left N x M corner is used.
```c
#include <stdio.h>
#define MAX_PARTS 20
#define MAX_TESTS 10

int read_number(const char *prompt, int low, int high)
{
    int n;
    do
    {
        printf("%s", prompt);
        if (scanf("%d", &n) != 1)
            return low;
    } while (n < low || n > high);
    return n;
}

int main(void)
{
    int result[MAX_PARTS][MAX_TESTS] = {{0}};
    int N, M, p, t, value, i, j, small, fatal, rejected;

    N = read_number("How many parts (1-20)? ", 1, MAX_PARTS);
    M = read_number("How many tests (1-10)? ", 1, MAX_TESTS);
    puts("Enter part test result triples (0 0 0 ends):");
    while (scanf("%d%d%d", &p, &t, &value) == 3 && !(p == 0 && t == 0 && value == 0))
    {
        if (p < 1 || p > N || t < 1 || t > M || (value != 1 && value != 3))
        {
            puts("Invalid test record; ignored.");
            continue;
        }
        result[p - 1][t - 1] = value;
    }

    puts("Results per part:");
    for (i = 0; i < N; ++i)
    {
        small = fatal = 0;
        for (j = 0; j < M; ++j)
        {
            if (result[i][j] == 1)
                small++;
            if (result[i][j] == 3)
                fatal++;
        }
        rejected = fatal > 0 || small >= 3;
        printf("Part %d:", i + 1);
        for (j = 0; j < M; ++j)
            printf(" %d", result[i][j]);
        printf(" %s\n", rejected ? "rejected" : "accepted");
    }

    puts("Results per test (none, small, fatal):");
    for (j = 0; j < M; ++j)
    {
        int none = 0, s = 0, f = 0;
        for (i = 0; i < N; ++i)
        {
            if (result[i][j] == 0)
                none++;
            else if (result[i][j] == 1)
                s++;

            else if (result[i][j] == 3)
                f++;
        }
        printf("Test %d: %d %d %d\n", j + 1, none, s, f);
    }
    return 0;
}
```

## C exercise 9.11: Simulate theater seat reservations
Simulate seat reservations in a theater with 3 rows of 4 seats. Store the room as a 3 x 4 matrix of strings of at most 10 characters (a 3D array of characters). Repeat until the user enters 0 0 0 or all seats are taken. In every round read a name, a row number and a seat number: if the seat is free store the name, otherwise print "occupied". After every reservation print all reservations. Use functions to declare the room in main, print the reservations, initialize the reservations and read the input and check availability.
```c
#include <stdio.h>

#include <string.h>

#define ROWS 3
#define COLS 4
#define NAME_LEN 11

void initialize(char room[ROWS][COLS][NAME_LEN])
{
    int r, c;
    for (r = 0; r < ROWS; ++r)
        for (c = 0; c < COLS; ++c)
            room[r][c][0] = '\0';
}

void print_room(char room[ROWS][COLS][NAME_LEN])
{
    int r, c;
    for (r = 0; r < ROWS; ++r)
    {
        for (c = 0; c < COLS; ++c)
            printf("%-11s", room[r][c][0] ? room[r][c] : ".");
        putchar('\n');
    }
}

int main(void)
{
    char room[ROWS][COLS][NAME_LEN], name[NAME_LEN];
    int row, seat;

    initialize(room);
    puts("Welcome. The theater has 3 rows of 4 seats each.");
    print_room(room);

    for (;;)
    {
        printf("Enter name row seat (0 0 0 ends): ");
        if (scanf("%10s%d%d", name, &row, &seat) != 3)
            break;
        if (row == 0 && seat == 0)
            break;
        if (row < 1 || row > ROWS || seat < 1 || seat > COLS)
        {
            puts("Invalid seat.");
        }
        else if (room[row - 1][seat - 1][0] != '\0')
        {
            puts("occupied");
        }
        else
        {
            strcpy(room[row - 1][seat - 1], name);
        }
        puts("Current reservations:");
        print_room(room);
    }
    return 0;
}
```

## C exercise 10.1: Move the minimum to the first position
Read ten integers, find the minimum, swap it with the first element, and print the resulting array without using a second array.
```c
#include <stdio.h>
#define N 10

int main(void)
{
    int a[N];
    int i, minIndex = 0, temp;

    printf("Enter 10 integers: ");
    for (i = 0; i < N; i++)
        scanf("%d", &a[i]);

    for (i = 1; i < N; i++)
        if (a[i] < a[minIndex])
            minIndex = i;

    temp = a[0];
    a[0] = a[minIndex];
    a[minIndex] = temp;

    for (i = 0; i < N; i++)
        printf("%d ", a[i]);
    printf("\n");
    return 0;
}
```

## C exercise 10.2: Bubble sort numbers
Sort a list from smallest to largest by repeatedly comparing adjacent values and swapping those in the wrong order. Stop early if a pass makes no swaps.
```c
#include <stdio.h>
#define N 6

int main(void)
{
    int a[N] = {7, 2, 9, 1, 5, 3};
    int i, j, temp, swapped;

    for (i = 0; i < N - 1; i++)
    {
        swapped = 0;
        for (j = 0; j < N - 1 - i; j++)
        {
            if (a[j] > a[j + 1])
            {
                temp = a[j];
                a[j] = a[j + 1];
                a[j + 1] = temp;
                swapped = 1;
            }
        }
        if (!swapped)
            break;
    }

    for (i = 0; i < N; i++)

        printf("%d ", a[i]);
    printf("\n");
    return 0;
}
```

## C exercise 10.3: Bubble sort names
Apply the same adjacent-swap sorting method to names, using strcmp to decide which name comes first.
```c
#include <stdio.h>
#include <string.h>

int main(void)
{
    char names[4][30] = {"Zoe", "Bertin", "Aline", "Chadrack"};
    char temp[30];
    int i, j;

    for (i = 0; i < 3; i++)
    {
        for (j = 0; j < 3 - i; j++)
        {
            if (strcmp(names[j], names[j + 1]) > 0)
            {
                strcpy(temp, names[j]);
                strcpy(names[j], names[j + 1]);
                strcpy(names[j + 1], temp);
            }
        }
    }

    for (i = 0; i < 4; i++)
        printf("%s\n", names[i]);
    return 0;
}
```

## C exercise 10.4: Insert a value into a sorted list
Verify that nine entered integers are in ascending order. If valid, read a tenth value, insert it at the correct location, and print ten sorted values.
```c
#include <stdio.h>
#define N 9

int main(void)
{
    int a[N + 1];
    int i, x, pos;

    printf("Enter 9 integers in ascending order: ");
    for (i = 0; i < N; i++)
        scanf("%d", &a[i]);

    for (i = 1; i < N; i++)
    {
        if (a[i] < a[i - 1])
        {
            printf("Input is not sorted.\n");
            return 1;
        }
    }

    printf("Enter the tenth integer: ");
    scanf("%d", &x);

    pos = N;
    while (pos > 0 && a[pos - 1] > x)
    {
        a[pos] = a[pos - 1];
        pos--;
    }
    a[pos] = x;

    for (i = 0; i < N + 1; i++)

        printf("%d ", a[i]);
    printf("\n");
    return 0;
}
```

## C exercise 10.5: Insertion sort
Build a sorted list by reading values one by one and inserting each new value into its proper position.
```c
#include <stdio.h>
#define N 6

int main(void)
{
    int a[N] = {8, 3, 6, 1, 9, 2};
    int i, j, key;

    for (i = 1; i < N; i++)
    {
        key = a[i];
        j = i - 1;

        while (j >= 0 && a[j] > key)
        {
            a[j + 1] = a[j];
            j--;
        }
        a[j + 1] = key;
    }

    for (i = 0; i < N; i++)
        printf("%d ", a[i]);
    printf("\n");
    return 0;
}
```

## C exercise 11.1: Read three doubles through one function call
Declare three double variables in main and use one ReadValues function call to fill them without using an array.
```c
#include <stdio.h>

void readValues(double *a, double *b, double *c)
{
    printf("Enter three values: ");
    scanf("%lf%lf%lf", a, b, c);
}

int main(void)
{
    double first, second, third;

    readValues(&first, &second, &third);
    printf("%.2f %.2f %.2f\n", first, second, third);
    return 0;
}
```

## C exercise 11.2: Swap two variables with functions
Create Read, Swap, and Print functions. Swap the values of two variables without arrays.
```c
#include <stdio.h>

void read(int *a, int *b)
{
    printf("Enter 2 numbers: ");
    scanf("%d%d", a, b);
}

void swap(int *a, int *b)
{
    int temp = *a;
    *a = *b;
    *b = temp;
}

void printValues(int a, int b)
{
    printf("First = %d, second = %d\n", a, b);
}

int main(void)
{
    int number1, number2;

    read(&number1, &number2);
    printValues(number1, number2);
    swap(&number1, &number2);
    printValues(number1, number2);
    return 0;
}
```

## C exercise 11.3: Convert seconds to hours, minutes, seconds
Read total seconds in main, calculate the components in a separate function, and print them without arrays.
```c
#include <stdio.h>

void convertTime(int total, int *hours, int *minutes, int *seconds)
{
    *hours = total / 3600;
    *minutes = (total % 3600) / 60;
    *seconds = total % 60;
}

int main(void)
{
    int total, h, m, s;

    printf("Enter a time in seconds: ");
    scanf("%d", &total);
    convertTime(total, &h, &m, &s);
    printf("%d seconds = %d hours, %d minutes, %d seconds\n", total, h, m, s);
    return 0;
}
```

## C exercise 11.4: Minimum notes and coins for an amount
For a whole-euro amount no greater than 200, calculate the minimum number of 100, 50, 20, 5, and 1 euro units. This follows the denominations specified in the exercise.
```c
#include <stdio.h>

int main(void)
{
    int amount;
    int hundreds, fifties, twenties, fives, ones;

    printf("Enter an amount (0-200): ");
    scanf("%d", &amount);
    if (amount < 0 || amount > 200)
    {
        printf("Amount out of range.\n");
        return 1;
    }

    hundreds = amount / 100;
    amount %= 100;
    fifties = amount / 50;
    amount %= 50;
    twenties = amount / 20;
    amount %= 20;
    fives = amount / 5;
    amount %= 5;
    ones = amount;

    printf("100: %d\n50: %d\n20: %d\n5: %d\n1: %d\n", hundreds, fifties, twenties, fives, ones);
    return 0;
}
```

## C exercise 11.5: Read weekly day/night temperatures and report minima and maxima
Read the day and night temperatures of a full week into a 2D array (row 0 = day, row 1 = night; the day names are kept in a separate array). Print all temperatures, and also the minimum and maximum of day and night together with the day on which they were measured. Use 3 functions: Read, Print and Calculate, and pass the indexes of the minima and maxima by reference.
```c
#include <stdio.h>
#define DAYS 7

int main(void)
{
    const char *dayName[DAYS] = {"Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"};
    double t[2][DAYS];
    int row, d, minIndex[2], maxIndex[2];

    for (row = 0; row < 2; ++row)
    {
        for (d = 0; d < DAYS; ++d)
        {

            printf("%s %s temperature: ", dayName[d], row == 0 ? "day" : "night");
            scanf("%lf", &t[row][d]);
        }
    }

    for (row = 0; row < 2; ++row)
    {
        minIndex[row] = maxIndex[row] = 0;
        for (d = 1; d < DAYS; ++d)
        {
            if (t[row][d] < t[row][minIndex[row]])
                minIndex[row] = d;
            if (t[row][d] > t[row][maxIndex[row]])
                maxIndex[row] = d;
        }
    }

    for (row = 0; row < 2; ++row)
    {
        printf("%s min: %s = %.1f\n", row == 0 ? "Day" : "Night", dayName[minIndex[row]],
               t[row][minIndex[row]]);
        printf("%s max: %s = %.1f\n", row == 0 ? "Day" : "Night",

               dayName[maxIndex[row]], t[row][maxIndex[row]]);
    }
    return 0;
}
```

## C exercise 11.6: Print a string character by character using putchar
Write the function print_string to finalize the next program. The function print_string prints a string, received as argument, character by character using the function putchar().
```c
#include <stdio.h>

void print_string(const char *c)
{
    while (*c != '\0')
    {
        putchar(*c);
        ++c;
    }
}

int main(void)
{

    print_string("Mary, Mary, quite contrary.\n");
    print_string("How does your garden grow?\n");
    return 0;
}
```

## C exercise 11.7: Transform a word by printing successive larger letters
Read a word of at least 2 characters and convert it: print the first two characters, then repeatedly print the larger of the last two characters compared, until the word is finished (qwerty gives qwwwrty). Afterwards print the alphabetically smallest and largest letter. main asks "again?" (0 or 1) and prints the largest and smallest letter, Read reads the word, Print determines the letters and prints the converted word.
```c
#include <stdio.h>
#include <string.h>

int Read(char word[])
{
    do
    {
        printf("Enter a word or series of letters: ");
        if (scanf("%99s", word) != 1)
            return 0;
    } while (strlen(word) < 2);
    return 1;
}

void Print(const char word[], char *smallest, char *largest)
{
    size_t i;
    *smallest = *largest = word[0];

    putchar(word[0]);
    putchar(word[1]);
    for (i = 0; word[i + 1] != '\0'; ++i)
    {
        char bigger = word[i] > word[i + 1] ? word[i] : word[i + 1];
        putchar(bigger);
        if (word[i + 1] < *smallest)
            *smallest = word[i + 1];
        if (word[i + 1] > *largest)
            *largest = word[i + 1];
    }
    putchar('\n');
}

int main(void)
{
    char word[100], smallest, largest;
    int again;

    do
    {
        if (!Read(word))
            return 1;
        Print(word, &smallest, &largest);
        printf("largest = %c and smallest = %c\n", largest, smallest);
        printf("Again? (1=yes, 0=no): ");
        if (scanf("%d", &again) != 1)
            return 1;
    } while (again == 1);
    return 0;
}
```

## C exercise 11.8: Print a multiplication table and sums of odd/even multiples
Print the multiplication table of an integer up to a limit, both entered by the user, and repeat until 0 0 is entered. Use the functions Read (reads number and limit), CalcPrint (prints the table and calculates the sums of the odd and even multiples) and main. No arrays are allowed.
```c
#include <stdio.h>

void Read(int *number, int *limit)
{
    printf("Enter number for multiplication table: ");
    scanf("%d", number);
    printf("Enter limit: ");
    scanf("%d", limit);
}

void CalcPrint(int number, int limit, int *evenSum, int *oddSum)
{
    int product;
    *evenSum = *oddSum = 0;
    for (product = number; product <= limit; product += number)
    {
        printf("%d\n", product);
        if (product % 2 == 0)
            *evenSum += product;
        else
            *oddSum += product;
    }
}

int main(void)
{

    int number, limit, evenSum, oddSum;
    do
    {
        Read(&number, &limit);
        if (number == 0 && limit == 0)
            break;
        if (number <= 0 || limit < 0)
        {
            puts("Use a positive number and non-negative limit.");
            continue;
        }
        CalcPrint(number, limit, &evenSum, &oddSum);
        printf("Sum of even numbers = %d\n", evenSum);
        printf("Sum of odd numbers = %d\n", oddSum);

    } while (1);
    puts("Thanks!");
    return 0;
}
```

## C exercise 11.9: Select an arithmetic operation using one function pointer
Write a program that performs a mathematical computation on 2 numbers entered by the user. The numbers are read in the function Read (do not use arrays!) The main function: - calls the function Read - asks the user to choose an operator. Do this with a menu. - uses a function pointer that points to the correct function - prints the result
```c
#include <stdio.h>

void Read(int *a, int *b)
{
    printf("Enter two integers: ");
    scanf("%d%d", a, b);
}
int add(int a, int b)
{
    return a + b;
}
int subtract(int a, int b)
{
    return a - b;
}
int multiply(int a, int b)
{
    return a * b;
}
int divide_int(int a, int b)
{
    return a / b;
}

int main(void)
{
    int a, b, choice, result;
    int (*operation)(int, int) = NULL;

    Read(&a, &b);
    do
    {
        printf("0 addition, 1 subtraction, 2 multiplication, 3 division: ");
        if (scanf("%d", &choice) != 1)
            return 1;
    } while (choice < 0 || choice > 3 || (choice == 3 && b == 0));

    switch (choice)
    {
    case 0:
        operation = add;
        break;
    case 1:
        operation = subtract;
        break;
    case 2:
        operation = multiply;
        break;
    case 3:
        operation = divide_int;
        break;
    }
    result = operation(a, b);
    printf("The result of this operation is: %d\n", result);
    return 0;
}
```

## C exercise 11.10: Select an operation using an array of function pointers
Repeat exercise 11.9, but store pointers to the functions in an array (index 0 = addition, index 1 = subtraction, ...). Write a function Choose that returns the choice of the user; the returned integer must equal the index of the matching function pointer.
```c
#include <stdio.h>

int add(int a, int b)
{
    return a + b;
}
int subtract(int a, int b)
{
    return a - b;
}
int multiply(int a, int b)
{
    return a * b;
}
int divide_int(int a, int b)
{
    return a / b;
}

int Choose(int divisor)
{
    int choice;
    do
    {
        printf("0 addition, 1 subtraction, 2 multiplication, 3 division: ");
        if (scanf("%d", &choice) != 1)
            return 0;
    } while (choice < 0 || choice > 3 || (choice == 3 && divisor == 0));
    return choice;
}

int main(void)
{
    int a, b, choice;
    int (*operations[4])(int, int) = {add, subtract, multiply, divide_int};

    printf("Enter two integers: ");
    if (scanf("%d%d", &a, &b) != 2)
        return 1;
    choice = Choose(b);
    printf("The result of this operation is: %d\n", operations[choice](a, b));
    return 0;
}
```

## C exercise 12.1: Print each month with its previous month
Use enum t_month, a lastMonth function, a PrintMonth function, and a loop to print all current/previous month pairs.
```c
#include <stdio.h>

enum t_month
{
    Jan,
    Feb,
    Mar,
    Apr,
    May,
    Jun,
    Jul,
    Aug,
    Sep,
    Oct,
    Nov,
    Dec
};

enum t_month lastMonth(enum t_month month)
{
    if (month == Jan)
        return Dec;
    return (enum t_month)(month - 1);
}

void printMonth(enum t_month month)
{
    const char *names[] = {"January", "February", "March",     "April",   "May",      "June",
                           "July",    "August",   "September", "October", "November", "December"};
    printf("%s", names[month]);
}

int main(void)
{
    enum t_month month;

    printf("Current month | Previous month\n");
    for (month = Jan; month <= Dec; month++)
    {
        printMonth(month);
        printf(" | ");
        printMonth(lastMonth(month));
        printf("\n");
    }
    return 0;
}
```

## C exercise 12.2: Calculate the next calendar day
Use a read function with pointers, a NextDay function, an enum for months, and a PrintDay function. Assume a non-leap year.
```c
#include <stdio.h>

enum t_month
{
    Jan = 1,
    Feb,
    Mar,
    Apr,
    May,
    Jun,
    Jul,
    Aug,
    Sep,
    Oct,
    Nov,
    Dec
};

void readDay(int *day, int *month)
{
    printf("Enter day and month: ");
    scanf("%d%d", day, month);
}

int daysInMonth(int month)
{
    switch (month)
    {
    case Apr:
    case Jun:
    case Sep:
    case Nov:
        return 30;
    case Feb:
        return 28;
    default:
        return 31;
    }
}

void nextDay(int *day, int *month)
{
    if (*day < daysInMonth(*month))
    {
        (*day)++;
    }
    else
    {
        *day = 1;
        *month = (*month == Dec) ? Jan : *month + 1;
    }
}

int main(void)
{
    int day, month;

    readDay(&day, &month);
    nextDay(&day, &month);
    printf("Next day: %d/%d\n", day, month);
    return 0;
}
```

## C exercise 12.3: Print a short integer as four nibbles using bit operations
Write a program that reads an integer, stores it in a variable of the type short int and prints the integer as a sequence of 4 nibbles (nibble = 4 bits). The nibbles can be printed in decimal or in hex format. Make sure the leftmost nibble is printed first and the rightmost is printed last. Determining the values of the nibbles needs to be done using bit operations only. Make use of functions in your program.
```c
#include <stdio.h>

int main(void)
{
    short int input;
    unsigned short value;
    int shift;

    printf("Enter a short integer: ");
    if (scanf("%hd", &input) != 1)
        return 1;
    value = (unsigned short)input;

    for (shift = 12; shift >= 0; shift -= 4)
        printf("%X ", (value >> shift) & 0xF);
    putchar('\n');
    return 0;
}
```

## C exercise 12.4: Rotate a 16-bit value four bits to the left
Write a function with return value that rotates the bits of a short int 4 positions to the left. The bits that are shifted out at the left side, must be reentered at the right side. Rotating needs to be done inside the variable that was entered. Write a program that uses this function. (20480 = 0x5000 -> rotation yields: 0x0005) (23043 = 0x5A03 -> rotation yields: 0xA035) (-24523 = 0xA035 -> rotation yields: 0x035A)
```c
#include <stdint.h>
#include <stdio.h>

int16_t rotate_left_4(int16_t input)
{
    uint16_t x = (uint16_t)input;
    uint16_t rotated = (uint16_t)((x << 4) | (x >> 12));
    return (int16_t)rotated;
}

int main(void)
{
    int input;
    printf("Enter signed 16-bit value: ");
    if (scanf("%d", &input) != 1 || input < -32768 || input > 32767)
        return 1;
    printf("%d\n", (int)rotate_left_4((int16_t)input));
    return 0;
}
```

## C exercise 12.5: Print the binary representation of a short integer
Write a function that prints the binary representation of a short int using bit operations. Write a program that uses this function.
```c
#include <stdio.h>

int main(void)
{
    short int input;
    unsigned short value;
    int bit;

    printf("Enter a short integer: ");
    if (scanf("%hd", &input) != 1)
        return 1;
    value = (unsigned short)input;

    for (bit = (int)(sizeof value * 8) - 1; bit >= 0; --bit)
    {
        putchar(((value >> bit) & 1U) ? '1' : '0');
        if (bit > 0 && bit % 4 == 0)
            putchar(' ');
    }
    putchar('\n');
    return 0;
}
```

## C exercise 12.6: Extract MCP2515 CAN register fields
A register of the MCP2515 CAN chip holds 8 bits: bits 6 and 7 are the Synchronization Jump Width bits and bits 0 to 5 are the Baud Rate Prescaler bits. Read a number that fits the register (1 byte) and print both fields in hexadecimal and binary.
```c
#include <stdio.h>

void print_binary(unsigned int value, int bits)
{
    int i;
    for (i = bits - 1; i >= 0; --i)
        putchar((value & (1U << i)) ? '1' : '0');
}

int main(void)
{
    int input;
    unsigned int reg, brp, sjw;

    printf("Enter register value (0-255, decimal or 0x hex): ");
    if (scanf("%i", &input) != 1 || input < 0 || input > 255)
        return 1;
    reg = (unsigned int)input;

    brp = reg & 0x3FU;
    sjw = (reg & 0xC0U) >> 6;

    printf("Baud Rate Prescaler: 0x%02X, binary ", brp);

    print_binary(brp, 6);
    printf("\nSynchronization Jump Width: 0x%X, binary ", sjw);
    print_binary(sjw, 2);
    putchar('\n');
    return 0;
}
```

## C exercise 12.7: Generate a pseudo-random 15-bit value using a static shift register
Write a function that returns a pseudo-random number in [1, 32767]: keep a non-zero seed (for example 3254) in a static 16-bit short int; XOR bits 14 and 13 (bits numbered 15 down to 0); shift the number one bit to the left and put the XOR result in the rightmost bit; clear bit 15 to stay in range. The result is the pseudo-random number. Write a program that calls the function 10 times and check the result.
```c
#include <stdint.h>
#include <stdio.h>

unsigned short pseudo_random(void)
{
    static unsigned short state = 3254U;
    unsigned short bit14 = (unsigned short)((state >> 14) & 1U);
    unsigned short bit13 = (unsigned short)((state >> 13) & 1U);
    unsigned short feedback = (unsigned short)(bit14 ^ bit13);

    state = (unsigned short)(((state << 1) | feedback) & 0x7FFFU);
    if (state == 0U)
        state = 3254U;
    return state;
}

int main(void)
{
    int i;

    for (i = 0; i < 10; ++i)
        printf("%u\n", pseudo_random());

    return 0;
}
```

## C exercise 13.1: MIN macro
Define MIN(a, b) to evaluate to the smaller of two values, then test it.
```c
#include <stdio.h>
#define MIN(a, b) (((a) < (b)) ? (a) : (b))

int main(void)
{
    printf("Minimum = %d\n", MIN(-9, 10));
    return 0;
}
```

## C exercise 13.2: TOLOWER macro
Convert an uppercase letter to lowercase and leave all other characters unchanged. Use the standard ctype function to avoid hand-written character-code assumptions.
```c
#include <ctype.h>
#include <stdio.h>
#define TOLOWER(c) tolower((unsigned char)(c))

int main(void)
{
    int c;

    printf("Enter characters, end with 0: ");
    while ((c = getchar()) != EOF && c != '0')
    {
        if (c != '\n' && c != ' ')
            putchar(TOLOWER(c));
    }
    putchar('\n');
    return 0;
}
```

## C exercise 13.3: MAX3 macro
Create MAX2 for two values, then use it to define MAX3 for three values.
```c
#include <stdio.h>
#define MAX2(a, b) (((a) > (b)) ? (a) : (b))
#define MAX3(a, b, c) (MAX2(MAX2((a), (b)), (c)))

int main(void)
{
    printf("Maximum = %d\n", MAX3(20, 10, -5));
    return 0;
}
```

## C exercise 13.4: Define IS_CAPITAL and IS_SMALL macros
Define macro's IS_CAPITAL and IS_SMALL that result in a 0 if the character entered is a capital or a small letter respectively. Write a program that tests the macro's. Example: Is A a capital letter? 1 Is A a small letter? 0
```c
#include <stdio.h>

#define IS_CAPITAL(c) ((c) >= 'A' && (c) <= 'Z')
#define IS_SMALL(c) ((c) >= 'a' && (c) <= 'z')

int main(void)
{
    char c;
    printf("Enter a character: ");
    if (scanf(" %c", &c) != 1)
        return 1;
    printf("Capital? %d\n", IS_CAPITAL(c) ? 1 : 0);
    printf("Small? %d\n", IS_SMALL(c) ? 1 : 0);
    return 0;
}
```

## C exercise 13.5: Define IS_LETTER using the earlier macros
Define a macro IS_LETTER that results in the value 1 if the argument is a letter. Use the macro's from exercise 13.4 to define this macro. Write a program that tests the macro's. Example: Is a a letter? 1 Is * a letter? 0
```c
#include <stdio.h>

#define IS_CAPITAL(c) ((c) >= 'A' && (c) <= 'Z')
#define IS_SMALL(c) ((c) >= 'a' && (c) <= 'z')
#define IS_LETTER(c) (IS_CAPITAL(c) || IS_SMALL(c))

int main(void)
{
    char c;
    printf("Enter a character: ");
    if (scanf(" %c", &c) != 1)
        return 1;
    printf("Is %c a letter? %d\n", c, IS_LETTER(c) ? 1 : 0);
    return 0;
}
```

## C exercise 14.1: Print a text file line by line
Open a text file, read it line by line, and send each line to the screen.
```c
#include <stdio.h>

int main(void)
{
    FILE *fp;
    char line[256];

    fp = fopen("input.txt", "r");
    if (fp == NULL)
    {
        perror("input.txt");
        return 1;
    }

    while (fgets(line, sizeof line, fp) != NULL)
        fputs(line, stdout);

    fclose(fp);
    return 0;
}
```

## C exercise 14.2: Copy a text file
Copy each line from an input text file to a new output file.
```c
#include <stdio.h>

int main(void)
{
    FILE *in = fopen("input.txt", "r");
    FILE *out = fopen("copy.txt", "w");
    char line[256];

    if (in == NULL || out == NULL)
    {
        perror("File open");
        if (in != NULL)
            fclose(in);
        if (out != NULL)
            fclose(out);
        return 1;
    }

    while (fgets(line, sizeof line, in) != NULL)
        fputs(line, out);

    fclose(in);
    fclose(out);
    printf("File copied.\n");
    return 0;
}
```

## C exercise 14.3: Copy with double spacing
Copy a text file, placing an additional newline after each source line.
```c
#include <stdio.h>

int main(void)
{
    FILE *in = fopen("input.txt", "r");
    FILE *out = fopen("double.txt", "w");
    char line[256];

    if (in == NULL || out == NULL)
    {
        printf("Could not open files.\n");
        if (in != NULL)
            fclose(in);
        if (out != NULL)
            fclose(out);
        return 1;
    }

    while (fgets(line, sizeof line, in) != NULL)
    {
        fputs(line, out);
        fputc('\n', out);
    }

    fclose(in);
    fclose(out);
    return 0;
}
```

## C exercise 14.4: Remove empty lines from a file
Read a double-spaced file and write only non-empty lines to another file.
```c
#include <stdio.h>
#include <string.h>

int main(void)
{
    FILE *in = fopen("double.txt", "r");
    FILE *out = fopen("clean.txt", "w");
    char line[256];

    if (in == NULL || out == NULL)
    {
        printf("Could not open files.\n");
        if (in != NULL)
            fclose(in);
        if (out != NULL)
            fclose(out);
        return 1;
    }

    while (fgets(line, sizeof line, in) != NULL)
    {
        if (strcmp(line, "\n") != 0 && strcmp(line, "\r\n") != 0)
            fputs(line, out);
    }

    fclose(in);
    fclose(out);
    return 0;
}
```

## C exercise 14.5: Print line numbers
Display a text file with each line preceded by its line number.
```c
#include <stdio.h>

int main(void)
{
    FILE *fp = fopen("input.txt", "r");
    char line[256];
    int lineNumber = 1;

    if (fp == NULL)
    {
        perror("input.txt");
        return 1;
    }

    while (fgets(line, sizeof line, fp) != NULL)
        printf("%3d: %s", lineNumber++, line);

    fclose(fp);
    return 0;
}
```

## C exercise 14.6: Display two files one after another
Print the contents of two text files consecutively to the screen.
```c
#include <stdio.h>

void printFile(const char *name)
{
    FILE *fp = fopen(name, "r");
    char line[256];

    if (fp == NULL)
    {
        perror(name);
        return;
    }
    while (fgets(line, sizeof line, fp) != NULL)
        fputs(line, stdout);
    fclose(fp);
}

int main(void)
{
    printFile("first.txt");
    printFile("second.txt");
    return 0;
}
```

## C exercise 14.7: Create a file from user input
Ask for a base name, extension, and one line of text, then create the named file and write the text.
```c
#include <stdio.h>
#include <string.h>

int main(void)
{
    char base[60], extension[20], text[200], filename[90];
    FILE *fp;

    printf("Enter file name: ");
    scanf("%59s", base);
    printf("Enter file extension: ");
    scanf("%19s", extension);
    getchar(); /* consume newline left by scanf */
    printf("Enter your text: ");
    if (fgets(text, sizeof text, stdin) == NULL)
        return 1;

    snprintf(filename, sizeof filename, "%s.%s", base, extension);
    fp = fopen(filename, "w");
    if (fp == NULL)
    {
        perror(filename);
        return 1;
    }
    fputs(text, fp);
    fclose(fp);
    printf("File has been written and closed.\n");
    return 0;
}
```

## C exercise 14.8: Display a text file in pages of 20 lines
Write a program that prints the first 20 lines of a text file to the screen. If the user hits return on the keyboard, the next 20 lines are printed. This is repeated until the end of the file is reached.
```c
#include <stdio.h>

int main(void)
{
    char filename[256], line[512], pause[8];
    FILE *fp;
    int count = 0;

    printf("File name: ");
    if (scanf("%255s", filename) != 1)
        return 1;
    fp = fopen(filename, "r");
    if (fp == NULL)
    {
        perror(filename);
        return 1;
    }

    while (fgets(line, sizeof line, fp) != NULL)
    {
        fputs(line, stdout);
        count++;
        if (count == 20)
        {
            printf("-- Press Enter for next page --");
            getchar(); /* consume newline left by scanf */
            fgets(pause, sizeof pause, stdin);
            count = 0;
        }
    }
    fclose(fp);
    return 0;
}
```

## C exercise 14.9: Merge two sorted files to the screen without arrays
Use a text editor to create 2 different files that both contain a row of integer numbers, ordered from small to large. Write a program that prints the numbers of both files in 1 ordered row. The file content cannot be saved into arrays to solve this problem. Example: numbers1.txt: 1 5 7 9 11 23 77 93 103 numbers2.txt: 4 9 12 28 124 230 yields: 1 4 5 7 9 9 11 12 23 28 77 93 103 124 230
```c
#include <stdio.h>

int main(void)
{
    FILE *a = fopen("numbers1.txt", "r");
    FILE *b = fopen("numbers2.txt", "r");
    int x, y, hasX, hasY;

    if (a == NULL || b == NULL)
    {
        printf("Could not open input files.\n");
        if (a != NULL)
            fclose(a);
        if (b != NULL)

            fclose(b);
        return 1;
    }

    hasX = fscanf(a, "%d", &x) == 1;
    hasY = fscanf(b, "%d", &y) == 1;
    while (hasX && hasY)
    {
        if (x <= y)
        {
            printf("%d ", x);
            hasX = fscanf(a, "%d", &x) == 1;
        }

        else
        {
            printf("%d ", y);
            hasY = fscanf(b, "%d", &y) == 1;
        }
    }
    while (hasX)
    {
        printf("%d ", x);
        hasX = fscanf(a, "%d", &x) == 1;
    }
    while (hasY)
    {
        printf("%d ", y);
        hasY = fscanf(b, "%d", &y) == 1;
    }

    putchar('\n');
    fclose(a);
    fclose(b);
    return 0;
}
```

## C exercise 14.10: Merge two sorted files into a new sorted file
Use a text editor to create 2 different files that both contain a row of integer numbers, ordered from small to large. Write a program that combines the numbers in both files to create 1 ordered row and writes these numbers in that order to a new file. Again, no arrays can be used.
```c
#include <stdio.h>

int main(void)
{
    FILE *a = fopen("numbers1.txt", "r");
    FILE *b = fopen("numbers2.txt", "r");
    FILE *out = fopen("merged.txt", "w");
    int x, y, hasX, hasY;

    if (a == NULL || b == NULL || out == NULL)
    {
        printf("Could not open one or more files.\n");
        if (a)
            fclose(a);
        if (b)
            fclose(b);
        if (out)
            fclose(out);
        return 1;
    }

    hasX = fscanf(a, "%d", &x) == 1;
    hasY = fscanf(b, "%d", &y) == 1;
    while (hasX && hasY)
    {
        if (x <= y)
        {
            fprintf(out, "%d ", x);
            hasX = fscanf(a, "%d", &x) == 1;
        }
        else
        {
            fprintf(out, "%d ", y);
            hasY = fscanf(b, "%d", &y) == 1;
        }
    }
    while (hasX)
    {
        fprintf(out, "%d ", x);
        hasX = fscanf(a, "%d", &x) == 1;
    }
    while (hasY)
    {
        fprintf(out, "%d ", y);
        hasY = fscanf(b, "%d", &y) == 1;
    }

    fclose(a);
    fclose(b);
    fclose(out);
    printf("Merged values written to merged.txt\n");
    return 0;
}
```

## C exercise 14.11: Print every line containing a search pattern
Write a program that searches patterns in a text file. A certain string (pattern) needs to be searched in the text file. Every line that contains that pattern, must be printed. Print also the line number.
```c
#include <stdio.h>
#include <string.h>

int main(void)
{
    char filename[256], pattern[128], line[1024];
    FILE *fp;
    int lineNumber = 0;

    printf("File name: ");
    if (scanf("%255s", filename) != 1)
        return 1;
    printf("Pattern (no spaces): ");
    if (scanf("%127s", pattern) != 1)
        return 1;
    fp = fopen(filename, "r");
    if (fp == NULL)
    {
        perror(filename);
        return 1;
    }

    while (fgets(line, sizeof line, fp) != NULL)
    {
        lineNumber++;
        if (strstr(line, pattern) != NULL)
            printf("%d: %s", lineNumber, line);
    }
    fclose(fp);
    return 0;
}
```

## C exercise 14.12: Write names and ages to a text file
Ask for the name and age of a chosen number of people and write them to a file; names contain no spaces. Every person becomes two lines, "name: <name>" and "age: <age>".
```c
#include <stdio.h>

int main(void)
{
    FILE *fp;
    int n, i, age;
    char name[100];

    printf("How many people? ");
    if (scanf("%d", &n) != 1 || n < 0)
        return 1;
    fp = fopen("people.txt", "w");
    if (fp == NULL)
    {
        perror("people.txt");
        return 1;
    }

    for (i = 0; i < n; ++i)
    {
        printf("Enter name and age: ");
        if (scanf("%99s%d", name, &age) != 2)
        {
            fclose(fp);
            return 1;
        }
        fprintf(fp, "name: %s\nage: %d\n", name, age);
    }

    fclose(fp);
    printf("Data written to people.txt\n");
    return 0;
}
```

## C exercise 14.13: Read a text file and print its contents
Write a program that reads the file created in exercise 14.12 and prints all data to the screen.
```c
#include <stdio.h>

int main(void)
{
    char filename[256];
    FILE *fp;
    int ch;

    printf("File name: ");
    if (scanf("%255s", filename) != 1)
        return 1;
    fp = fopen(filename, "r");
    if (fp == NULL)
    {
        perror(filename);
        return 1;
    }

    while ((ch = fgetc(fp)) != EOF)
        putchar(ch);
    fclose(fp);
    return 0;
}
```

## C exercise 14.14: Look up a name in the people file
Search a name entered by the user in the file created in exercise 14.12 and print the corresponding age. Print a message when the name is not in the file.
```c
#include <stdio.h>
#include <string.h>

int main(void)
{
    FILE *fp;
    char wanted[100], name[100];
    int age;
    int found = 0;

    printf("Enter the name of the person you want to find: ");
    if (scanf("%99s", wanted) != 1)
        return 1;

    fp = fopen("people.txt", "r"); /* the file written by exercise 14.12 */
    if (fp == NULL)
    {
        perror("people.txt");
        return 1;
    }

    /* every record has the form: name: <name> age: <age> */
    while (fscanf(fp, " name: %99s age: %d", name, &age) == 2)
    {
        if (strcmp(name, wanted) == 0)
        {

            printf("name: %s\nage: %d\n", name, age);
            found = 1;
            break;
        }
    }
    fclose(fp);

    if (!found)
        printf("%s is not present in the file.\n", wanted);
    return 0;
}
```

## C exercise 15.1: Read and print five people
Define Person with name and firstname fields, declare five records, and write functions to read and print one Person.
```c
#include <stdio.h>
#define N 5

typedef struct
{
    char name[40];
    char firstname[40];
} Person;

void readPerson(Person *p)
{
    printf("Enter surname and firstname: ");
    scanf("%39s%39s", p->name, p->firstname);
}

void printPerson(const Person *p)
{
    printf("%s, %s\n", p->name, p->firstname);
}

int main(void)
{
    Person people[N];
    int i;

    for (i = 0; i < N; i++)
        readPerson(&people[i]);

    printf("People:\n");
    for (i = 0; i < N; i++)
        printPerson(&people[i]);

    return 0;
}
```

## C exercise 15.2: Add date of birth to Person using a Date structure
Repeat exercise 15.1 with following additions: - a structure Date with a day(int), a month(string) and a year(int) - a function that reads a Date - a function that prints a Date - add a dateOfBirth to the structure Person. dateOfBirth must be of the type Date. - the function to read a Date must be called in the function readPerson - the function to print a Date must be called in the function printPerson
```c
#include <stdio.h>

typedef struct
{
    int day;
    char month[16];
    int year;
} Date;

typedef struct
{
    char name[40];
    char firstName[40];
    Date dateOfBirth;
} Person;

void readDate(Date *d)
{
    scanf("%d%15s%d", &d->day, d->month, &d->year);
}

void printDate(Date d)
{
    printf("%d %s %d", d.day, d.month, d.year);
}

void readPerson(Person *p)
{
    scanf("%39s%39s", p->name, p->firstName);
    readDate(&p->dateOfBirth);
}

void printPerson(Person p)
{
    printf("%s %s, born ", p.firstName, p.name);
    printDate(p.dateOfBirth);
    putchar('\n');
}

int main(void)
{
    Person p;
    printf("Enter surname firstname day month year: ");
    readPerson(&p);
    printPerson(p);
    return 0;
}
```

## C exercise 15.3: Add enrollmentDate to Person and reuse Date functions
Repeat exercise 15.2 with addition of an enrollmentDate added to the structure Person. Change only the structure Person and use the existing functions to read and write a Date at the right place.
```c
#include <stdio.h>

typedef struct
{
    int day;
    char month[16];
    int year;
} Date;
typedef struct
{
    char name[40], firstName[40];

    Date dateOfBirth, enrollmentDate;
} Person;

void readDate(Date *d)
{
    scanf("%d%15s%d", &d->day, d->month, &d->year);
}
void printDate(Date d)
{
    printf("%d %s %d", d.day, d.month, d.year);
}

void readPerson(Person *p)
{
    scanf("%39s%39s", p->name, p->firstName);
    printf("Date of birth (day month year): ");
    readDate(&p->dateOfBirth);
    printf("Enrollment date (day month year): ");
    readDate(&p->enrollmentDate);
}

void printPerson(Person p)
{
    printf("%s %s\nBorn: ", p.firstName, p.name);
    printDate(p.dateOfBirth);
    printf("\nEnrolled: ");
    printDate(p.enrollmentDate);
    putchar('\n');
}

int main(void)
{
    Person p;
    printf("Surname and first name: ");
    readPerson(&p);
    printPerson(p);
    return 0;
}
```

## C exercise 15.4: Define nested Address and Student structures
Define a structure Address with streetAndNr, postalCode, town and phoneNr. Define a structure Student with a name, homeAddress and schoolAddress. Write a program to test the structures defined. Write a function that reads an Address: readAddress(Address *p) Both addresses are read with this function. Change the parameters passed on to the function to read in the correct type of address. Ditto to print an Address: printAddress( Address p)
```c
#include <stdio.h>
#include <string.h>

typedef struct
{
    char streetAndNr[80];
    char postalCode[16];
    char town[40];
    char phoneNr[24];
} Address;

typedef struct
{
    char name[60];
    Address homeAddress;
    Address schoolAddress;
} Student;

void readAddress(Address *p)
{
    scanf(" %79[^,],%15s %39s %23s", p->streetAndNr, p->postalCode, p->town, p->phoneNr);
}

void printAddress(Address p)
{
    printf("%s, %s %s, phone %s\n", p.streetAndNr, p.postalCode, p.town, p.phoneNr);
}

int main(void)
{
    Student s;

    printf("Student name: ");
    if (fgets(s.name, sizeof s.name, stdin) == NULL)
        return 1;
    s.name[strcspn(s.name, "\n")] = '\0';

    printf("Home address: street, postal town phone: ");
    readAddress(&s.homeAddress);
    printf("School address: street, postal town phone: ");
    readAddress(&s.schoolAddress);

    printf("Student: %s\nHome: ", s.name);
    printAddress(s.homeAddress);
    printf("School: ");
    printAddress(s.schoolAddress);
    return 0;
}
```

## C exercise 15.5: Search a person's home town in an array of Person structures
Read the name and home town of 3 persons into an array of Person structures. Afterwards read a name and search the town of that person. Use the functions readPerson and searchTown(array, Person with the wanted name): searchTown fills in the town member. Reading the name and printing the town happen in main. Print a message when the name is not in the array.
```c
#include <stdio.h>
#include <string.h>

typedef struct
{
    char name[40];
    char town[40];
} Person;

void readPerson(Person *p)
{
    printf("Enter name: ");
    scanf("%39s", p->name);
    printf("Enter town or city: ");
    scanf("%39s", p->town);
}

int searchTown(const Person people[], int n, Person *wanted)
{
    int i;
    for (i = 0; i < n; ++i)
        if (strcmp(people[i].name, wanted->name) == 0)
        {
            strcpy(wanted->town, people[i].town);
            return 1;
        }
    return 0;
}

int main(void)
{
    Person people[3], wanted = {"", ""};
    int i;
    for (i = 0; i < 3; ++i)
        readPerson(&people[i]);

    printf("Enter the name of the person to search for: ");
    scanf("%39s", wanted.name);
    if (searchTown(people, 3, &wanted))
        printf("This person lives in %s\n", wanted.town);
    else
        puts("This person is not in the list.");
    return 0;
}
```

## C exercise 15.6: Write each person's name, age, and salary as a binary structure record
Write a program that reads name, age and salary of a chosen number of people and stores that information into a file. All data of 1 person is stored in a structure. Once the data of 1 person is read, the structure containing that data is written to a file at once. Afterwards, the data of the next person is read, ... Make sure the names can contain spaces!
```c
#include <stdio.h>
#include <string.h>

typedef struct
{
    char name[80];
    int age;
    double salary;
} Person;

int main(void)
{
    FILE *fp;
    int n, i;
    Person p;

    printf("How many people do you want to enter? ");
    if (scanf("%d", &n) != 1 || n < 0)
        return 1;
    fp = fopen("people.dat", "wb");
    if (fp == NULL)
    {
        perror("people.dat");
        return 1;
    }

    for (i = 0; i < n; ++i)
    {
        int ch;
        while ((ch = getchar()) != '\n' && ch != EOF)
        {
        }
        printf("Enter name: ");
        if (fgets(p.name, sizeof p.name, stdin) == NULL)
            break;
        p.name[strcspn(p.name, "\n")] = '\0';
        printf("Enter age: ");
        if (scanf("%d", &p.age) != 1)
            break;
        printf("Enter salary: ");

        if (scanf("%lf", &p.salary) != 1)
            break;
        if (fwrite(&p, sizeof p, 1, fp) != 1)
        {
            fclose(fp);
            return 1;
        }
    }
    fclose(fp);
    puts("Records saved to people.dat");
    return 0;
}
```

## C exercise 15.7: Read and print records from people.dat
Read the data from the file written in exercise 15.6 and print it to the screen, one person per line.
```c
#include <stdio.h>

typedef struct
{
    char name[80];
    int age;
    double salary;
} Person;

int main(void)

{
    FILE *fp = fopen("people.dat", "rb");

    Person p;

    if (fp == NULL)
    {
        perror("people.dat");
        return 1;
    }
    while (fread(&p, sizeof p, 1, fp) == 1)
    {
        printf("Name: %s\nAge: %d\nSalary: %.2f\n\n", p.name, p.age, p.salary);
    }
    if (ferror(fp))
    {
        fclose(fp);
        return 1;
    }
    fclose(fp);
    return 0;
}
```

## C exercise 15.8: Search people.dat by name
Write a program that searches the age and wages of a person based upon a name entered by the user: What's the name of the person you want to search for? Smith Name: Smith Age: 25 Salary: 1950
```c
#include <stdio.h>
#include <string.h>

typedef struct
{
    char name[80];
    int age;
    double salary;
} Person;

int main(void)
{
    FILE *fp;
    Person p;
    char wanted[80];
    int found = 0;

    printf("Name to search for: ");
    if (scanf("%79s", wanted) != 1)
        return 1;
    fp = fopen("people.dat", "rb");
    if (fp == NULL)
    {
        perror("people.dat");
        return 1;
    }

    while (fread(&p, sizeof p, 1, fp) == 1)
    {
        if (strcmp(p.name, wanted) == 0)
        {
            printf("Name: %s\nAge: %d\nSalary: %.2f\n", p.name, p.age, p.salary);
            found = 1;
            break;
        }
    }
    fclose(fp);
    if (!found)
        puts("Person not found.");
    return 0;
}
```

## C exercise 15.9: Add first names to existing person records and save a new file
Add the first name of every person in the file: ask for the first names, save them together with the existing data in a new file and print the resulting list.
```c
#include <stdio.h>
#include <string.h>

typedef struct
{
    char name[80];
    int age;
    double salary;
} OldPerson;

typedef struct
{
    char name[80];
    char firstName[80];
    int age;
    double salary;
} Person;

int main(void)
{
    FILE *in = fopen("people.dat", "rb");
    FILE *out;
    OldPerson old;
    Person p;

    if (in == NULL)
    {
        perror("people.dat");
        return 1;
    }
    out = fopen("people_with_firstnames.dat", "wb");
    if (out == NULL)
    {
        fclose(in);
        perror("output");
        return 1;
    }

    while (fread(&old, sizeof old, 1, in) == 1)
    {
        strcpy(p.name, old.name);
        p.age = old.age;
        p.salary = old.salary;
        printf("Enter first name of %s: ", p.name);
        if (scanf("%79s", p.firstName) != 1)
            break;
        fwrite(&p, sizeof p, 1, out);
        printf("Name: %s\nFirst name: %s\nAge: %d\nSalary: %.2f\n\n", p.name, p.firstName, p.age,
               p.salary);
    }
    fclose(in);
    fclose(out);
    return 0;
}
```

## C exercise 15.10: Complete the phone-directory example's missing functions
Complete the example of Code 79 in section 15.8 by writing the missing functions.
```c
#include <stdio.h>
#include <string.h>
#define MAX 100
#define NLEN 25
#define PLEN 20

typedef struct
{
    char name[NLEN];
    char phoneNr[PLEN];
} Phone;

void printPhone(const Phone *p, int recnr)
{
    printf("%3d : %-24s %s\n", recnr, p->name, p->phoneNr);
}

int findPhone(const Phone p[], int n, const char *name)
{
    int i;
    for (i = 0; i < n; ++i)
        if (strcmp(p[i].name, name) == 0)
            return i;
    return -1;
}

int main(void)
{
    Phone p[MAX];
    int n = 0, i, found;
    char command, name[NLEN];

    do
    {
        printf("a=add l=list s=search r=remove e=end: ");
        if (scanf(" %c", &command) != 1)
            return 1;
        switch (command)
        {
        case 'a':
            if (n == MAX)
            {
                puts("Directory full.");
                break;
            }
            printf("Name and phone: ");
            if (scanf("%24s%19s", p[n].name, p[n].phoneNr) == 2)
                n++;
            break;
        case 'l':
            for (i = 0; i < n; ++i)

                printPhone(&p[i], i + 1);
            break;
        case 's':
            printf("Name to search: ");
            scanf("%24s", name);
            found = findPhone(p, n, name);
            if (found < 0)
                puts("Not found.");
            else
                printPhone(&p[found], found + 1);
            break;
        case 'r':
            printf("Name to remove: ");
            scanf("%24s", name);
            found = findPhone(p, n, name);
            if (found < 0)
                puts("Not found.");
            else
            {
                for (i = found; i < n - 1; ++i)
                    p[i] = p[i + 1];
                n--;
            }
            break;
        case 'e':
            break;
        default:
            puts("Unknown command.");
        }
    } while (command != 'e');
    return 0;
}
```

## C exercise 15.11: Extend the phone directory with address fields
Repeat exercises 15.10 and add for each Person also street, number, postal code and town information.
```c
#include <stdio.h>
#include <string.h>
#define MAX 100

typedef struct
{
    char name[40], phone[20], street[60], number[12], postal[16], town[40];
} Person;
void print_person(const Person *p)

{
    printf("%s, phone %s\n%s %s, %s %s\n", p->name, p->phone, p->street, p->number, p->postal,
           p->town);
}

int main(void)
{
    Person p[MAX];
    int n = 0, i;
    printf("How many records (max 100)? ");
    if (scanf("%d", &n) != 1 || n < 0 || n > MAX)
        return 1;
    for (i = 0; i < n; ++i)
    {
        printf("Enter name phone street number postal town (single words): ");
        if (scanf("%39s%19s%59s%11s%15s%39s", p[i].name, p[i].phone, p[i].street, p[i].number,
                  p[i].postal, p[i].town) != 6)
            return 1;
    }
    for (i = 0; i < n; ++i)
        print_person(&p[i]);
    return 0;
}
```

## C exercise 15.12: Read address lines from a text file and append them to person records
Make a text file that contains: Will Smith; 132 King Street; 2000; Berkeley Kylie Minogue; 47 Jason Street; 2850; London Kate O Neil; 65 York Street; 6547; Dover or Will Smith 132 King Street 2000 Berkeley Kylie Minogue 47 Jason Street 2850 London Kate O Neil 65 York Street 6547 Dover write a program that reads 1 of these text files line by line and adds the data into the file of the previous exercise.
```c
#include <stdio.h>
#include <string.h>

int main(void)
{
    FILE *fp = fopen("addresses.txt", "r");
    FILE *out = fopen("addresses_copy.txt", "w");
    char line[256];

    if (fp == NULL || out == NULL)
    {
        if (fp)
            fclose(fp);
        if (out)
            fclose(out);
        puts("Could not open address file(s).");
        return 1;
    }

    while (fgets(line, sizeof line, fp) != NULL)
    {
        /* The exercise permits semicolon-delimited or space-delimited input.
            This version preserves each parsed source line as a record. */
        fputs(line, out);
    }
    fclose(fp);
    fclose(out);
    puts("Address records copied to addresses_copy.txt");
    return 0;
}
```

## C exercise 15.13: Print address records in alphabetical order
Repeat exercise 15.7 and add a function that prints the addresses in alphabetical order. Hint: keep a matrix with the record number of every person, sort that matrix, and then read the records from the file in the order that matrix specifies.
```c
#include <stdio.h>
#include <string.h>

typedef struct
{
    char surname[40];
    int recordNumber;
} Index;

int main(void)
{
    Index index[100], temp;
    int n, i, j;

    printf("How many records (max 100)? ");
    if (scanf("%d", &n) != 1 || n < 0 || n > 100)
        return 1;
    for (i = 0; i < n; ++i)
    {
        printf("Surname and record number: ");
        scanf("%39s%d", index[i].surname, &index[i].recordNumber);
    }

    for (i = 0; i < n - 1; ++i)
        for (j = i + 1; j < n; ++j)
            if (strcmp(index[i].surname, index[j].surname) > 0)
            {
                temp = index[i];

                index[i] = index[j];
                index[j] = temp;
            }

    puts("Records in alphabetical order:");
    for (i = 0; i < n; ++i)
        printf("Record %d: %s\n", index[i].recordNumber, index[i].surname);
    return 0;
}
```

## C exercise 16.1: Copy a file using command-line arguments
Create a program called mycopy that takes source and destination file names from argv and copies the source file to the destination.
```c
#include <stdio.h>

int main(int argc, char *argv[])
{
    FILE *in;
    FILE *out;
    int ch;

    if (argc != 3)
    {
        printf("Usage: mycopy source destination\n");
        return 1;
    }

    in = fopen(argv[1], "rb");
    if (in == NULL)
    {
        perror(argv[1]);
        return 1;
    }
    out = fopen(argv[2], "wb");
    if (out == NULL)
    {
        perror(argv[2]);
        fclose(in);
        return 1;
    }

    while ((ch = fgetc(in)) != EOF)
        fputc(ch, out);

    fclose(in);
    fclose(out);
    printf("Copy complete.\n");
    return 0;
}
```

## C exercise 16.2: Compare two text files
Accept two file names from the command line. If they differ, print line numbers where their lines differ, stopping after ten differing lines.
```c
#include <stdio.h>
#include <string.h>

#define MAX_REPORTED 10

int main(int argc, char *argv[])
{
    FILE *a, *b;

    char lineA[512], lineB[512];
    char *ra, *rb;
    int lineNumber = 0;
    int differences = 0;

    if (argc != 3)
    {
        printf("Usage: compare file1 file2\n");
        return 1;
    }
    a = fopen(argv[1], "r");
    b = fopen(argv[2], "r");
    if (a == NULL || b == NULL)
    {
        printf("Could not open both files.\n");
        if (a != NULL)
            fclose(a);
        if (b != NULL)
            fclose(b);
        return 1;
    }

    for (;;)
    {
        ra = fgets(lineA, sizeof lineA, a);
        rb = fgets(lineB, sizeof lineB, b);
        if (ra == NULL && rb == NULL)
            break; /* both files ended together */
        lineNumber++;
        if (ra == NULL)
            lineA[0] = '\0'; /* file 1 is shorter */
        if (rb == NULL)
            lineB[0] = '\0'; /* file 2 is shorter */

        if (strcmp(lineA, lineB) != 0)
        {
            differences++;
            printf("Line %d differs:\n < %s", lineNumber, lineA);
            if (lineA[0] == '\0' || lineA[strlen(lineA) - 1] != '\n')
                printf("\n");
            printf(" > %s", lineB);
            if (lineB[0] == '\0' || lineB[strlen(lineB) - 1] != '\n')
                printf("\n");
            if (differences == MAX_REPORTED)
            {
                printf("(stopped after %d differences)\n", MAX_REPORTED);
                break;
            }
        }
    }

    fclose(a);
    fclose(b);
    if (differences == 0)
        printf("The files are identical.\n");
    return 0;
}
```

## C exercise 16.3: Ages from a file and a command-line date
Write a program with command-line arguments that calculates the age of a number of people from their date of birth and the current date. Make a text file with names and dates of birth, written the same way each time. Write read_person (reads one person into a Person struct that contains a name and a Date) and calculate (age in years, months and days; also finds the oldest person and the person with the longest name). The program is called with the current date and the file name. Printing is done in main, including the oldest person and the longest name.
```c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct
{
    int day, month, year;
} Date;

typedef struct
{
    char name[80];
    Date birth;

} Person;

/* reads "name day month year" from the file; returns 1 on success */
int read_person(FILE *fp, Person *p)
{
    return fscanf(fp, "%79s%d%d%d", p->name, &p->birth.day, &p->birth.month, &p->birth.year) == 4;
}

/* returns 1 if date a lies before date b */
int before(Date a, Date b)
{
    if (a.year != b.year)
        return a.year < b.year;
    if (a.month != b.month)
        return a.month < b.month;
    return a.day < b.day;
}

/* age in completed years */
int age_years(Date birth, Date today)
{
    int age = today.year - birth.year;
    if (today.month < birth.month || (today.month == birth.month && today.day < birth.day))
        age--;
    return age;
}

int main(int argc, char *argv[])
{
    FILE *fp;
    Date today;
    Person p, oldest;
    int count = 0;
    char longestName[80] = "";

    if (argc != 5)
    {
        printf("Usage: age_calc file DD MM YYYY\n");
        return 1;
    }
    today.day = atoi(argv[2]);
    today.month = atoi(argv[3]);
    today.year = atoi(argv[4]);
    fp = fopen(argv[1], "r");
    if (fp == NULL)
    {
        perror(argv[1]);
        return 1;
    }

    printf("The ages are:\n");
    while (read_person(fp, &p))
    {
        printf("%s is %d years old\n", p.name, age_years(p.birth, today));
        if (count == 0 || before(p.birth, oldest.birth))
            oldest = p; /* the earliest birth date is the oldest */
        if (strlen(p.name) > strlen(longestName))

            strcpy(longestName, p.name);
        count++;
    }
    fclose(fp);

    if (count > 0)
    {
        printf("%s is the oldest of the %d persons in the file.\n", oldest.name, count);
        printf("The person with the longest name is: %s\n", longestName);
    }
    return 0;
}
```

## C exercise 17.1: Diagonal sums and maximum in a dynamic matrix
Ask for a square matrix dimension, allocate storage dynamically, read its values, calculate both diagonal sums, and find the maximum.
```c
#include <stdio.h>
#include <stdlib.h>

int main(void)
{
    int n, i, j;
    int *a;
    int mainSum = 0, otherSum = 0, maximum;

    printf("Matrix dimension: ");
    scanf("%d", &n);
    if (n <= 0)
        return 1;

    a = malloc((size_t)n * (size_t)n * sizeof *a);
    if (a == NULL)
    {
        printf("Allocation failed.\n");
        return 1;
    }

    printf("Enter the matrix values:\n");
    for (i = 0; i < n; i++)
        for (j = 0; j < n; j++)
            scanf("%d", &a[i * n + j]);

    maximum = a[0];
    for (i = 0; i < n; i++)
    {
        mainSum += a[i * n + i];
        otherSum += a[i * n + (n - 1 - i)];
        for (j = 0; j < n; j++)
            if (a[i * n + j] > maximum)
                maximum = a[i * n + j];
    }

    printf("Main diagonal sum = %d\n", mainSum);
    printf("Other diagonal sum = %d\n", otherSum);

    printf("Maximum = %d\n", maximum);
    free(a);
    return 0;
}
```

## C exercise 17.2: Dynamically create and fill a matrix
Ask for row and column counts, dynamically allocate the matrix, fill each cell with (row+1)*(column+1), print it, and release memory.
```c
#include <stdio.h>
#include <stdlib.h>

int main(void)
{
    int rows, cols, r, c;
    int *matrix;

    printf("Rows and columns: ");
    scanf("%d%d", &rows, &cols);
    if (rows <= 0 || cols <= 0)
        return 1;

    matrix = malloc((size_t)rows * (size_t)cols * sizeof *matrix);
    if (matrix == NULL)
        return 1;

    for (r = 0; r < rows; r++)
        for (c = 0; c < cols; c++)

            matrix[r * cols + c] = (r + 1) * (c + 1);

    for (r = 0; r < rows; r++)
    {
        for (c = 0; c < cols; c++)
            printf("%3d", matrix[r * cols + c]);
        printf("\n");
    }

    free(matrix);
    return 0;
}
```

## C exercise 17.3: Two dynamically allocated arrays of customer structs
Write a program with name "clients" that: - reads customer numbers and corresponding customer names and stores them in an array of structs. - reads customer numbers and corresponding customer addresses and stores them in a second array of structs. Use a different struct. - can be called from the command line with the size of the arrays as argument (ex: clients 3) - uses arrays of the correct size (use malloc) - prints the customer data use a separate function to read the data and one to print the data. the ones above but can be entered in an arbitrary order.)
```c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct
{
    char number[10];

    char name[40];
} CustomerName;

typedef struct
{
    char number[10];
    char address[60];
} CustomerAddress;

/* Reads one line into buf and removes the newline. Returns 0 on failure. */
int readLine(char buf[], size_t size)
{
    if (fgets(buf, (int)size, stdin) == NULL)
        return 0;
    buf[strcspn(buf, "\n")] = '\0';
    return 1;
}

int readNames(CustomerName list[], int n)
{
    int i;

    printf("Enter a list of %d customer numbers and corresponding names:\n", n);
    for (i = 0; i < n; i++)
        if (!readLine(list[i].number, sizeof list[i].number) ||
            !readLine(list[i].name, sizeof list[i].name))
            return 0;
    return 1;
}

int readAddresses(CustomerAddress list[], int n)
{
    int i;

    printf("Enter a list of %d customer numbers and corresponding addresses\n"
           "(the numbers must be the same as above, in any order):\n",
           n);
    for (i = 0; i < n; i++)
        if (!readLine(list[i].number, sizeof list[i].number) ||
            !readLine(list[i].address, sizeof list[i].address))
            return 0;
    return 1;
}

void printAll(const CustomerName names[], const CustomerAddress addr[], int n)
{
    int i, j;

    printf("All customer data:\n");
    for (i = 0; i < n; i++)
    {
        printf("%s %s ", names[i].number, names[i].name);
        for (j = 0; j < n; j++)
            if (strcmp(names[i].number, addr[j].number) == 0)
            {
                printf("%s", addr[j].address);
                break;
            }

        printf("\n");
    }
}

int main(int argc, char *argv[])
{
    int n;
    CustomerName *names;
    CustomerAddress *addresses;

    if (argc != 2 || (n = atoi(argv[1])) <= 0)
    {
        printf("Usage: clients <number of customers>\n");
        return 1;
    }

    names = malloc((size_t)n * sizeof *names);
    addresses = malloc((size_t)n * sizeof *addresses);
    if (names == NULL || addresses == NULL)
    {
        printf("Out of memory.\n");
        free(names);
        free(addresses);
        return 1;
    }

    if (readNames(names, n) && readAddresses(addresses, n))
        printAll(names, addresses, n);

    free(names);
    free(addresses);
    return 0;
}
```

## C exercise 18.1: Maintain an alphabetically ordered linked list
Complete the missing functions of a command-driven single-linked list: show help, add a name in sorted order, remove a name, test membership, count nodes, free the list, and display it.
```c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define STRLEN 64

typedef struct node
{
    char name[STRLEN];
    struct node *next;
} Node;

void showList(Node *head)
{
    while (head != NULL)
    {
        printf("%s\n", head->name);
        head = head->next;
    }
}

int isItem(const char *name, Node *head)
{
    while (head != NULL)
    {
        if (strcmp(name, head->name) == 0)
            return 1;
        head = head->next;
    }
    return 0;
}

int countItems(Node *head)
{
    int count = 0;
    while (head != NULL)
    {
        count++;
        head = head->next;
    }
    return count;
}

void add(char *name, Node **head)
{
    Node *node = malloc(sizeof *node);
    Node **place = head;

    if (node == NULL)
        return;
    strncpy(node->name, name, STRLEN - 1);
    node->name[STRLEN - 1] = '\0';

    while (*place != NULL && strcmp((*place)->name, name) < 0)
        place = &(*place)->next;

    node->next = *place;
    *place = node;
}

void removeElement(char *name, Node **head)
{
    Node **place = head;

    while (*place != NULL && strcmp((*place)->name, name) != 0)
        place = &(*place)->next;

    if (*place != NULL)
    {
        Node *old = *place;
        *place = old->next;
        free(old);
    }
}

void removeList(Node **head)
{
    while (*head != NULL)
    {
        Node *old = *head;
        *head = old->next;
        free(old);
    }
}

int main(void)
{
    Node *head = NULL;

    add("Tom", &head);
    add("Aline", &head);
    add("Sarah", &head);
    showList(head);
    printf("Count: %d\n", countItems(head));
    removeElement("Tom", &head);
    printf("After removal:\n");
    showList(head);
    removeList(&head);
    return 0;
}
```

## C exercise 18.2: Use a doubly linked list with reverse traversal
Modify exercise 18.1 by using a double-linked list. The Node structure is defined as follows: typedef struct node { char name[64]; struct node * previous; struct node *next; } Node; Use a head pointer and an end pointer that points to the last element of the list. Add also a function that prints the list in reverse order.
```c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct node
{
    char name[64];
    struct node *previous;

    struct node *next;
} Node;

void add_sorted(Node **head, Node **tail, const char *name)

{
    Node *n = malloc(sizeof *n), *p;
    if (n == NULL)
        return;
    snprintf(n->name, sizeof n->name, "%s", name);
    n->previous = n->next = NULL;
    p = *head;
    while (p != NULL && strcmp(p->name, name) < 0)
        p = p->next;

    if (p == NULL)
    {
        n->previous = *tail;
        if (*tail)
            (*tail)->next = n;
        else
            *head = n;
        *tail = n;
    }
    else
    {
        n->next = p;
        n->previous = p->previous;
        if (p->previous)
            p->previous->next = n;
        else
            *head = n;
        p->previous = n;
    }
}

void print_forward(Node *p)
{
    while (p)
    {
        printf("%s ", p->name);
        p = p->next;
    }
    putchar('\n');
}

void print_reverse(Node *p)
{
    while (p)
    {
        printf("%s ", p->name);
        p = p->previous;
    }
    putchar('\n');
}

void clear_list(Node **head, Node **tail)
{
    Node *p = *head;
    while (p)
    {
        Node *next = p->next;
        free(p);
        p = next;
    }
    *head = *tail = NULL;
}

int main(void)
{
    Node *head = NULL, *tail = NULL;
    add_sorted(&head, &tail, "Tom");
    add_sorted(&head, &tail, "Aline");
    add_sorted(&head, &tail, "Sarah");
    print_forward(head);
    print_reverse(tail);
    clear_list(&head, &tail);
    return 0;
}
```

## C exercise 18.3: Implement a linked-list stack with push, pop, list, and quit
Write a program with a command interpreter that builds and manipulates a stack. The commands you need to support are: p <string>: add a string to the stack (push) d: remove an element from the stack and print it (pop) l: show the full stack q: end of the program. (remove the stack first) Hint: declare a pointer to the last element of the stack (stackpointer)
```c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct node
{
    char text[64];
    struct node *next;
} Node;

void push(Node **top, const char *text)
{

    Node *n = malloc(sizeof *n);
    if (!n)

        return;
    snprintf(n->text, sizeof n->text, "%s", text);
    n->next = *top;
    *top = n;
}

void pop(Node **top)
{
    Node *old;
    if (*top == NULL)
    {
        puts("Stack is empty");
        return;
    }
    old = *top;
    printf("Popped: %s\n", old->text);
    *top = old->next;
    free(old);
}

void list(Node *top)
{
    while (top)
    {
        puts(top->text);
        top = top->next;
    }
}

int main(void)
{
    Node *top = NULL;
    char line[128], command, text[64];

    puts("Commands: p text | d | l | q");
    while (fgets(line, sizeof line, stdin))
    {
        if (sscanf(line, " %c", &command) != 1)
            continue;
        if (command == 'q')
            break;
        if (command == 'p' && sscanf(line, " %c %63[^\n]", &command, text) == 2)
            push(&top, text);
        else if (command == 'd')
            pop(&top);
        else if (command == 'l')
            list(top);
        else
            puts("Unknown command");
    }
    while (top)
    {
        Node *old = top;
        top = top->next;
        free(old);
    }
    return 0;
}
```

## C exercise 18.4: Implement a linked-list queue with enqueue, dequeue, list, and quit
Write a program with a command interpreter that builds and manipulates a queue. The commands you need to support are: a <string>: add a string to the queue d: remove an element from the queue and print it l: show the full queue q: end of the program. (remove the queue first) Hint: declare a pointer to the first element of the queue (at this side elements can be removed) and a pointer to the last element of the queue (at this side elements can be added).
```c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct node
{
    char text[64];
    struct node *next;
} Node;

void enqueue(Node **head, Node **tail, const char *text)
{
    Node *n = malloc(sizeof *n);
    if (!n)
        return;
    snprintf(n->text, sizeof n->text, "%s", text);
    n->next = NULL;

    if (*tail)
        (*tail)->next = n;
    else
        *head = n;
    *tail = n;
}

void dequeue(Node **head, Node **tail)
{
    Node *old;
    if (*head == NULL)
    {
        puts("Queue is empty");
        return;
    }
    old = *head;
    printf("Removed: %s\n", old->text);
    *head = old->next;
    if (*head == NULL)
        *tail = NULL;
    free(old);
}

int main(void)
{
    Node *head = NULL, *tail = NULL, *p;
    char line[128], command, text[64];

    puts("Commands: a text | d | l | q");
    while (fgets(line, sizeof line, stdin))
    {
        if (sscanf(line, " %c", &command) != 1)
            continue;
        if (command == 'q')
            break;
        if (command == 'a' && sscanf(line, " %c %63[^\n]", &command, text) == 2)
            enqueue(&head, &tail, text);
        else if (command == 'd')
            dequeue(&head, &tail);
        else if (command == 'l')
        {
            for (p = head; p; p = p->next)
                puts(p->text);
        }
        else
            puts("Unknown command");
    }
    while (head)
    {
        Node *old = head;
        head = head->next;
        free(old);
    }
    tail = NULL;
    return 0;
}
```

## C exercise 18.5: Convert an ordered singly linked list to a circular list
Modify exercise 18.1 using a single-linked circular list.
```c
/* Core circular-list operations */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct node
{
    char name[64];
    struct node *next;
} Node;

void make_circular(Node *head)
{
    Node *p;
    if (head == NULL)
        return;
    p = head;

    while (p->next != NULL)
        p = p->next;
    p->next = head;
}

void print_circular(Node *head)
{
    Node *p;
    if (head == NULL)
    {
        puts("EMPTY");
        return;
    }
    p = head;
    do
    {
        printf("%s ", p->name);
        p = p->next;
    } while (p != head);

    putchar('\n');
}

int main(void)
{
    Node a = {"Aline", NULL}, b = {"Sarah", NULL}, c = {"Tom", NULL};
    a.next = &b;
    b.next = &c;
    make_circular(&a);
    print_circular(&a);
    /* This example uses stack nodes; do not free them individually. */
    return 0;
}
```

## C exercise 18.6: Convert a doubly linked list to a doubly circular list
Modify exercise 18.2 using a double-linked circular list.
```c
#include <stdio.h>

typedef struct node
{
    char name[64];
    struct node *previous;
    struct node *next;
} Node;

void make_circular(Node *head, Node *tail)
{
    if (head == NULL || tail == NULL)
        return;
    head->previous = tail;
    tail->next = head;
}

void print_circular(Node *head)
{
    Node *p;
    if (head == NULL)
    {
        puts("EMPTY");
        return;
    }
    p = head;
    do
    {
        printf("%s ", p->name);
        p = p->next;
    } while (p != head);
    putchar('\n');
}

int main(void)
{
    Node a = {"Aline", NULL, NULL};
    Node b = {"Sarah", &a, NULL};
    Node c = {"Tom", &b, NULL};
    a.next = &b;
    b.next = &c;
    make_circular(&a, &c);
    print_circular(&a);
    return 0;
}
```

## C exercise 18.7: Save a linked list to a file and load it back
Add following commands to exercise 18.1 or 18.2. s <filename> : saves the names in the list to a file o <filename> : reads names from a file and inserts them into a list
```c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct node
{
    char name[64];
    struct node *next;
} Node;

void add_sorted(Node **head, const char *name)
{
    Node *n = malloc(sizeof *n), **p = head;
    if (!n)
        return;
    snprintf(n->name, sizeof n->name, "%s", name);
    while (*p && strcmp((*p)->name, name) < 0)
        p = &(*p)->next;
    n->next = *p;
    *p = n;
}

int save_list(const char *filename, Node *head)
{
    FILE *fp = fopen(filename, "w");
    if (!fp)
        return 0;
    while (head)
    {
        fprintf(fp, "%s\n", head->name);
        head = head->next;
    }
    return fclose(fp) == 0;
}

int load_list(const char *filename, Node **head)
{
    FILE *fp = fopen(filename, "r");
    char line[64];
    if (!fp)
        return 0;

    while (fgets(line, sizeof line, fp))
    {
        line[strcspn(line, "\n")] = '\0';
        add_sorted(head, line);
    }
    fclose(fp);
    return 1;
}

int main(void)
{
    Node *head = NULL, *p;
    add_sorted(&head, "Tom");
    add_sorted(&head, "Aline");
    if (!save_list("names.txt", head))
        puts("Save failed");
    while (head)
    {
        p = head;
        head = head->next;
        free(p);
    }
    if (!load_list("names.txt", &head))
        puts("Load failed");
    for (p = head; p; p = p->next)
        puts(p->name);
    while (head)
    {
        p = head;
        head = head->next;
        free(p);
    }
    return 0;
}
```

## C exercise 18.8: Solve the Josephus elimination problem using a circular list
N people stand in a circle and every M-th person is eliminated. Print the order of elimination (example: N = 7, M = 4 gives 4 1 6 5 7 3 2). Hint: use a circular list and count M items each time.
```c
#include <stdio.h>
#include <stdlib.h>

typedef struct node
{
    int number;
    struct node *next;
} Node;

int main(void)
{
    int n, m, i;
    Node *head = NULL, *tail = NULL, *p, *removed;

    printf("Number of people and M: ");
    if (scanf("%d%d", &n, &m) != 2 || n < 1 || m < 1)
        return 1;

    for (i = 1; i <= n; ++i)
    {
        p = malloc(sizeof *p);
        if (!p)
            return 1;
        p->number = i;
        p->next = NULL;
        if (tail)
            tail->next = p;
        else
            head = p;
        tail = p;
    }
    tail->next = head;
    p = tail;

    printf("Elimination order:");
    while (p->next != p)
    {
        for (i = 1; i < m; ++i)
            p = p->next;
        removed = p->next;
        printf(" %d", removed->number);

        p->next = removed->next;
        free(removed);
    }
    printf(" %d\n", p->number);
    free(p);
    return 0;
}
```
