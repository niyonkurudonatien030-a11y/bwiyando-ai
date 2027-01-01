#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct node
{
    char name[64];
    struct node *next;
} Node;

void add_sorted(Node **head, const char *name)
{
    Node *n = malloc(sizeof *n), **p = head;
    if (!n)
        return;
    snprintf(n->name, sizeof n->name, "%s", name);
    while (*p && strcmp((*p)->name, name) < 0)
        p = &(*p)->next;
    n->next = *p;
    *p = n;
}

int save_list(const char *filename, Node *head)
{
    FILE *fp = fopen(filename, "w");
    if (!fp)
        return 0;
    while (head)
    {
        fprintf(fp, "%s\n", head->name);
        head = head->next;
    }
    return fclose(fp) == 0;
}

int load_list(const char *filename, Node **head)
{
    FILE *fp = fopen(filename, "r");
    char line[64];
    if (!fp)
        return 0;

    while (fgets(line, sizeof line, fp))
    {
        line[strcspn(line, "\n")] = '\0';
        add_sorted(head, line);
    }
    fclose(fp);
    return 1;
}

int main(void)
{
    Node *head = NULL, *p;
    add_sorted(&head, "Tom");
    add_sorted(&head, "Aline");
    if (!save_list("names.txt", head))
        puts("Save failed");
    while (head)
    {
        p = head;
        head = head->next;
        free(p);
    }
    if (!load_list("names.txt", &head))
        puts("Load failed");
    for (p = head; p; p = p->next)
        puts(p->name);
    while (head)
    {
        p = head;
        head = head->next;
        free(p);
    }
    return 0;
}
