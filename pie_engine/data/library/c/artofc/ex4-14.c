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
