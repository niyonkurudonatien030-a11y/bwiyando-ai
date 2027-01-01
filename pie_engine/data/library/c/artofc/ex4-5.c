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
