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
