#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct node
{
    char text[64];
    struct node *next;
} Node;

void push(Node **top, const char *text)
{

    Node *n = malloc(sizeof *n);
    if (!n)

        return;
    snprintf(n->text, sizeof n->text, "%s", text);
    n->next = *top;
    *top = n;
}

void pop(Node **top)
{
    Node *old;
    if (*top == NULL)
    {
        puts("Stack is empty");
        return;
    }
    old = *top;
    printf("Popped: %s\n", old->text);
    *top = old->next;
    free(old);
}

void list(Node *top)
{
    while (top)
    {
        puts(top->text);
        top = top->next;
    }
}

int main(void)
{
    Node *top = NULL;
    char line[128], command, text[64];

    puts("Commands: p text | d | l | q");
    while (fgets(line, sizeof line, stdin))
    {
        if (sscanf(line, " %c", &command) != 1)
            continue;
        if (command == 'q')
            break;
        if (command == 'p' && sscanf(line, " %c %63[^\n]", &command, text) == 2)
            push(&top, text);
        else if (command == 'd')
            pop(&top);
        else if (command == 'l')
            list(top);
        else
            puts("Unknown command");
    }
    while (top)
    {
        Node *old = top;
        top = top->next;
        free(old);
    }
    return 0;
}
