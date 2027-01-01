/* Core circular-list operations */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct node
{
    char name[64];
    struct node *next;
} Node;

void make_circular(Node *head)
{
    Node *p;
    if (head == NULL)
        return;
    p = head;

    while (p->next != NULL)
        p = p->next;
    p->next = head;
}

void print_circular(Node *head)
{
    Node *p;
    if (head == NULL)
    {
        puts("EMPTY");
        return;
    }
    p = head;
    do
    {
        printf("%s ", p->name);
        p = p->next;
    } while (p != head);

    putchar('\n');
}

int main(void)
{
    Node a = {"Aline", NULL}, b = {"Sarah", NULL}, c = {"Tom", NULL};
    a.next = &b;
    b.next = &c;
    make_circular(&a);
    print_circular(&a);
    /* This example uses stack nodes; do not free them individually. */
    return 0;
}
