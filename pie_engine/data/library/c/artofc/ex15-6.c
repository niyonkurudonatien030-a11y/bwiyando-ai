#include <stdio.h>
#include <string.h>

typedef struct
{
    char name[80];
    int age;
    double salary;
} Person;

int main(void)
{
    FILE *fp;
    int n, i;
    Person p;

    printf("How many people do you want to enter? ");
    if (scanf("%d", &n) != 1 || n < 0)
        return 1;
    fp = fopen("people.dat", "wb");
    if (fp == NULL)
    {
        perror("people.dat");
        return 1;
    }

    for (i = 0; i < n; ++i)
    {
        int ch;
        while ((ch = getchar()) != '\n' && ch != EOF)
        {
        }
        printf("Enter name: ");
        if (fgets(p.name, sizeof p.name, stdin) == NULL)
            break;
        p.name[strcspn(p.name, "\n")] = '\0';
        printf("Enter age: ");
        if (scanf("%d", &p.age) != 1)
            break;
        printf("Enter salary: ");

        if (scanf("%lf", &p.salary) != 1)
            break;
        if (fwrite(&p, sizeof p, 1, fp) != 1)
        {
            fclose(fp);
            return 1;
        }
    }
    fclose(fp);
    puts("Records saved to people.dat");
    return 0;
}
