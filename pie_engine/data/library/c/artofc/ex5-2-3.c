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
