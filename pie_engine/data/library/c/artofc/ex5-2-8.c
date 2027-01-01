#include <stdio.h>

int main(void)
{
    double weight, height, bmi;

    printf("Enter your weight in kg: ");
    if (scanf("%lf", &weight) != 1 || weight <= 0.0)
    {
        printf("Invalid weight.\n");
        return 1;
    }
    printf("Enter your height in m: ");
    if (scanf("%lf", &height) != 1 || height <= 0.0)
    {
        printf("Invalid height.\n");
        return 1;
    }

    bmi = weight / (height * height);
    printf("Your BMI is %.1f: ", bmi);

    if (bmi < 18.5)
        printf("underweight\n");
    else if (bmi < 25.0)
        printf("normal weight\n");
    else if (bmi < 30.0)
        printf("overweight\n");
    else
        printf("obesity\n");
    return 0;
}
