#include <stdio.h>

int main(void)
{
    int invoice, quantity;
    double unitPrice, total;

    printf("Invoice number: ");

    if (scanf("%d", &invoice) != 1)
        return 1;
    printf("Number of products: ");
    if (scanf("%d", &quantity) != 1 || quantity < 0)
        return 1;
    printf("Price per unit: ");
    if (scanf("%lf", &unitPrice) != 1 || unitPrice < 0.0)
        return 1;

    total = quantity * unitPrice;
    printf("\nINVOICE\nNUMBER       %d\nQUANTITY                  %d\nPRICE/UNIT   "
           "%.2f\nTOTAL   %.2f\n",
           invoice, quantity, unitPrice, total);
    return 0;
}
