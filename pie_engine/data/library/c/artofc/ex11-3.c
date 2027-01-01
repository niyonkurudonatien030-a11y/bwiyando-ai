#include <stdio.h>

void convertTime(int total, int *hours, int *minutes, int *seconds)
{
    *hours = total / 3600;
    *minutes = (total % 3600) / 60;
    *seconds = total % 60;
}

int main(void)
{
    int total, h, m, s;

    printf("Enter a time in seconds: ");
    scanf("%d", &total);
    convertTime(total, &h, &m, &s);
    printf("%d seconds = %d hours, %d minutes, %d seconds\n", total, h, m, s);
    return 0;
}
