#include <stdio.h>

int main(void)
{
    int sum = 0, n;

    printf("Enter five integers: ");
    scanf("%d", &n);
    sum += n;
    scanf("%d", &n);
    sum += n;
    scanf("%d", &n);
    sum += n;
    scanf("%d", &n);
    sum += n;
    scanf("%d", &n);
    sum += n;

    printf("Mean = %.2f\n", sum / 5.0);
    return 0;
}
