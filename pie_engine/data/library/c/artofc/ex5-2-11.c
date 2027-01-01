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
