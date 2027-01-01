#include <stdio.h>

int main(void)
{
    int n;

    printf("Enter an integer: ");
    scanf("%d", &n);

    if (n > 0)
        printf("Positive\n");
    else
        printf("Not positive\n");

    return 0;
}
