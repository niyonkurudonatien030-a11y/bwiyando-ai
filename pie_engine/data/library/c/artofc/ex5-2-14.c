#include <stdio.h>

int main(void)
{
    double consumption, cost, tax, total;

    printf("Enter the gas consumption in m3: ");
    if (scanf("%lf", &consumption) != 1 || consumption < 0.0)
    {
        printf("Invalid consumption.\n");
        return 1;
    }

    if (consumption <= 1.0)
        cost = 20.0;
    else
        cost = 20.0 + 3.5 * (consumption - 1.0);

    tax = 0.21 * cost;
    total = cost + tax;

    printf("Consumption : %8.2f m3\n", consumption);
    printf("Cost price : %8.2f euro\n", cost);
    printf("Tax (21%%)   : %8.2f euro\n", tax);
    printf("Total amount: %8.2f euro\n", total);
    return 0;
}
