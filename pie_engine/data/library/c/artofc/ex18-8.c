#include <stdio.h>
#include <stdlib.h>

typedef struct node
{
    int number;
    struct node *next;
} Node;

int main(void)
{
    int n, m, i;
    Node *head = NULL, *tail = NULL, *p, *removed;

    printf("Number of people and M: ");
    if (scanf("%d%d", &n, &m) != 2 || n < 1 || m < 1)
        return 1;

    for (i = 1; i <= n; ++i)
    {
        p = malloc(sizeof *p);
        if (!p)
            return 1;
        p->number = i;
        p->next = NULL;
        if (tail)
            tail->next = p;
        else
            head = p;
        tail = p;
    }
    tail->next = head;
    p = tail;

    printf("Elimination order:");
    while (p->next != p)
    {
        for (i = 1; i < m; ++i)
            p = p->next;
        removed = p->next;
        printf(" %d", removed->number);

        p->next = removed->next;
        free(removed);
    }
    printf(" %d\n", p->number);
    free(p);
    return 0;
}
