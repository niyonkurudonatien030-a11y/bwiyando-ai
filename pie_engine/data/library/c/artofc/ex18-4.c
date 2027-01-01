#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct node
{
    char text[64];
    struct node *next;
} Node;

void enqueue(Node **head, Node **tail, const char *text)
{
    Node *n = malloc(sizeof *n);
    if (!n)
        return;
    snprintf(n->text, sizeof n->text, "%s", text);
    n->next = NULL;

    if (*tail)
        (*tail)->next = n;
    else
        *head = n;
    *tail = n;
}

void dequeue(Node **head, Node **tail)
{
    Node *old;
    if (*head == NULL)
    {
        puts("Queue is empty");
        return;
    }
    old = *head;
    printf("Removed: %s\n", old->text);
    *head = old->next;
    if (*head == NULL)
        *tail = NULL;
    free(old);
}

int main(void)
{
    Node *head = NULL, *tail = NULL, *p;
    char line[128], command, text[64];

    puts("Commands: a text | d | l | q");
    while (fgets(line, sizeof line, stdin))
    {
        if (sscanf(line, " %c", &command) != 1)
            continue;
        if (command == 'q')
            break;
        if (command == 'a' && sscanf(line, " %c %63[^\n]", &command, text) == 2)
            enqueue(&head, &tail, text);
        else if (command == 'd')
            dequeue(&head, &tail);
        else if (command == 'l')
        {
            for (p = head; p; p = p->next)
                puts(p->text);
        }
        else
            puts("Unknown command");
    }
    while (head)
    {
        Node *old = head;
        head = head->next;
        free(old);
    }
    tail = NULL;
    return 0;
}
