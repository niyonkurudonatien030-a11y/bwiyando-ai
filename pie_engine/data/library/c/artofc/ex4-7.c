#include <stdio.h>

int main(void)
{
    int hours, minutes;
    double seconds;

    printf("Enter hours, minutes, seconds: ");
    if (scanf("%d%d%lf", &hours, &minutes, &seconds) != 3)
    {
        printf("Invalid input.\n");
        return 1;
    }

    printf("The entered time is: %d hours %d minutes and %.2f seconds\n", hours, minutes, seconds);
    return 0;
}
