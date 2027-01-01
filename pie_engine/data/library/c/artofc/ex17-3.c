#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct
{
    char number[10];

    char name[40];
} CustomerName;

typedef struct
{
    char number[10];
    char address[60];
} CustomerAddress;

/* Reads one line into buf and removes the newline. Returns 0 on failure. */
int readLine(char buf[], size_t size)
{
    if (fgets(buf, (int)size, stdin) == NULL)
        return 0;
    buf[strcspn(buf, "\n")] = '\0';
    return 1;
}

int readNames(CustomerName list[], int n)
{
    int i;

    printf("Enter a list of %d customer numbers and corresponding names:\n", n);
    for (i = 0; i < n; i++)
        if (!readLine(list[i].number, sizeof list[i].number) ||
            !readLine(list[i].name, sizeof list[i].name))
            return 0;
    return 1;
}

int readAddresses(CustomerAddress list[], int n)
{
    int i;

    printf("Enter a list of %d customer numbers and corresponding addresses\n"
           "(the numbers must be the same as above, in any order):\n",
           n);
    for (i = 0; i < n; i++)
        if (!readLine(list[i].number, sizeof list[i].number) ||
            !readLine(list[i].address, sizeof list[i].address))
            return 0;
    return 1;
}

void printAll(const CustomerName names[], const CustomerAddress addr[], int n)
{
    int i, j;

    printf("All customer data:\n");
    for (i = 0; i < n; i++)
    {
        printf("%s %s ", names[i].number, names[i].name);
        for (j = 0; j < n; j++)
            if (strcmp(names[i].number, addr[j].number) == 0)
            {
                printf("%s", addr[j].address);
                break;
            }

        printf("\n");
    }
}

int main(int argc, char *argv[])
{
    int n;
    CustomerName *names;
    CustomerAddress *addresses;

    if (argc != 2 || (n = atoi(argv[1])) <= 0)
    {
        printf("Usage: clients <number of customers>\n");
        return 1;
    }

    names = malloc((size_t)n * sizeof *names);
    addresses = malloc((size_t)n * sizeof *addresses);
    if (names == NULL || addresses == NULL)
    {
        printf("Out of memory.\n");
        free(names);
        free(addresses);
        return 1;
    }

    if (readNames(names, n) && readAddresses(addresses, n))
        printAll(names, addresses, n);

    free(names);
    free(addresses);
    return 0;
}
