#include <stdio.h>

int main(void)
{
    int min;
    int n;

    printf("Enter 5 integers: ");
    scanf("%d", &min);
    scanf("%d", &n);
    if (n < min)
        min = n;
    scanf("%d", &n);
    if (n < min)
        min = n;
    scanf("%d", &n);
    if (n < min)
        min = n;
    scanf("%d", &n);
    if (n < min)
        min = n;

    printf("Minimum = %d\n", min);
    return 0;
}
