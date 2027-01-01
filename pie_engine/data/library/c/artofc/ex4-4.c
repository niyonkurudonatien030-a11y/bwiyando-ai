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
