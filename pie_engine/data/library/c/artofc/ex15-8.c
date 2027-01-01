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
    Person p;
    char wanted[80];
    int found = 0;

    printf("Name to search for: ");
    if (scanf("%79s", wanted) != 1)
        return 1;
    fp = fopen("people.dat", "rb");
    if (fp == NULL)
    {
        perror("people.dat");
        return 1;
    }

    while (fread(&p, sizeof p, 1, fp) == 1)
    {
        if (strcmp(p.name, wanted) == 0)
        {
            printf("Name: %s\nAge: %d\nSalary: %.2f\n", p.name, p.age, p.salary);
            found = 1;
            break;
        }
    }
    fclose(fp);
    if (!found)
        puts("Person not found.");
    return 0;
}
