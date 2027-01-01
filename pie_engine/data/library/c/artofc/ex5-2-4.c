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
