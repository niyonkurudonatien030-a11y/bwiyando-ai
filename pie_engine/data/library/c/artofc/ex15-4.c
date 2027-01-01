#include <stdio.h>
#include <string.h>

typedef struct
{
    char streetAndNr[80];
    char postalCode[16];
    char town[40];
    char phoneNr[24];
} Address;

typedef struct
{
    char name[60];
    Address homeAddress;
    Address schoolAddress;
} Student;

void readAddress(Address *p)
{
    scanf(" %79[^,],%15s %39s %23s", p->streetAndNr, p->postalCode, p->town, p->phoneNr);
}

void printAddress(Address p)
{
    printf("%s, %s %s, phone %s\n", p.streetAndNr, p.postalCode, p.town, p.phoneNr);
}

int main(void)
{
    Student s;

    printf("Student name: ");
    if (fgets(s.name, sizeof s.name, stdin) == NULL)
        return 1;
    s.name[strcspn(s.name, "\n")] = '\0';

    printf("Home address: street, postal town phone: ");
    readAddress(&s.homeAddress);
    printf("School address: street, postal town phone: ");
    readAddress(&s.schoolAddress);

    printf("Student: %s\nHome: ", s.name);
    printAddress(s.homeAddress);
    printf("School: ");
    printAddress(s.schoolAddress);
    return 0;
}
