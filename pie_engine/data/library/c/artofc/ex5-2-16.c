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
