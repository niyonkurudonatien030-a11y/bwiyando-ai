#include <stdio.h>

typedef struct node
{
    char name[64];
    struct node *previous;
    struct node *next;
} Node;

void make_circular(Node *head, Node *tail)
{
    if (head == NULL || tail == NULL)
        return;
    head->previous = tail;
    tail->next = head;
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
    Node a = {"Aline", NULL, NULL};
    Node b = {"Sarah", &a, NULL};
    Node c = {"Tom", &b, NULL};
    a.next = &b;
    b.next = &c;
    make_circular(&a, &c);
    print_circular(&a);
    return 0;
}
