#include <stdio.h>

int main(void)
{
    char first[30], second[30], third[30];
    char combined[100];

    printf("Enter three words: ");
    scanf("%29s%29s%29s", first, second, third);
    snprintf(combined, sizeof combined, "%s %s %s", first, second, third);
    printf("%s\n", combined);

    return 0;
}
