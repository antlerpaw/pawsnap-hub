/*
 * PawNU - original core utilities by Antler & Paw Labs.
 *
 * One multicall binary: run it as `pawnu <tool> ...` or through
 * symlinks named after the tools (cat, ls, cp, ...).
 *
 * This is clean-room code written for this project. It is not a
 * copy of GNU coreutils or any other implementation; behaviour
 * follows the familiar POSIX-ish command line conventions only.
 * Only POSIX file and process syscalls are used.
 */
#define _POSIX_C_SOURCE 200809L
#define _DEFAULT_SOURCE

#include <ctype.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>
#include <utime.h>

#define PAWNU_VERSION "0.1.0"

static const char *g_tool = "pawnu";

static void err_msg(const char *what)
{
    fprintf(stderr, "pawnu: %s: %s: %s\n", g_tool, what, strerror(errno));
}

static void err_plain(const char *what)
{
    fprintf(stderr, "pawnu: %s: %s\n", g_tool, what);
}

static int usage_error(const char *usage)
{
    fprintf(stderr, "usage: %s %s\n", g_tool, usage);
    return 2;
}

/* Returns 1 if --help/--version was handled, else 0. */
static int help_or_version(int argc, char **argv, const char *usage)
{
    if (argc == 2 && strcmp(argv[1], "--help") == 0) {
        printf("usage: %s %s\n", g_tool, usage);
        printf("PawNU %s - original core utilities by Antler & Paw Labs.\n",
               PAWNU_VERSION);
        return 1;
    }
    if (argc == 2 && strcmp(argv[1], "--version") == 0) {
        printf("%s (PawNU) %s\n", g_tool, PAWNU_VERSION);
        return 1;
    }
    return 0;
}

static char *xstrdup(const char *s)
{
    char *p = strdup(s);
    if (!p) {
        err_plain("out of memory");
        exit(1);
    }
    return p;
}

static void *xmalloc(size_t n)
{
    void *p = malloc(n ? n : 1);
    if (!p) {
        err_plain("out of memory");
        exit(1);
    }
    return p;
}

static void *xrealloc(void *p, size_t n)
{
    void *q = realloc(p, n ? n : 1);
    if (!q) {
        err_plain("out of memory");
        exit(1);
    }
    return q;
}

/* Join dir + name with exactly one slash. Caller frees. */
static char *join_path(const char *dir, const char *name)
{
    size_t dl = strlen(dir), nl = strlen(name);
    bool slash = dl > 0 && dir[dl - 1] == '/';
    char *out = xmalloc(dl + nl + (slash ? 1 : 2));
    memcpy(out, dir, dl);
    if (!slash)
        out[dl++] = '/';
    memcpy(out + dl, name, nl + 1);
    return out;
}

/* Last component of a path, ignoring trailing slashes. Caller frees. */
static char *base_name(const char *path)
{
    size_t len = strlen(path);
    while (len > 1 && path[len - 1] == '/')
        len--;
    const char *slash = NULL;
    for (size_t i = 0; i < len; i++)
        if (path[i] == '/')
            slash = path + i;
    const char *start = slash ? slash + 1 : path;
    size_t n = len - (size_t)(start - path);
    if (n == 0)
        return xstrdup("/");
    char *out = xmalloc(n + 1);
    memcpy(out, start, n);
    out[n] = '\0';
    return out;
}

static bool is_dir_path(const char *path)
{
    struct stat st;
    return stat(path, &st) == 0 && S_ISDIR(st.st_mode);
}

/* Stream all of in_fd to out_fd. Returns 0 or -1 with errno set. */
static int copy_stream(int in_fd, int out_fd)
{
    char buf[65536];
    for (;;) {
        ssize_t r = read(in_fd, buf, sizeof buf);
        if (r < 0) {
            if (errno == EINTR)
                continue;
            return -1;
        }
        if (r == 0)
            return 0;
        ssize_t off = 0;
        while (off < r) {
            ssize_t w = write(out_fd, buf + off, (size_t)(r - off));
            if (w < 0) {
                if (errno == EINTR)
                    continue;
                return -1;
            }
            off += w;
        }
    }
}

/* Read a whole stream into memory. Caller frees. NULL on error. */
static char *read_all(int fd, size_t *out_len)
{
    size_t cap = 65536, len = 0;
    char *buf = xmalloc(cap);
    for (;;) {
        if (len == cap) {
            cap *= 2;
            buf = xrealloc(buf, cap);
        }
        ssize_t r = read(fd, buf + len, cap - len);
        if (r < 0) {
            if (errno == EINTR)
                continue;
            free(buf);
            return NULL;
        }
        if (r == 0)
            break;
        len += (size_t)r;
    }
    *out_len = len;
    return buf;
}

/* ---------------- cat ---------------- */

static int tool_cat(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[FILE...]"))
        return 0;
    int status = 0;
    bool any = false;
    bool no_more_flags = false;
    for (int i = 1; i < argc; i++) {
        const char *path = argv[i];
        if (!no_more_flags && strcmp(path, "--") == 0) {
            no_more_flags = true;
            continue;
        }
        any = true;
        if (!no_more_flags && path[0] == '-' && path[1] != '\0') {
            fprintf(stderr, "pawnu: cat: unknown option: %s\n", path);
            return 2;
        }
        if (strcmp(path, "-") == 0) {
            if (copy_stream(STDIN_FILENO, STDOUT_FILENO) < 0) {
                err_msg("standard input");
                status = 1;
            }
            continue;
        }
        int fd = open(path, O_RDONLY);
        if (fd < 0) {
            err_msg(path);
            status = 1;
            continue;
        }
        if (copy_stream(fd, STDOUT_FILENO) < 0) {
            err_msg(path);
            status = 1;
        }
        close(fd);
    }
    if (!any && copy_stream(STDIN_FILENO, STDOUT_FILENO) < 0) {
        err_msg("standard input");
        status = 1;
    }
    return status;
}

/* ---------------- echo ---------------- */

static int tool_echo(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-n] [-e] [STRING...]"))
        return 0;
    bool newline = true, escapes = false;
    int i = 1;
    while (i < argc && argv[i][0] == '-' && argv[i][1] != '\0') {
        bool ok = true;
        for (const char *p = argv[i] + 1; *p; p++) {
            if (*p == 'n')
                newline = false;
            else if (*p == 'e')
                escapes = true;
            else if (*p == 'E')
                escapes = false;
            else
                ok = false;
        }
        if (!ok)
            break;
        i++;
    }
    for (int j = i; j < argc; j++) {
        if (j > i)
            putchar(' ');
        if (!escapes) {
            fputs(argv[j], stdout);
            continue;
        }
        for (const char *p = argv[j]; *p; p++) {
            if (*p == '\\' && p[1]) {
                p++;
                switch (*p) {
                case 'n': putchar('\n'); break;
                case 't': putchar('\t'); break;
                case 'r': putchar('\r'); break;
                case '\\': putchar('\\'); break;
                case '0': putchar('\0'); break;
                default: putchar('\\'); putchar(*p); break;
                }
            } else {
                putchar(*p);
            }
        }
    }
    if (newline)
        putchar('\n');
    return fflush(stdout) == 0 ? 0 : 1;
}

/* ---------------- pwd ---------------- */

static int tool_pwd(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-L|-P]"))
        return 0;
    bool logical = true;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "-L") == 0)
            logical = true;
        else if (strcmp(argv[i], "-P") == 0)
            logical = false;
        else
            return usage_error("[-L|-P]");
    }
    if (logical) {
        const char *pwd = getenv("PWD");
        struct stat a, b;
        if (pwd && pwd[0] == '/' && stat(pwd, &a) == 0 &&
            stat(".", &b) == 0 && a.st_ino == b.st_ino &&
            a.st_dev == b.st_dev) {
            puts(pwd);
            return 0;
        }
    }
    char cwd[PATH_MAX];
    if (!getcwd(cwd, sizeof cwd)) {
        err_msg("getcwd");
        return 1;
    }
    puts(cwd);
    return 0;
}

/* ---------------- ls ---------------- */

static int cmp_str(const void *a, const void *b)
{
    return strcmp(*(char *const *)a, *(char *const *)b);
}

static void mode_string(mode_t m, char out[11])
{
    out[0] = S_ISDIR(m) ? 'd' : S_ISLNK(m) ? 'l' : S_ISCHR(m) ? 'c'
             : S_ISBLK(m) ? 'b' : S_ISFIFO(m) ? 'p' : S_ISSOCK(m) ? 's' : '-';
    const char *rwx = "rwxrwxrwx";
    for (int i = 0; i < 9; i++)
        out[1 + i] = (m & (1u << (8 - i))) ? rwx[i] : '-';
    out[10] = '\0';
}

static void ls_print_entry(const char *dir, const char *name, bool long_fmt,
                           bool classify)
{
    char suffix = '\0';
    if (long_fmt || classify) {
        char *full = dir ? join_path(dir, name) : xstrdup(name);
        struct stat st;
        if (lstat(full, &st) == 0) {
            if (classify) {
                if (S_ISDIR(st.st_mode))
                    suffix = '/';
                else if (S_ISLNK(st.st_mode))
                    suffix = '@';
                else if (st.st_mode & 0111)
                    suffix = '*';
            }
            if (long_fmt) {
                char ms[11];
                mode_string(st.st_mode, ms);
                printf("%s %8lld ", ms, (long long)st.st_size);
            }
        }
        free(full);
    }
    printf("%s", name);
    if (suffix)
        putchar(suffix);
    putchar('\n');
}

static int ls_dir(const char *path, bool all, bool long_fmt, bool classify)
{
    DIR *d = opendir(path);
    if (!d) {
        err_msg(path);
        return 1;
    }
    size_t cap = 64, n = 0;
    char **names = xmalloc(cap * sizeof *names);
    struct dirent *de;
    while ((de = readdir(d)) != NULL) {
        if (!all && de->d_name[0] == '.')
            continue;
        if (n == cap) {
            cap *= 2;
            names = xrealloc(names, cap * sizeof *names);
        }
        names[n++] = xstrdup(de->d_name);
    }
    closedir(d);
    qsort(names, n, sizeof *names, cmp_str);
    for (size_t i = 0; i < n; i++) {
        ls_print_entry(path, names[i], long_fmt, classify);
        free(names[i]);
    }
    free(names);
    return 0;
}

static int tool_ls(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-a] [-l] [-1] [-F] [PATH...]"))
        return 0;
    bool all = false, long_fmt = false, classify = false;
    const char **paths = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    int npaths = 0;
    bool no_more_flags = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more_flags && strcmp(a, "--") == 0) {
            no_more_flags = true;
        } else if (!no_more_flags && a[0] == '-' && a[1] != '\0') {
            for (const char *p = a + 1; *p; p++) {
                if (*p == 'a')
                    all = true;
                else if (*p == 'l')
                    long_fmt = true;
                else if (*p == '1')
                    ; /* one per line is our only layout */
                else if (*p == 'F')
                    classify = true;
                else {
                    fprintf(stderr, "pawnu: ls: unknown option: -%c\n", *p);
                    free(paths);
                    return 2;
                }
            }
        } else {
            paths[npaths++] = a;
        }
    }
    if (npaths == 0)
        paths[npaths++] = ".";

    int status = 0;
    /* Plain files first, then each directory. */
    int ndirs = 0;
    for (int i = 0; i < npaths; i++) {
        struct stat st;
        if (stat(paths[i], &st) < 0) {
            err_msg(paths[i]);
            status = 1;
        } else if (S_ISDIR(st.st_mode)) {
            ndirs++;
        } else {
            ls_print_entry(NULL, paths[i], long_fmt, classify);
        }
    }
    bool printed_block = false;
    for (int i = 0; i < npaths; i++) {
        if (!is_dir_path(paths[i]))
            continue;
        if (npaths > 1) {
            if (printed_block)
                putchar('\n');
            printf("%s:\n", paths[i]);
        }
        printed_block = true;
        if (ls_dir(paths[i], all, long_fmt, classify) != 0)
            status = 1;
        (void)ndirs;
    }
    free(paths);
    return status;
}

/* ---------------- shared copy / remove machinery ---------------- */

static int copy_any(const char *src, const char *dst, bool recursive,
                    bool verbose);
static int remove_any(const char *path, bool recursive, bool force);

static int copy_regular(const char *src, const char *dst, mode_t mode)
{
    struct stat sst, dst_st;
    if (stat(src, &sst) == 0 && stat(dst, &dst_st) == 0 &&
        sst.st_ino == dst_st.st_ino && sst.st_dev == dst_st.st_dev) {
        fprintf(stderr, "pawnu: %s: '%s' and '%s' are the same file\n",
                g_tool, src, dst);
        return 1;
    }
    int in = open(src, O_RDONLY);
    if (in < 0) {
        err_msg(src);
        return 1;
    }
    int out = open(dst, O_WRONLY | O_CREAT | O_TRUNC, 0600);
    if (out < 0) {
        err_msg(dst);
        close(in);
        return 1;
    }
    int rc = copy_stream(in, out);
    if (rc < 0)
        err_msg(dst);
    if (fchmod(out, mode & 07777) < 0 && rc == 0) {
        err_msg(dst);
        rc = -1;
    }
    close(in);
    if (close(out) < 0 && rc == 0) {
        err_msg(dst);
        rc = -1;
    }
    return rc == 0 ? 0 : 1;
}

static int copy_any(const char *src, const char *dst, bool recursive,
                    bool verbose)
{
    struct stat st;
    if (lstat(src, &st) < 0) {
        err_msg(src);
        return 1;
    }
    if (S_ISLNK(st.st_mode)) {
        char target[PATH_MAX];
        ssize_t n = readlink(src, target, sizeof target - 1);
        if (n < 0) {
            err_msg(src);
            return 1;
        }
        target[n] = '\0';
        struct stat dst_st;
        if (lstat(dst, &dst_st) == 0 && !S_ISDIR(dst_st.st_mode))
            unlink(dst);
        if (symlink(target, dst) < 0) {
            err_msg(dst);
            return 1;
        }
        if (verbose)
            printf("'%s' -> '%s'\n", src, dst);
        return 0;
    }
    if (S_ISDIR(st.st_mode)) {
        if (!recursive) {
            fprintf(stderr, "pawnu: %s: -r not specified; omitting directory '%s'\n",
                    g_tool, src);
            return 1;
        }
        struct stat dst_st;
        if (stat(dst, &dst_st) < 0) {
            if (mkdir(dst, st.st_mode & 07777) < 0) {
                err_msg(dst);
                return 1;
            }
        } else if (!S_ISDIR(dst_st.st_mode)) {
            fprintf(stderr, "pawnu: %s: cannot overwrite non-directory '%s' with directory '%s'\n",
                    g_tool, dst, src);
            return 1;
        }
        if (verbose)
            printf("'%s' -> '%s'\n", src, dst);
        DIR *d = opendir(src);
        if (!d) {
            err_msg(src);
            return 1;
        }
        int status = 0;
        struct dirent *de;
        while ((de = readdir(d)) != NULL) {
            if (strcmp(de->d_name, ".") == 0 || strcmp(de->d_name, "..") == 0)
                continue;
            char *s = join_path(src, de->d_name);
            char *t = join_path(dst, de->d_name);
            if (copy_any(s, t, recursive, verbose) != 0)
                status = 1;
            free(s);
            free(t);
        }
        closedir(d);
        return status;
    }
    if (!S_ISREG(st.st_mode)) {
        fprintf(stderr, "pawnu: %s: '%s' is not a regular file, directory or symlink\n",
                g_tool, src);
        return 1;
    }
    if (copy_regular(src, dst, st.st_mode) != 0)
        return 1;
    if (verbose)
        printf("'%s' -> '%s'\n", src, dst);
    return 0;
}

static int remove_any(const char *path, bool recursive, bool force)
{
    struct stat st;
    if (lstat(path, &st) < 0) {
        if (force && errno == ENOENT)
            return 0;
        err_msg(path);
        return 1;
    }
    if (S_ISDIR(st.st_mode)) {
        if (!recursive) {
            fprintf(stderr, "pawnu: %s: cannot remove '%s': Is a directory\n",
                    g_tool, path);
            return 1;
        }
        DIR *d = opendir(path);
        if (!d) {
            err_msg(path);
            return 1;
        }
        int status = 0;
        struct dirent *de;
        while ((de = readdir(d)) != NULL) {
            if (strcmp(de->d_name, ".") == 0 || strcmp(de->d_name, "..") == 0)
                continue;
            char *child = join_path(path, de->d_name);
            if (remove_any(child, recursive, force) != 0)
                status = 1;
            free(child);
        }
        closedir(d);
        if (rmdir(path) < 0) {
            err_msg(path);
            return 1;
        }
        return status;
    }
    if (unlink(path) < 0) {
        err_msg(path);
        return 1;
    }
    return 0;
}

/* True when dst (existing or not) sits inside src directory. */
static bool dst_inside_src(const char *src, const char *dst)
{
    char *rsrc = realpath(src, NULL);
    if (!rsrc)
        return false;
    char *rdst = realpath(dst, NULL);
    if (!rdst) {
        char *copy = xstrdup(dst);
        char *slash = strrchr(copy, '/');
        const char *parent = ".";
        const char *leaf = copy;
        if (slash) {
            *slash = '\0';
            parent = copy[0] ? copy : "/";
            leaf = slash + 1;
        }
        char *rparent = realpath(parent, NULL);
        if (rparent) {
            rdst = join_path(rparent, leaf);
            free(rparent);
        }
        free(copy);
    }
    bool inside = false;
    if (rdst) {
        size_t n = strlen(rsrc);
        inside = strncmp(rdst, rsrc, n) == 0 && rdst[n] == '/';
    }
    free(rsrc);
    free(rdst);
    return inside;
}

/* ---------------- cp / mv ---------------- */

struct operands {
    const char **items;
    int n;
};

static int collect_operands(int argc, char **argv, const char *flags,
                            bool *flag_out, struct operands *ops)
{
    /* flags: string of boolean flag letters; flag_out parallel array. */
    ops->items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops->n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0) {
            no_more = true;
        } else if (!no_more && a[0] == '-' && a[1] != '\0') {
            for (const char *p = a + 1; *p; p++) {
                const char *hit = strchr(flags, *p);
                if (!hit) {
                    fprintf(stderr, "pawnu: %s: unknown option: -%c\n",
                            g_tool, *p);
                    return -1;
                }
                flag_out[hit - flags] = true;
            }
        } else {
            ops->items[ops->n++] = a;
        }
    }
    return 0;
}

static int tool_cp(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-r] [-v] SOURCE... DEST"))
        return 0;
    bool fl[3] = {false, false, false}; /* r R v */
    struct operands ops;
    if (collect_operands(argc, argv, "rRv", fl, &ops) < 0) {
        free(ops.items);
        return 2;
    }
    bool recursive = fl[0] || fl[1], verbose = fl[2];
    if (ops.n < 2) {
        free(ops.items);
        return usage_error("[-r] [-v] SOURCE... DEST");
    }
    const char *dest = ops.items[ops.n - 1];
    bool dest_is_dir = is_dir_path(dest);
    if (ops.n > 2 && !dest_is_dir) {
        fprintf(stderr, "pawnu: cp: target '%s' is not a directory\n", dest);
        free(ops.items);
        return 1;
    }
    int status = 0;
    for (int i = 0; i < ops.n - 1; i++) {
        const char *src = ops.items[i];
        char *target;
        if (dest_is_dir) {
            char *bn = base_name(src);
            target = join_path(dest, bn);
            free(bn);
        } else {
            target = xstrdup(dest);
        }
        struct stat st;
        if (lstat(src, &st) == 0 && S_ISDIR(st.st_mode) && recursive &&
            dst_inside_src(src, target)) {
            fprintf(stderr, "pawnu: cp: cannot copy a directory, '%s', into itself, '%s'\n",
                    src, target);
            status = 1;
        } else if (copy_any(src, target, recursive, verbose) != 0) {
            status = 1;
        }
        free(target);
    }
    free(ops.items);
    return status;
}

static int tool_mv(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-v] [-n] SOURCE... DEST"))
        return 0;
    bool fl[3] = {false, false, false}; /* v n f */
    struct operands ops;
    if (collect_operands(argc, argv, "vnf", fl, &ops) < 0) {
        free(ops.items);
        return 2;
    }
    bool verbose = fl[0], no_clobber = fl[1];
    if (ops.n < 2) {
        free(ops.items);
        return usage_error("[-v] [-n] SOURCE... DEST");
    }
    const char *dest = ops.items[ops.n - 1];
    bool dest_is_dir = is_dir_path(dest);
    if (ops.n > 2 && !dest_is_dir) {
        fprintf(stderr, "pawnu: mv: target '%s' is not a directory\n", dest);
        free(ops.items);
        return 1;
    }
    int status = 0;
    for (int i = 0; i < ops.n - 1; i++) {
        const char *src = ops.items[i];
        char *target;
        if (dest_is_dir) {
            char *bn = base_name(src);
            target = join_path(dest, bn);
            free(bn);
        } else {
            target = xstrdup(dest);
        }
        struct stat sst, tst;
        if (lstat(src, &sst) < 0) {
            err_msg(src);
            status = 1;
            free(target);
            continue;
        }
        if (lstat(target, &tst) == 0) {
            if (sst.st_ino == tst.st_ino && sst.st_dev == tst.st_dev) {
                fprintf(stderr, "pawnu: mv: '%s' and '%s' are the same file\n",
                        src, target);
                status = 1;
                free(target);
                continue;
            }
            if (no_clobber) {
                free(target);
                continue;
            }
        }
        if (rename(src, target) == 0) {
            if (verbose)
                printf("'%s' -> '%s'\n", src, target);
        } else if (errno == EXDEV) {
            /* Different filesystem: copy, then remove the source. */
            if (copy_any(src, target, true, verbose) == 0) {
                if (remove_any(src, true, false) != 0)
                    status = 1;
            } else {
                status = 1;
            }
        } else {
            err_msg(src);
            status = 1;
        }
        free(target);
    }
    free(ops.items);
    return status;
}

/* ---------------- rm / mkdir / touch ---------------- */

static int tool_rm(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-r] [-f] FILE..."))
        return 0;
    bool fl[4] = {false, false, false, false}; /* r R f v */
    struct operands ops;
    if (collect_operands(argc, argv, "rRfv", fl, &ops) < 0) {
        free(ops.items);
        return 2;
    }
    bool recursive = fl[0] || fl[1], force = fl[2];
    if (ops.n < 1) {
        free(ops.items);
        if (force)
            return 0;
        return usage_error("[-r] [-f] FILE...");
    }
    int status = 0;
    for (int i = 0; i < ops.n; i++) {
        const char *path = ops.items[i];
        if (strcmp(path, "/") == 0 || strcmp(path, ".") == 0 ||
            strcmp(path, "..") == 0) {
            fprintf(stderr, "pawnu: rm: refusing to remove '%s'\n", path);
            status = 1;
            continue;
        }
        if (remove_any(path, recursive, force) != 0)
            status = 1;
        else if (fl[3])
            printf("removed '%s'\n", path);
    }
    free(ops.items);
    return status;
}

static int mkdir_p(const char *path)
{
    char *copy = xstrdup(path);
    size_t len = strlen(copy);
    while (len > 1 && copy[len - 1] == '/')
        copy[--len] = '\0';
    for (size_t i = 1; i <= len; i++) {
        if (copy[i] == '/' || copy[i] == '\0') {
            char saved = copy[i];
            copy[i] = '\0';
            if (mkdir(copy, 0777) < 0 && errno != EEXIST) {
                err_msg(copy);
                free(copy);
                return 1;
            }
            copy[i] = saved;
        }
    }
    free(copy);
    if (!is_dir_path(path)) {
        fprintf(stderr, "pawnu: mkdir: '%s' exists and is not a directory\n",
                path);
        return 1;
    }
    return 0;
}

static int tool_mkdir(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-p] [-v] DIRECTORY..."))
        return 0;
    bool fl[2] = {false, false}; /* p v */
    struct operands ops;
    if (collect_operands(argc, argv, "pv", fl, &ops) < 0) {
        free(ops.items);
        return 2;
    }
    if (ops.n < 1) {
        free(ops.items);
        return usage_error("[-p] [-v] DIRECTORY...");
    }
    int status = 0;
    for (int i = 0; i < ops.n; i++) {
        int rc;
        if (fl[0]) {
            rc = mkdir_p(ops.items[i]);
        } else if (mkdir(ops.items[i], 0777) < 0) {
            err_msg(ops.items[i]);
            rc = 1;
        } else {
            rc = 0;
        }
        if (rc != 0)
            status = 1;
        else if (fl[1])
            printf("mkdir: created directory '%s'\n", ops.items[i]);
    }
    free(ops.items);
    return status;
}

static int tool_touch(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-c] [-a] [-m] FILE..."))
        return 0;
    bool fl[3] = {false, false, false}; /* c a m */
    struct operands ops;
    if (collect_operands(argc, argv, "cam", fl, &ops) < 0) {
        free(ops.items);
        return 2;
    }
    if (ops.n < 1) {
        free(ops.items);
        return usage_error("[-c] [-a] [-m] FILE...");
    }
    bool no_create = fl[0];
    bool only_atime = fl[1] && !fl[2];
    bool only_mtime = fl[2] && !fl[1];
    int status = 0;
    for (int i = 0; i < ops.n; i++) {
        const char *path = ops.items[i];
        struct stat st;
        if (stat(path, &st) < 0) {
            if (no_create)
                continue;
            int fd = open(path, O_WRONLY | O_CREAT, 0666);
            if (fd < 0) {
                err_msg(path);
                status = 1;
                continue;
            }
            close(fd);
        }
        struct timespec times[2];
        times[0].tv_sec = 0;
        times[0].tv_nsec = only_mtime ? UTIME_OMIT : UTIME_NOW;
        times[1].tv_sec = 0;
        times[1].tv_nsec = only_atime ? UTIME_OMIT : UTIME_NOW;
        if (utimensat(AT_FDCWD, path, times, 0) < 0) {
            err_msg(path);
            status = 1;
        }
    }
    free(ops.items);
    return status;
}

/* ---------------- head / tail ---------------- */

struct slice_opts {
    long long count; /* lines or bytes; sign matters, see head/tail */
    bool bytes;
    bool from_start; /* tail -n +K */
    const char **files;
    int nfiles;
};

/* Parse head/tail options. Returns 0, or 2 on usage error. */
static int parse_slice(int argc, char **argv, struct slice_opts *o)
{
    o->count = 10;
    o->bytes = false;
    o->from_start = false;
    o->files = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    o->nfiles = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0) {
            no_more = true;
            continue;
        }
        if (!no_more && a[0] == '-' && a[1] != '\0' &&
            strcmp(a, "-") != 0) {
            const char *num = NULL;
            if (a[1] == 'n' || a[1] == 'c') {
                o->bytes = a[1] == 'c';
                if (a[2] != '\0')
                    num = a + 2;
                else if (i + 1 < argc)
                    num = argv[++i];
                else {
                    fprintf(stderr, "pawnu: %s: option requires an argument: -%c\n",
                            g_tool, a[1]);
                    return 2;
                }
            } else if (isdigit((unsigned char)a[1])) {
                o->bytes = false;
                num = a + 1;
            } else {
                fprintf(stderr, "pawnu: %s: unknown option: %s\n", g_tool, a);
                return 2;
            }
            char *end = NULL;
            errno = 0;
            long long v = strtoll(num, &end, 10);
            if (errno || end == num || *end != '\0') {
                fprintf(stderr, "pawnu: %s: invalid number: '%s'\n",
                        g_tool, num);
                return 2;
            }
            o->from_start = num[0] == '+';
            o->count = v;
        } else {
            o->files[o->nfiles++] = a;
        }
    }
    return 0;
}

/* Byte offsets of the start of each line; count includes a final
 * partial line without a newline. Caller frees the array. */
static size_t *line_starts(const char *buf, size_t len, size_t *out_n)
{
    size_t cap = 64, n = 0;
    size_t *starts = xmalloc(cap * sizeof *starts);
    if (len > 0)
        starts[n++] = 0;
    for (size_t i = 0; i < len; i++) {
        if (buf[i] == '\n' && i + 1 < len) {
            if (n == cap) {
                cap *= 2;
                starts = xrealloc(starts, cap * sizeof *starts);
            }
            starts[n++] = i + 1;
        }
    }
    *out_n = n;
    return starts;
}

static void emit(const char *buf, size_t len)
{
    if (len)
        fwrite(buf, 1, len, stdout);
}

static int slice_one(const char *path, const struct slice_opts *o, bool is_head,
                     bool header, bool *first_block)
{
    int fd;
    const char *label = path;
    if (!path || strcmp(path, "-") == 0) {
        fd = STDIN_FILENO;
        label = "standard input";
    } else {
        fd = open(path, O_RDONLY);
        if (fd < 0) {
            err_msg(path);
            return 1;
        }
    }
    size_t len = 0;
    char *buf = read_all(fd, &len);
    if (fd != STDIN_FILENO)
        close(fd);
    if (!buf) {
        err_msg(label);
        return 1;
    }
    if (header) {
        if (!*first_block)
            putchar('\n');
        printf("==> %s <==\n", label);
    }
    *first_block = false;

    if (o->bytes) {
        long long c = o->count;
        if (is_head) {
            size_t n = c >= 0 ? (size_t)c
                              : (len > (size_t)(-c) ? len - (size_t)(-c) : 0);
            if (n > len)
                n = len;
            emit(buf, n);
        } else if (o->from_start) {
            size_t start = c > 1 ? (size_t)(c - 1) : 0;
            if (start < len)
                emit(buf + start, len - start);
        } else {
            size_t n = c > 0 ? (size_t)c : 0;
            if (n > len)
                n = len;
            emit(buf + (len - n), n);
        }
        free(buf);
        return 0;
    }

    size_t nlines = 0;
    size_t *starts = line_starts(buf, len, &nlines);
    long long c = o->count;
    if (is_head) {
        size_t keep;
        if (c >= 0)
            keep = (size_t)c < nlines ? (size_t)c : nlines;
        else
            keep = nlines > (size_t)(-c) ? nlines - (size_t)(-c) : 0;
        size_t end = keep >= nlines ? len : starts[keep];
        emit(buf, end);
    } else if (o->from_start) {
        size_t start_line = c > 1 ? (size_t)(c - 1) : 0;
        if (start_line < nlines)
            emit(buf + starts[start_line], len - starts[start_line]);
    } else {
        size_t keep = c > 0 ? (size_t)c : 0;
        if (keep > nlines)
            keep = nlines;
        size_t start = keep == 0 ? len : starts[nlines - keep];
        emit(buf + start, len - start);
    }
    free(starts);
    free(buf);
    return 0;
}

static int tool_head_tail(int argc, char **argv, bool is_head)
{
    const char *usage = "[-n LINES] [-c BYTES] [FILE...]";
    if (help_or_version(argc, argv, usage))
        return 0;
    struct slice_opts o;
    if (parse_slice(argc, argv, &o) != 0) {
        free(o.files);
        return 2;
    }
    int status = 0;
    bool first = true;
    if (o.nfiles == 0) {
        status = slice_one(NULL, &o, is_head, false, &first);
    } else {
        for (int i = 0; i < o.nfiles; i++)
            if (slice_one(o.files[i], &o, is_head, o.nfiles > 1, &first) != 0)
                status = 1;
    }
    free(o.files);
    if (fflush(stdout) != 0)
        status = 1;
    return status;
}

static int tool_head(int argc, char **argv)
{
    return tool_head_tail(argc, argv, true);
}

static int tool_tail(int argc, char **argv)
{
    return tool_head_tail(argc, argv, false);
}

/* ---------------- wc ---------------- */

struct counts {
    long long lines, words, bytes, chars;
};

static int wc_stream(int fd, struct counts *c)
{
    char buf[65536];
    bool in_word = false;
    for (;;) {
        ssize_t r = read(fd, buf, sizeof buf);
        if (r < 0) {
            if (errno == EINTR)
                continue;
            return -1;
        }
        if (r == 0)
            return 0;
        for (ssize_t i = 0; i < r; i++) {
            unsigned char ch = (unsigned char)buf[i];
            c->bytes++;
            if ((ch & 0xC0) != 0x80)
                c->chars++; /* UTF-8 code point start */
            if (ch == '\n')
                c->lines++;
            if (isspace(ch)) {
                in_word = false;
            } else if (!in_word) {
                in_word = true;
                c->words++;
            }
        }
    }
}

static void wc_print(const struct counts *c, bool l, bool w, bool b, bool m,
                     const char *name)
{
    bool first = true;
    long long vals[4] = {c->lines, c->words, c->chars, c->bytes};
    bool show[4] = {l, w, m, b};
    for (int i = 0; i < 4; i++) {
        if (!show[i])
            continue;
        printf(first ? "%7lld" : " %7lld", vals[i]);
        first = false;
    }
    if (name)
        printf(" %s", name);
    putchar('\n');
}

static int tool_wc(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-l] [-w] [-c] [-m] [FILE...]"))
        return 0;
    bool fl[4] = {false, false, false, false}; /* l w c m */
    struct operands ops;
    if (collect_operands(argc, argv, "lwcm", fl, &ops) < 0) {
        free(ops.items);
        return 2;
    }
    bool any_flag = fl[0] || fl[1] || fl[2] || fl[3];
    bool show_l = any_flag ? fl[0] : true;
    bool show_w = any_flag ? fl[1] : true;
    bool show_c = any_flag ? fl[2] : true;
    bool show_m = any_flag ? fl[3] : false;

    int status = 0;
    struct counts total = {0, 0, 0, 0};
    if (ops.n == 0) {
        struct counts c = {0, 0, 0, 0};
        if (wc_stream(STDIN_FILENO, &c) < 0) {
            err_msg("standard input");
            status = 1;
        } else {
            wc_print(&c, show_l, show_w, show_c, show_m, NULL);
        }
    }
    for (int i = 0; i < ops.n; i++) {
        const char *path = ops.items[i];
        struct counts c = {0, 0, 0, 0};
        if (strcmp(path, "-") == 0) {
            if (wc_stream(STDIN_FILENO, &c) < 0) {
                err_msg("standard input");
                status = 1;
                continue;
            }
        } else {
            int fd = open(path, O_RDONLY);
            if (fd < 0) {
                err_msg(path);
                status = 1;
                continue;
            }
            int rc = wc_stream(fd, &c);
            close(fd);
            if (rc < 0) {
                err_msg(path);
                status = 1;
                continue;
            }
        }
        wc_print(&c, show_l, show_w, show_c, show_m, path);
        total.lines += c.lines;
        total.words += c.words;
        total.bytes += c.bytes;
        total.chars += c.chars;
    }
    if (ops.n > 1)
        wc_print(&total, show_l, show_w, show_c, show_m, "total");
    free(ops.items);
    return status;
}

/* ---------------- dispatch ---------------- */

struct tool {
    const char *name;
    int (*run)(int argc, char **argv);
};

static const struct tool TOOLS[] = {
    {"cat", tool_cat},     {"ls", tool_ls},       {"cp", tool_cp},
    {"mv", tool_mv},       {"rm", tool_rm},       {"mkdir", tool_mkdir},
    {"echo", tool_echo},   {"pwd", tool_pwd},     {"touch", tool_touch},
    {"head", tool_head},   {"tail", tool_tail},   {"wc", tool_wc},
};

static const struct tool *find_tool(const char *name)
{
    for (size_t i = 0; i < sizeof TOOLS / sizeof TOOLS[0]; i++)
        if (strcmp(TOOLS[i].name, name) == 0)
            return &TOOLS[i];
    return NULL;
}

static int pawnu_main(int argc, char **argv)
{
    if (argc < 2 || strcmp(argv[1], "--help") == 0 ||
        strcmp(argv[1], "-h") == 0) {
        printf("PawNU %s - original core utilities by Antler & Paw Labs.\n",
               PAWNU_VERSION);
        printf("usage: pawnu TOOL [ARGS...]\n       pawnu --list\n");
        printf("tools:");
        for (size_t i = 0; i < sizeof TOOLS / sizeof TOOLS[0]; i++)
            printf(" %s", TOOLS[i].name);
        printf("\nEach tool also runs under its own name via a symlink.\n");
        return argc < 2 ? 2 : 0;
    }
    if (strcmp(argv[1], "--version") == 0) {
        printf("pawnu %s\n", PAWNU_VERSION);
        return 0;
    }
    if (strcmp(argv[1], "--list") == 0) {
        for (size_t i = 0; i < sizeof TOOLS / sizeof TOOLS[0]; i++)
            puts(TOOLS[i].name);
        return 0;
    }
    const struct tool *t = find_tool(argv[1]);
    if (!t) {
        fprintf(stderr, "pawnu: unknown tool: %s (try pawnu --list)\n",
                argv[1]);
        return 2;
    }
    g_tool = t->name;
    return t->run(argc - 1, argv + 1);
}

int main(int argc, char **argv)
{
    char *bn = base_name(argv[0]);
    const struct tool *t = find_tool(bn);
    if (t) {
        g_tool = t->name;
        int rc = t->run(argc, argv);
        free(bn);
        return rc;
    }
    free(bn);
    return pawnu_main(argc, argv);
}
