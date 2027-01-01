#include <stdio.h>
#include <string.h>

typedef struct
{
    char name[80];
    int age;
    double salary;
} OldPerson;

typedef struct
{
    char name[80];
    char firstName[80];
    int age;
    double salary;
} Person;

int main(void)
{
    FILE *in = fopen("people.dat", "rb");
    FILE *out;
    OldPerson old;
    Person p;

    if (in == NULL)
    {
        perror("people.dat");
        return 1;
    }
    out = fopen("people_with_firstnames.dat", "wb");
    if (out == NULL)
    {
        fclose(in);
        perror("output");
        return 1;
    }

    while (fread(&old, sizeof old, 1, in) == 1)
    {
        strcpy(p.name, old.name);
        p.age = old.age;
        p.salary = old.salary;
        printf("Enter first name of %s: ", p.name);
        if (scanf("%79s", p.firstName) != 1)
            break;
        fwrite(&p, sizeof p, 1, out);
        printf("Name: %s\nFirst name: %s\nAge: %d\nSalary: %.2f\n\n", p.name, p.firstName, p.age,
               p.salary);
    }
    fclose(in);
    fclose(out);
    return 0;
}
