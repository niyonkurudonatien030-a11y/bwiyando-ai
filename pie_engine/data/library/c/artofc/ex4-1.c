#include <stdio.h>

int main(void)
{
    short int value;

    printf("Enter a short integer: ");
    scanf("%hd", &value);
    printf("You entered %hd\n", value);

    return 0;
}
