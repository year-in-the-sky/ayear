// winGlob.h - minimaler Ersatz fuer <glob.h> und <wordexp.h> unter MinGW/Windows (ayear-Fork).
// Abgedeckt ist nur, was star-charter braucht: wordexp() ohne Expansion (ein Wort) und glob() mit
// Platzhaltern * und ? in der letzten Pfadkomponente, Treffer sortiert.

#ifndef WIN_GLOB_H
#define WIN_GLOB_H 1

#include <dirent.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { size_t we_wordc; char **we_wordv; } wordexp_t;
typedef struct { size_t gl_pathc; char **gl_pathv; } glob_t;

static int wordexp(const char *s, wordexp_t *w, int flags) {
    (void) flags;
    w->we_wordc = 1;
    w->we_wordv = (char **) malloc(sizeof(char *));
    if (!w->we_wordv) return 1;
    w->we_wordv[0] = strdup(s);
    return w->we_wordv[0] ? 0 : 1;
}

static void wordfree(wordexp_t *w) {
    for (size_t i = 0; i < w->we_wordc; i++) free(w->we_wordv[i]);
    free(w->we_wordv);
    w->we_wordc = 0;
}

static int win_glob_match(const char *p, const char *s) {
    if (*p == 0) return *s == 0;
    if (*p == '*') return win_glob_match(p + 1, s) || (*s && win_glob_match(p, s + 1));
    if (*s && (*p == '?' || *p == *s)) return win_glob_match(p + 1, s + 1);
    return 0;
}

static int win_glob_cmp(const void *a, const void *b) {
    return strcmp(*(char *const *) a, *(char *const *) b);
}

static int glob(const char *pattern, int flags, void *errfunc, glob_t *g) {
    (void) flags; (void) errfunc;
    g->gl_pathc = 0;
    g->gl_pathv = NULL;
    const char *slash = strrchr(pattern, '/');
    const char *bs = strrchr(pattern, '\\');
    if (bs && (!slash || bs > slash)) slash = bs;
    char dir[4096];
    const char *muster = pattern;
    if (slash) {
        size_t n = (size_t) (slash - pattern);
        if (n >= sizeof dir) return 1;
        memcpy(dir, pattern, n);
        dir[n] = 0;
        muster = slash + 1;
    } else strcpy(dir, ".");
    DIR *d = opendir(dir);
    if (!d) return 1;
    size_t cap = 0;
    struct dirent *e;
    while ((e = readdir(d)) != NULL) {
        if (!win_glob_match(muster, e->d_name)) continue;
        if (g->gl_pathc == cap) {
            cap = cap ? 2 * cap : 64;
            char **v = (char **) realloc(g->gl_pathv, cap * sizeof(char *));
            if (!v) break;
            g->gl_pathv = v;
        }
        size_t len = strlen(dir) + strlen(e->d_name) + 2;
        char *p = (char *) malloc(len);
        if (!p) break;
        snprintf(p, len, "%s/%s", dir, e->d_name);
        g->gl_pathv[g->gl_pathc++] = p;
    }
    closedir(d);
    if (g->gl_pathc == 0) return 3;    /* GLOB_NOMATCH */
    qsort(g->gl_pathv, g->gl_pathc, sizeof(char *), win_glob_cmp);
    return 0;
}

static void globfree(glob_t *g) {
    for (size_t i = 0; i < g->gl_pathc; i++) free(g->gl_pathv[i]);
    free(g->gl_pathv);
    g->gl_pathc = 0;
}

#endif
