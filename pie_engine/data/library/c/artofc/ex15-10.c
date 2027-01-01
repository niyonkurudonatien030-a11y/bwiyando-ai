#include <stdio.h>
#include <string.h>
#define MAX 100
#define NLEN 25
#define PLEN 20

typedef struct
{
    char name[NLEN];
    char phoneNr[PLEN];
} Phone;

void printPhone(const Phone *p, int recnr)
{
    printf("%3d : %-24s %s\n", recnr, p->name, p->phoneNr);
}

int findPhone(const Phone p[], int n, const char *name)
{
    int i;
    for (i = 0; i < n; ++i)
        if (strcmp(p[i].name, name) == 0)
            return i;
    return -1;
}

int main(void)
{
    Phone p[MAX];
    int n = 0, i, found;
    char command, name[NLEN];

    do
    {
        printf("a=add l=list s=search r=remove e=end: ");
        if (scanf(" %c", &command) != 1)
            return 1;
        switch (command)
        {
        case 'a':
            if (n == MAX)
            {
                puts("Directory full.");
                break;
            }
            printf("Name and phone: ");
            if (scanf("%24s%19s", p[n].name, p[n].phoneNr) == 2)
                n++;
            break;
        case 'l':
            for (i = 0; i < n; ++i)

                printPhone(&p[i], i + 1);
            break;
        case 's':
            printf("Name to search: ");
            scanf("%24s", name);
            found = findPhone(p, n, name);
            if (found < 0)
                puts("Not found.");
            else
                printPhone(&p[found], found + 1);
            break;
        case 'r':
            printf("Name to remove: ");
            scanf("%24s", name);
            found = findPhone(p, n, name);
            if (found < 0)
                puts("Not found.");
            else
            {
                for (i = found; i < n - 1; ++i)
                    p[i] = p[i + 1];
                n--;
            }
            break;
        case 'e':
            break;
        default:
            puts("Unknown command.");
        }
    } while (command != 'e');
    return 0;
}
