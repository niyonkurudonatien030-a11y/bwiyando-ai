#include <stdio.h>
#include <string.h>
#define MAX 100

typedef struct
{
    char name[40], phone[20], street[60], number[12], postal[16], town[40];
} Person;
void print_person(const Person *p)

{
    printf("%s, phone %s\n%s %s, %s %s\n", p->name, p->phone, p->street, p->number, p->postal,
           p->town);
}

int main(void)
{
    Person p[MAX];
    int n = 0, i;
    printf("How many records (max 100)? ");
    if (scanf("%d", &n) != 1 || n < 0 || n > MAX)
        return 1;
    for (i = 0; i < n; ++i)
    {
        printf("Enter name phone street number postal town (single words): ");
        if (scanf("%39s%19s%59s%11s%15s%39s", p[i].name, p[i].phone, p[i].street, p[i].number,
                  p[i].postal, p[i].town) != 6)
            return 1;
    }
    for (i = 0; i < n; ++i)
        print_person(&p[i]);
    return 0;
}
