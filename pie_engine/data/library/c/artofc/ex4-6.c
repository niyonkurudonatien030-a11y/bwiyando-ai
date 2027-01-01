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
