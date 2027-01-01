#include <stdio.h>

typedef struct
{
    char name[80];
    int age;
    double salary;
} Person;

int main(void)

{
    FILE *fp = fopen("people.dat", "rb");

    Person p;

    if (fp == NULL)
    {
        perror("people.dat");
        return 1;
    }
    while (fread(&p, sizeof p, 1, fp) == 1)
    {
        printf("Name: %s\nAge: %d\nSalary: %.2f\n\n", p.name, p.age, p.salary);
    }
    if (ferror(fp))
    {
        fclose(fp);
        return 1;
    }
    fclose(fp);
    return 0;
}
