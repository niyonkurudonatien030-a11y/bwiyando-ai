#include <stdio.h>

int main(void)
{
    int speed;
    int limit;

    printf("Enter your speed: ");
    scanf("%d", &speed);
    printf("Enter the speed limit: ");
    scanf("%d", &limit);

    if (speed > limit)
    {
        int excess = speed - limit;
        double fine = 100.0 + 2.5 * excess;

        printf("Over the limit by %d km/h.\n", excess);
        printf("Fine: %.2f euro\n", fine);
    }

    return 0;
}
