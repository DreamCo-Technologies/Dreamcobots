#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    char level[64];
    int count;
} Entry;

int cmp_entry(const void *a, const void *b) {
    return strcmp(((const Entry *)a)->level, ((const Entry *)b)->level);
}

int main(void) {
    Entry entries[128];
    int n = 0;
    char line[1024];

    while (fgets(line, sizeof(line), stdin)) {
        if (line[0] == '[') {
            char *end = strchr(line + 1, ']');
            if (end && (end - (line + 1)) < 63) {
                char lvl[64];
                size_t len = (size_t)(end - (line + 1));
                memcpy(lvl, line + 1, len);
                lvl[len] = '\0';

                int found = 0;
                for (int i = 0; i < n; i++) {
                    if (strcmp(entries[i].level, lvl) == 0) {
                        entries[i].count++;
                        found = 1;
                        break;
                    }
                }
                if (!found && n < 128) {
                    strcpy(entries[n].level, lvl);
                    entries[n].count = 1;
                    n++;
                }
            }
        }
    }

    qsort(entries, (size_t)n, sizeof(Entry), cmp_entry);
    for (int i = 0; i < n; i++) {
        printf("%s:%d\n", entries[i].level, entries[i].count);
    }
    return 0;
}
