#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define STRLEN 64

typedef struct node
{
    char name[STRLEN];
    struct node *next;
} Node;

void showList(Node *head)
{
    while (head != NULL)
    {
        printf("%s\n", head->name);
        head = head->next;
    }
}

int isItem(const char *name, Node *head)
{
    while (head != NULL)
    {
        if (strcmp(name, head->name) == 0)
            return 1;
        head = head->next;
    }
    return 0;
}

int countItems(Node *head)
{
    int count = 0;
    while (head != NULL)
    {
        count++;
        head = head->next;
    }
    return count;
}

void add(char *name, Node **head)
{
    Node *node = malloc(sizeof *node);
    Node **place = head;

    if (node == NULL)
        return;
    strncpy(node->name, name, STRLEN - 1);
    node->name[STRLEN - 1] = '\0';

    while (*place != NULL && strcmp((*place)->name, name) < 0)
        place = &(*place)->next;

    node->next = *place;
    *place = node;
}

void removeElement(char *name, Node **head)
{
    Node **place = head;

    while (*place != NULL && strcmp((*place)->name, name) != 0)
        place = &(*place)->next;

    if (*place != NULL)
    {
        Node *old = *place;
        *place = old->next;
        free(old);
    }
}

void removeList(Node **head)
{
    while (*head != NULL)
    {
        Node *old = *head;
        *head = old->next;
        free(old);
    }
}

int main(void)
{
    Node *head = NULL;

    add("Tom", &head);
    add("Aline", &head);
    add("Sarah", &head);
    showList(head);
    printf("Count: %d\n", countItems(head));
    removeElement("Tom", &head);
    printf("After removal:\n");
    showList(head);
    removeList(&head);
    return 0;
}
