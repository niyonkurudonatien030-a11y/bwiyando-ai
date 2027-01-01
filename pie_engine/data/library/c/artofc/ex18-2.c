#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct node
{
    char name[64];
    struct node *previous;

    struct node *next;
} Node;

void add_sorted(Node **head, Node **tail, const char *name)

{
    Node *n = malloc(sizeof *n), *p;
    if (n == NULL)
        return;
    snprintf(n->name, sizeof n->name, "%s", name);
    n->previous = n->next = NULL;
    p = *head;
    while (p != NULL && strcmp(p->name, name) < 0)
        p = p->next;

    if (p == NULL)
    {
        n->previous = *tail;
        if (*tail)
            (*tail)->next = n;
        else
            *head = n;
        *tail = n;
    }
    else
    {
        n->next = p;
        n->previous = p->previous;
        if (p->previous)
            p->previous->next = n;
        else
            *head = n;
        p->previous = n;
    }
}

void print_forward(Node *p)
{
    while (p)
    {
        printf("%s ", p->name);
        p = p->next;
    }
    putchar('\n');
}

void print_reverse(Node *p)
{
    while (p)
    {
        printf("%s ", p->name);
        p = p->previous;
    }
    putchar('\n');
}

void clear_list(Node **head, Node **tail)
{
    Node *p = *head;
    while (p)
    {
        Node *next = p->next;
        free(p);
        p = next;
    }
    *head = *tail = NULL;
}

int main(void)
{
    Node *head = NULL, *tail = NULL;
    add_sorted(&head, &tail, "Tom");
    add_sorted(&head, &tail, "Aline");
    add_sorted(&head, &tail, "Sarah");
    print_forward(head);
    print_reverse(tail);
    clear_list(&head, &tail);
    return 0;
}
