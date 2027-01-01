#include <stdio.h>

int main(void)
{
    FILE *fp;
    int n, i, age;
    char name[100];

    printf("How many people? ");
    if (scanf("%d", &n) != 1 || n < 0)
        return 1;
    fp = fopen("people.txt", "w");
    if (fp == NULL)
    {
        perror("people.txt");
        return 1;
    }

    for (i = 0; i < n; ++i)
    {
        printf("Enter name and age: ");
        if (scanf("%99s%d", name, &age) != 2)
        {
            fclose(fp);
            return 1;
        }
        fprintf(fp, "name: %s\nage: %d\n", name, age);
    }

    fclose(fp);
    printf("Data written to people.txt\n");
    return 0;
}
