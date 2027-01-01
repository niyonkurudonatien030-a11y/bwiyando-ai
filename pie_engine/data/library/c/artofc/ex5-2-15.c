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
