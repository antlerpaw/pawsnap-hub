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
#include <fnmatch.h>
#include <limits.h>
#include <regex.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>
#include <utime.h>

#define PAWNU_VERSION "0.2.0"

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


/* ---------------- text tools: grep sed awk find sort uniq cut tr ---------------- */

static FILE *open_input(const char *path, const char **label)
{
    if (!path || strcmp(path, "-") == 0) {
        *label = "standard input";
        return stdin;
    }
    *label = path;
    FILE *f = fopen(path, "r");
    if (!f)
        err_msg(path);
    return f;
}

static char *strip_nl(char *line, bool *had_nl)
{
    size_t n = strlen(line);
    *had_nl = n > 0 && line[n - 1] == '\n';
    if (*had_nl)
        line[--n] = '\0';
    if (n > 0 && line[n - 1] == '\r' && *had_nl)
        line[--n] = '\0';
    return line;
}

struct lines {
    char **items;
    size_t n, cap;
};

static void lines_push(struct lines *ls, const char *s)
{
    if (ls->n == ls->cap) {
        ls->cap = ls->cap ? ls->cap * 2 : 64;
        ls->items = xrealloc(ls->items, ls->cap * sizeof *ls->items);
    }
    ls->items[ls->n++] = xstrdup(s);
}

static int read_lines(FILE *f, struct lines *ls)
{
    char *line = NULL;
    size_t cap = 0;
    ssize_t r;
    while ((r = getline(&line, &cap, f)) >= 0) {
        bool nl;
        strip_nl(line, &nl);
        lines_push(ls, line);
    }
    free(line);
    return ferror(f) ? -1 : 0;
}

static void lines_free(struct lines *ls)
{
    for (size_t i = 0; i < ls->n; i++)
        free(ls->items[i]);
    free(ls->items);
    ls->items = NULL;
    ls->n = ls->cap = 0;
}

/* ---- grep ---- */

struct grep_opts {
    bool invert, number, count_only, files_only, quiet, ignore_case;
    bool fixed, extended, recursive, whole_word;
    const char *pattern;
};

static bool grep_match(const struct grep_opts *o, const regex_t *re,
                       const char *line)
{
    bool m;
    if (o->fixed) {
        if (!o->ignore_case) {
            m = strstr(line, o->pattern) != NULL;
        } else {
            size_t pl = strlen(o->pattern), ll = strlen(line);
            m = false;
            if (pl == 0)
                m = true;
            for (size_t i = 0; !m && i + pl <= ll; i++) {
                size_t j = 0;
                while (j < pl &&
                       tolower((unsigned char)line[i + j]) ==
                           tolower((unsigned char)o->pattern[j]))
                    j++;
                m = j == pl;
            }
        }
    } else {
        regmatch_t pm;
        m = regexec(re, line, 1, &pm, 0) == 0;
        if (m && o->whole_word) {
            /* re-check every match position for word boundaries */
            m = false;
            size_t off = 0, ll = strlen(line);
            while (off <= ll) {
                regmatch_t q;
                if (regexec(re, line + off, 1, &q, off ? REG_NOTBOL : 0) != 0)
                    break;
                size_t s = off + (size_t)q.rm_so, e = off + (size_t)q.rm_eo;
                bool left = s == 0 || !(isalnum((unsigned char)line[s - 1]) || line[s - 1] == '_');
                bool right = e >= ll || !(isalnum((unsigned char)line[e]) || line[e] == '_');
                if (left && right) { m = true; break; }
                off = e > s ? e : s + 1;
            }
        }
    }
    return o->invert ? !m : m;
}

static int grep_stream(const struct grep_opts *o, const regex_t *re, FILE *f,
                       const char *label, bool show_name, bool *any_match)
{
    char *line = NULL;
    size_t cap = 0;
    ssize_t r;
    long long lineno = 0, matches = 0;
    while ((r = getline(&line, &cap, f)) >= 0) {
        lineno++;
        bool nl;
        strip_nl(line, &nl);
        if (!grep_match(o, re, line))
            continue;
        matches++;
        *any_match = true;
        if (o->quiet) {
            free(line);
            return 0;
        }
        if (o->count_only || o->files_only)
            continue;
        if (show_name)
            printf("%s:", label);
        if (o->number)
            printf("%lld:", lineno);
        puts(line);
    }
    free(line);
    if (ferror(f))
        return 1;
    if (o->files_only && matches > 0)
        puts(label);
    else if (o->count_only) {
        if (show_name)
            printf("%s:", label);
        printf("%lld\n", matches);
    }
    return 0;
}

static int grep_path(const struct grep_opts *o, const regex_t *re,
                     const char *path, bool show_name, bool *any_match);

static int grep_dir(const struct grep_opts *o, const regex_t *re,
                    const char *path, bool *any_match)
{
    DIR *d = opendir(path);
    if (!d) {
        err_msg(path);
        return 1;
    }
    struct lines names = {0};
    struct dirent *de;
    while ((de = readdir(d)) != NULL) {
        if (strcmp(de->d_name, ".") && strcmp(de->d_name, ".."))
            lines_push(&names, de->d_name);
    }
    closedir(d);
    qsort(names.items, names.n, sizeof *names.items, cmp_str);
    int status = 0;
    for (size_t i = 0; i < names.n; i++) {
        char *child = join_path(path, names.items[i]);
        if (grep_path(o, re, child, true, any_match) != 0)
            status = 1;
        free(child);
        if (o->quiet && *any_match)
            break;
    }
    lines_free(&names);
    return status;
}

static int grep_path(const struct grep_opts *o, const regex_t *re,
                     const char *path, bool show_name, bool *any_match)
{
    struct stat st;
    if (stat(path, &st) == 0 && S_ISDIR(st.st_mode)) {
        if (!o->recursive) {
            fprintf(stderr, "pawnu: grep: %s: Is a directory\n", path);
            return 1;
        }
        return grep_dir(o, re, path, any_match);
    }
    const char *label;
    FILE *f = open_input(path, &label);
    if (!f)
        return 1;
    int rc = grep_stream(o, re, f, label, show_name, any_match);
    if (f != stdin)
        fclose(f);
    return rc;
}

static int tool_grep(int argc, char **argv)
{
    const char *usage = "[-ivnclqFEwr] [-e PATTERN] PATTERN [FILE...]";
    if (help_or_version(argc, argv, usage))
        return 0;
    struct grep_opts o = {0};
    const char **files = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    int nfiles = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0) {
            no_more = true;
        } else if (!no_more && a[0] == '-' && a[1] && strcmp(a, "-") != 0 &&
                   !o.pattern) {
            for (const char *p = a + 1; *p; p++) {
                switch (*p) {
                case 'i': o.ignore_case = true; break;
                case 'v': o.invert = true; break;
                case 'n': o.number = true; break;
                case 'c': o.count_only = true; break;
                case 'l': o.files_only = true; break;
                case 'q': o.quiet = true; break;
                case 'F': o.fixed = true; break;
                case 'E': o.extended = true; break;
                case 'w': o.whole_word = true; break;
                case 'r': case 'R': o.recursive = true; break;
                case 'e':
                    if (p[1]) { o.pattern = p + 1; p += strlen(p) - 1; }
                    else if (i + 1 < argc) o.pattern = argv[++i];
                    else { free(files); return usage_error(usage); }
                    break;
                default:
                    fprintf(stderr, "pawnu: grep: unknown option: -%c\n", *p);
                    free(files);
                    return 2;
                }
            }
        } else if (!o.pattern) {
            o.pattern = a;
        } else {
            files[nfiles++] = a;
        }
    }
    if (!o.pattern) {
        free(files);
        return usage_error(usage);
    }
    regex_t re;
    if (!o.fixed) {
        int flags = REG_NEWLINE | (o.extended ? REG_EXTENDED : 0) |
                    (o.ignore_case ? REG_ICASE : 0);
        int rc = regcomp(&re, o.pattern, flags);
        if (rc != 0) {
            char msg[256];
            regerror(rc, &re, msg, sizeof msg);
            fprintf(stderr, "pawnu: grep: %s\n", msg);
            free(files);
            return 2;
        }
    }
    bool any = false;
    int status = 0;
    if (nfiles == 0) {
        status = grep_stream(&o, &re, stdin, "standard input", false, &any);
    } else {
        bool show = nfiles > 1 || o.recursive;
        for (int i = 0; i < nfiles; i++) {
            if (grep_path(&o, &re, files[i], show, &any) != 0)
                status = 1;
            if (o.quiet && any)
                break;
        }
    }
    if (!o.fixed)
        regfree(&re);
    free(files);
    if (status)
        return 2;
    return any ? 0 : 1;
}

/* ---- sed ---- */

struct sed_addr {
    int kind; /* 0 none, 1 line, 2 last, 3 regex */
    long long line;
    regex_t re;
    bool has_re;
};

struct sed_cmd {
    struct sed_addr a1, a2;
    bool has_a2;
    char op; /* s d p q */
    regex_t sre;
    char *replacement;
    bool global, print_after;
    bool in_range;
};

static const char *sed_parse_addr(const char *p, struct sed_addr *a, bool ext)
{
    a->kind = 0;
    a->has_re = false;
    if (isdigit((unsigned char)*p)) {
        char *end;
        a->line = strtoll(p, &end, 10);
        a->kind = 1;
        return end;
    }
    if (*p == '$') {
        a->kind = 2;
        return p + 1;
    }
    if (*p == '/') {
        const char *start = ++p;
        /* find unescaped closing slash */
        while (*p && !(*p == '/' && (p == start || p[-1] != '\\')))
            p++;
        if (*p != '/')
            return NULL;
        char *pat = xmalloc((size_t)(p - start) + 1);
        memcpy(pat, start, (size_t)(p - start));
        pat[p - start] = '\0';
        int rc = regcomp(&a->re, pat, REG_NEWLINE | (ext ? REG_EXTENDED : 0));
        free(pat);
        if (rc != 0)
            return NULL;
        a->kind = 3;
        a->has_re = true;
        return p + 1;
    }
    return p;
}

static bool sed_addr_match(struct sed_addr *a, const char *line,
                           long long lineno, bool is_last)
{
    switch (a->kind) {
    case 0: return true;
    case 1: return lineno == a->line;
    case 2: return is_last;
    case 3: return regexec(&a->re, line, 0, NULL, 0) == 0;
    }
    return false;
}

static bool sed_cmd_applies(struct sed_cmd *c, const char *line,
                            long long lineno, bool is_last)
{
    if (!c->has_a2)
        return sed_addr_match(&c->a1, line, lineno, is_last);
    if (!c->in_range) {
        if (sed_addr_match(&c->a1, line, lineno, is_last)) {
            c->in_range = true;
            /* numeric end at or before start ends the range at once */
            if (c->a2.kind == 1 && c->a2.line <= lineno)
                c->in_range = false;
            return true;
        }
        return false;
    }
    if (sed_addr_match(&c->a2, line, lineno, is_last))
        c->in_range = false;
    return true;
}

/* Parse one s/// command starting after 's'. Returns next char or NULL. */
static const char *sed_parse_subst(const char *p, struct sed_cmd *c, bool ext)
{
    if (!*p)
        return NULL;
    char delim = *p++;
    const char *start = p;
    while (*p && !(*p == delim && (p == start || p[-1] != '\\')))
        p++;
    if (*p != delim)
        return NULL;
    char *pat = xmalloc((size_t)(p - start) + 1);
    memcpy(pat, start, (size_t)(p - start));
    pat[p - start] = '\0';
    p++;
    start = p;
    while (*p && !(*p == delim && (p == start || p[-1] != '\\')))
        p++;
    if (*p != delim) {
        free(pat);
        return NULL;
    }
    c->replacement = xmalloc((size_t)(p - start) + 1);
    memcpy(c->replacement, start, (size_t)(p - start));
    c->replacement[p - start] = '\0';
    p++;
    c->global = false;
    c->print_after = false;
    while (*p == 'g' || *p == 'p') {
        if (*p == 'g') c->global = true;
        else c->print_after = true;
        p++;
    }
    int rc = regcomp(&c->sre, pat, REG_NEWLINE | (ext ? REG_EXTENDED : 0));
    free(pat);
    if (rc != 0)
        return NULL;
    return p;
}

static char *sed_substitute(struct sed_cmd *c, const char *line, bool *changed)
{
    size_t cap = strlen(line) + 64, len = 0;
    char *out = xmalloc(cap);
    size_t off = 0, ll = strlen(line);
    *changed = false;
    for (;;) {
        regmatch_t m[10];
        int rc = off <= ll ? regexec(&c->sre, line + off, 10, m,
                                     off ? REG_NOTBOL : 0)
                            : REG_NOMATCH;
        if (rc != 0) {
            size_t rest = ll - off;
            while (len + rest + 1 > cap) { cap *= 2; out = xrealloc(out, cap); }
            memcpy(out + len, line + off, rest);
            len += rest;
            break;
        }
        size_t s = off + (size_t)m[0].rm_so, e = off + (size_t)m[0].rm_eo;
        /* copy prefix, then expand replacement */
        size_t need = (s - off) + strlen(c->replacement) * 2 + (e - s) + 2;
        while (len + need + 1 > cap) { cap *= 2; out = xrealloc(out, cap); }
        memcpy(out + len, line + off, s - off);
        len += s - off;
        for (const char *p = c->replacement; *p; p++) {
            if (*p == '&') {
                memcpy(out + len, line + s, e - s);
                len += e - s;
            } else if (*p == '\\' && p[1] >= '1' && p[1] <= '9') {
                int g = p[1] - '0';
                p++;
                if (m[g].rm_so >= 0) {
                    size_t gs = off + (size_t)m[g].rm_so;
                    size_t ge = off + (size_t)m[g].rm_eo;
                    while (len + (ge - gs) + 1 > cap) { cap *= 2; out = xrealloc(out, cap); }
                    memcpy(out + len, line + gs, ge - gs);
                    len += ge - gs;
                }
            } else if (*p == '\\' && p[1]) {
                p++;
                out[len++] = *p == 'n' ? '\n' : *p == 't' ? '\t' : *p;
            } else {
                out[len++] = *p;
            }
        }
        *changed = true;
        if (!c->global) {
            size_t rest = ll - e;
            while (len + rest + 1 > cap) { cap *= 2; out = xrealloc(out, cap); }
            memcpy(out + len, line + e, rest);
            len += rest;
            break;
        }
        if (e == s) { /* empty match: copy one char to move on */
            if (e < ll) {
                while (len + 2 > cap) { cap *= 2; out = xrealloc(out, cap); }
                out[len++] = line[e];
                off = e + 1;
            } else {
                break;
            }
        } else {
            off = e;
        }
        if (off > ll)
            break;
    }
    out[len] = '\0';
    return out;
}

static int tool_sed(int argc, char **argv)
{
    const char *usage = "[-n] [-E] [-i] [-e SCRIPT] SCRIPT [FILE...]";
    if (help_or_version(argc, argv, usage))
        return 0;
    bool quiet = false, ext = false, inplace = false;
    struct lines scripts = {0};
    const char **files = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    int nfiles = 0;
    bool no_more = false, have_script = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0) {
            no_more = true;
        } else if (!no_more && a[0] == '-' && a[1] && strcmp(a, "-") != 0 &&
                   nfiles == 0) {
            for (const char *p = a + 1; *p; p++) {
                if (*p == 'n') quiet = true;
                else if (*p == 'E' || *p == 'r') ext = true;
                else if (*p == 'i') inplace = true;
                else if (*p == 'e') {
                    if (p[1]) { lines_push(&scripts, p + 1); p += strlen(p) - 1; }
                    else if (i + 1 < argc) lines_push(&scripts, argv[++i]);
                    else { free(files); lines_free(&scripts); return usage_error(usage); }
                    have_script = true;
                } else {
                    fprintf(stderr, "pawnu: sed: unknown option: -%c\n", *p);
                    free(files); lines_free(&scripts);
                    return 2;
                }
            }
        } else if (!have_script) {
            lines_push(&scripts, a);
            have_script = true;
        } else {
            files[nfiles++] = a;
        }
    }
    if (!have_script) {
        free(files); lines_free(&scripts);
        return usage_error(usage);
    }
    if (inplace && nfiles == 0) {
        fprintf(stderr, "pawnu: sed: -i needs file operands\n");
        free(files); lines_free(&scripts);
        return 2;
    }
    /* Parse all commands; scripts split on ';' outside s/// is not
     * attempted: each -e / script arg may hold ';' separated simple
     * commands, parsed sequentially below. */
    struct sed_cmd *cmds = NULL;
    size_t ncmds = 0, capcmds = 0;
    for (size_t si = 0; si < scripts.n; si++) {
        const char *p = scripts.items[si];
        while (*p) {
            while (*p == ' ' || *p == '\t' || *p == ';' || *p == '\n')
                p++;
            if (!*p)
                break;
            if (ncmds == capcmds) {
                capcmds = capcmds ? capcmds * 2 : 8;
                cmds = xrealloc(cmds, capcmds * sizeof *cmds);
            }
            struct sed_cmd *c = &cmds[ncmds];
            memset(c, 0, sizeof *c);
            p = sed_parse_addr(p, &c->a1, ext);
            if (!p) goto bad_script;
            if (*p == ',') {
                c->has_a2 = true;
                p = sed_parse_addr(p + 1, &c->a2, ext);
                if (!p || c->a2.kind == 0) goto bad_script;
            }
            while (*p == ' ' || *p == '\t')
                p++;
            c->op = *p;
            if (c->op == 's') {
                p = sed_parse_subst(p + 1, c, ext);
                if (!p) goto bad_script;
            } else if (c->op == 'd' || c->op == 'p' || c->op == 'q') {
                p++;
            } else {
                goto bad_script;
            }
            ncmds++;
        }
    }
    if (ncmds == 0)
        goto bad_script;

    int status = 0;
    int ninputs = nfiles ? nfiles : 1;
    for (int fi = 0; fi < ninputs; fi++) {
        const char *path = nfiles ? files[fi] : NULL;
        const char *label;
        FILE *in = open_input(path, &label);
        if (!in) { status = 1; continue; }
        struct lines ls = {0};
        if (read_lines(in, &ls) < 0) {
            err_msg(label);
            status = 1;
        }
        if (in != stdin)
            fclose(in);
        struct lines out = {0};
        bool quit = false;
        for (size_t li = 0; li < ls.n && !quit; li++) {
            char *cur = xstrdup(ls.items[li]);
            bool deleted = false, printed = false;
            for (size_t ci = 0; ci < ncmds; ci++) {
                struct sed_cmd *c = &cmds[ci];
                if (!sed_cmd_applies(c, cur, (long long)li + 1,
                                     li + 1 == ls.n))
                    continue;
                if (c->op == 'd') { deleted = true; break; }
                if (c->op == 'p') {
                    lines_push(&out, cur);
                    printed = true;
                } else if (c->op == 'q') {
                    quit = true;
                } else if (c->op == 's') {
                    bool changed;
                    char *next = sed_substitute(c, cur, &changed);
                    free(cur);
                    cur = next;
                    if (changed && c->print_after) {
                        lines_push(&out, cur);
                        printed = true;
                    }
                }
            }
            (void)printed;
            if (!deleted && !quiet)
                lines_push(&out, cur);
            free(cur);
        }
        if (inplace && path) {
            char *tmp = NULL;
            size_t tl = strlen(path) + 16;
            tmp = xmalloc(tl);
            snprintf(tmp, tl, "%s.pawnu-tmp", path);
            FILE *o = fopen(tmp, "w");
            if (!o) {
                err_msg(tmp);
                status = 1;
            } else {
                for (size_t i = 0; i < out.n; i++)
                    fprintf(o, "%s\n", out.items[i]);
                if (fclose(o) != 0 || rename(tmp, path) != 0) {
                    err_msg(path);
                    unlink(tmp);
                    status = 1;
                }
            }
            free(tmp);
        } else {
            for (size_t i = 0; i < out.n; i++)
                puts(out.items[i]);
        }
        lines_free(&ls);
        lines_free(&out);
    }
    for (size_t i = 0; i < ncmds; i++) {
        if (cmds[i].a1.has_re) regfree(&cmds[i].a1.re);
        if (cmds[i].a2.has_re) regfree(&cmds[i].a2.re);
        if (cmds[i].op == 's') {
            regfree(&cmds[i].sre);
            free(cmds[i].replacement);
        }
    }
    free(cmds);
    free(files);
    lines_free(&scripts);
    return status;

bad_script:
    fprintf(stderr, "pawnu: sed: invalid script\n");
    free(cmds);
    free(files);
    lines_free(&scripts);
    return 2;
}

/* ---- sort / uniq / cut / tr ---- */

static bool g_sort_numeric, g_sort_fold, g_sort_reverse;

static int cmp_sort_line(const void *a, const void *b)
{
    const char *x = *(char *const *)a, *y = *(char *const *)b;
    int r;
    if (g_sort_numeric) {
        double dx = strtod(x, NULL), dy = strtod(y, NULL);
        r = dx < dy ? -1 : dx > dy ? 1 : strcmp(x, y);
    } else if (g_sort_fold) {
        r = strcasecmp(x, y);
        if (r == 0)
            r = strcmp(x, y);
    } else {
        r = strcmp(x, y);
    }
    return g_sort_reverse ? -r : r;
}

static int tool_sort(int argc, char **argv)
{
    const char *usage = "[-r] [-n] [-f] [-u] [FILE...]";
    if (help_or_version(argc, argv, usage))
        return 0;
    bool fl[4] = {false, false, false, false}; /* r n f u */
    struct operands ops;
    if (collect_operands(argc, argv, "rnfu", fl, &ops) < 0) {
        free(ops.items);
        return 2;
    }
    g_sort_reverse = fl[0];
    g_sort_numeric = fl[1];
    g_sort_fold = fl[2];
    struct lines ls = {0};
    int status = 0;
    int ninputs = ops.n ? ops.n : 1;
    for (int i = 0; i < ninputs; i++) {
        const char *label;
        FILE *f = open_input(ops.n ? ops.items[i] : NULL, &label);
        if (!f) { status = 1; continue; }
        if (read_lines(f, &ls) < 0) { err_msg(label); status = 1; }
        if (f != stdin)
            fclose(f);
    }
    qsort(ls.items, ls.n, sizeof *ls.items, cmp_sort_line);
    const char *prev = NULL;
    for (size_t i = 0; i < ls.n; i++) {
        if (fl[3] && prev && strcmp(prev, ls.items[i]) == 0)
            continue;
        puts(ls.items[i]);
        prev = ls.items[i];
    }
    lines_free(&ls);
    free(ops.items);
    return status;
}

static int tool_uniq(int argc, char **argv)
{
    const char *usage = "[-c] [-d] [-u] [-i] [FILE]";
    if (help_or_version(argc, argv, usage))
        return 0;
    bool fl[4] = {false, false, false, false}; /* c d u i */
    struct operands ops;
    if (collect_operands(argc, argv, "cdui", fl, &ops) < 0) {
        free(ops.items);
        return 2;
    }
    if (ops.n > 1) {
        free(ops.items);
        return usage_error(usage);
    }
    const char *label;
    FILE *f = open_input(ops.n ? ops.items[0] : NULL, &label);
    if (!f) {
        free(ops.items);
        return 1;
    }
    struct lines ls = {0};
    int status = read_lines(f, &ls) < 0 ? 1 : 0;
    if (status)
        err_msg(label);
    if (f != stdin)
        fclose(f);
    for (size_t i = 0; i < ls.n;) {
        size_t j = i + 1;
        while (j < ls.n &&
               (fl[3] ? strcasecmp(ls.items[i], ls.items[j]) == 0
                      : strcmp(ls.items[i], ls.items[j]) == 0))
            j++;
        long long count = (long long)(j - i);
        bool show = (!fl[1] && !fl[2]) || (fl[1] && count > 1) ||
                    (fl[2] && count == 1);
        if (show) {
            if (fl[0])
                printf("%7lld %s\n", count, ls.items[i]);
            else
                puts(ls.items[i]);
        }
        i = j;
    }
    lines_free(&ls);
    free(ops.items);
    return status;
}

struct ranges { long long lo[64], hi[64]; int n; };

static int parse_ranges(const char *spec, struct ranges *r)
{
    r->n = 0;
    const char *p = spec;
    while (*p) {
        if (r->n >= 64)
            return -1;
        char *end;
        long long lo, hi;
        if (*p == '-') {
            lo = 1;
            hi = strtoll(p + 1, &end, 10);
            if (end == p + 1)
                return -1;
        } else {
            lo = strtoll(p, &end, 10);
            if (end == p || lo < 1)
                return -1;
            if (*end == '-') {
                if (isdigit((unsigned char)end[1])) {
                    hi = strtoll(end + 1, &end, 10);
                } else {
                    hi = LLONG_MAX;
                    end++;
                }
            } else {
                hi = lo;
            }
        }
        if (hi < lo)
            return -1;
        r->lo[r->n] = lo;
        r->hi[r->n] = hi;
        r->n++;
        p = end;
        if (*p == ',')
            p++;
        else if (*p)
            return -1;
    }
    return r->n ? 0 : -1;
}

static bool in_ranges(const struct ranges *r, long long pos)
{
    for (int i = 0; i < r->n; i++)
        if (pos >= r->lo[i] && pos <= r->hi[i])
            return true;
    return false;
}

static int tool_cut(int argc, char **argv)
{
    const char *usage = "[-d DELIM] -f LIST | -c LIST [-s] [FILE...]";
    if (help_or_version(argc, argv, usage))
        return 0;
    char delim = '\t';
    const char *flist = NULL, *clist = NULL;
    bool suppress = false;
    const char **files = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    int nfiles = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0) {
            no_more = true;
        } else if (!no_more && a[0] == '-' && a[1] && strcmp(a, "-") != 0) {
            for (const char *p = a + 1; *p; p++) {
                const char *val = NULL;
                if (*p == 's') { suppress = true; continue; }
                if (*p != 'd' && *p != 'f' && *p != 'c') {
                    fprintf(stderr, "pawnu: cut: unknown option: -%c\n", *p);
                    free(files);
                    return 2;
                }
                if (p[1]) val = p + 1;
                else if (i + 1 < argc) val = argv[++i];
                else { free(files); return usage_error(usage); }
                if (*p == 'd') {
                    if (strlen(val) != 1) {
                        fprintf(stderr, "pawnu: cut: delimiter must be one character\n");
                        free(files);
                        return 2;
                    }
                    delim = val[0];
                } else if (*p == 'f') flist = val;
                else clist = val;
                break;
            }
        } else {
            files[nfiles++] = a;
        }
    }
    if ((flist == NULL) == (clist == NULL)) {
        free(files);
        return usage_error(usage);
    }
    struct ranges r;
    if (parse_ranges(flist ? flist : clist, &r) < 0) {
        fprintf(stderr, "pawnu: cut: invalid list\n");
        free(files);
        return 2;
    }
    int status = 0;
    int ninputs = nfiles ? nfiles : 1;
    for (int fi = 0; fi < ninputs; fi++) {
        const char *label;
        FILE *f = open_input(nfiles ? files[fi] : NULL, &label);
        if (!f) { status = 1; continue; }
        char *line = NULL;
        size_t cap = 0;
        ssize_t got;
        while ((got = getline(&line, &cap, f)) >= 0) {
            bool nl;
            strip_nl(line, &nl);
            if (clist) {
                size_t ll = strlen(line);
                bool first = true;
                for (size_t i = 0; i < ll; i++) {
                    if (in_ranges(&r, (long long)i + 1)) {
                        putchar(line[i]);
                        first = false;
                    }
                }
                (void)first;
                putchar('\n');
            } else if (!strchr(line, delim)) {
                if (!suppress)
                    puts(line);
            } else {
                /* split in place */
                struct lines fields = {0};
                char *copy = xstrdup(line);
                char *start = copy;
                for (char *p = copy;; p++) {
                    if (*p == delim || *p == '\0') {
                        bool last = *p == '\0';
                        *p = '\0';
                        lines_push(&fields, start);
                        if (last)
                            break;
                        start = p + 1;
                    }
                }
                bool first = true;
                for (size_t i = 0; i < fields.n; i++) {
                    if (!in_ranges(&r, (long long)i + 1))
                        continue;
                    if (!first)
                        putchar(delim);
                    fputs(fields.items[i], stdout);
                    first = false;
                }
                putchar('\n');
                lines_free(&fields);
                free(copy);
            }
        }
        free(line);
        if (ferror(f)) { err_msg(label); status = 1; }
        if (f != stdin)
            fclose(f);
    }
    free(files);
    return status;
}

struct charset {
    unsigned char bytes[512];
    size_t n;
    bool member[256];
};

static void charset_add(struct charset *cs, unsigned char b)
{
    if (cs->n < sizeof cs->bytes)
        cs->bytes[cs->n++] = b;
    cs->member[b] = true;
}

static int tr_escape(const char **pp)
{
    const char *p = *pp;
    if (*p != '\\') {
        *pp = p + 1;
        return (unsigned char)*p;
    }
    p++;
    *pp = p + 1;
    switch (*p) {
    case 'n': return '\n';
    case 't': return '\t';
    case 'r': return '\r';
    case 'a': return '\a';
    case 'b': return '\b';
    case 'f': return '\f';
    case 'v': return '\v';
    case '\\': return '\\';
    case '\0': return '\\';
    default:
        if (*p >= '0' && *p <= '7') {
            int v = 0, k = 0;
            const char *q = p;
            while (k < 3 && *q >= '0' && *q <= '7') {
                v = v * 8 + (*q - '0');
                q++; k++;
            }
            *pp = q;
            return v & 0xFF;
        }
        return (unsigned char)*p;
    }
}

static int parse_charset(const char *spec, struct charset *cs)
{
    memset(cs, 0, sizeof *cs);
    const char *p = spec;
    static const struct { const char *name; int kind; } classes[] = {
        {"upper", 0}, {"lower", 1}, {"digit", 2}, {"alpha", 3},
        {"alnum", 4}, {"space", 5}, {"punct", 6}, {"xdigit", 7},
    };
    while (*p) {
        if (p[0] == '[' && p[1] == ':') {
            const char *end = strstr(p + 2, ":]");
            if (end) {
                size_t nl = (size_t)(end - (p + 2));
                bool found = false;
                for (size_t ci = 0; ci < sizeof classes / sizeof classes[0]; ci++) {
                    if (strlen(classes[ci].name) == nl &&
                        strncmp(p + 2, classes[ci].name, nl) == 0) {
                        found = true;
                        for (int b = 0; b < 256; b++) {
                            bool m = false;
                            switch (classes[ci].kind) {
                            case 0: m = isupper(b); break;
                            case 1: m = islower(b); break;
                            case 2: m = isdigit(b); break;
                            case 3: m = isalpha(b); break;
                            case 4: m = isalnum(b); break;
                            case 5: m = isspace(b); break;
                            case 6: m = ispunct(b); break;
                            case 7: m = isxdigit(b); break;
                            }
                            if (m)
                                charset_add(cs, (unsigned char)b);
                        }
                    }
                }
                if (!found)
                    return -1;
                p = end + 2;
                continue;
            }
        }
        int lo = tr_escape(&p);
        if (*p == '-' && p[1] && p[1] != ']') {
            p++;
            int hi = tr_escape(&p);
            if (hi < lo)
                return -1;
            for (int b = lo; b <= hi; b++)
                charset_add(cs, (unsigned char)b);
        } else {
            charset_add(cs, (unsigned char)lo);
        }
    }
    return 0;
}

static int tool_tr(int argc, char **argv)
{
    const char *usage = "[-d] [-s] SET1 [SET2]";
    if (help_or_version(argc, argv, usage))
        return 0;
    bool del = false, squeeze = false;
    const char *sets[2] = {NULL, NULL};
    int nsets = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0) {
            no_more = true;
        } else if (!no_more && a[0] == '-' && a[1] && nsets == 0 &&
                   a[1] != '-') {
            for (const char *p = a + 1; *p; p++) {
                if (*p == 'd') del = true;
                else if (*p == 's') squeeze = true;
                else {
                    fprintf(stderr, "pawnu: tr: unknown option: -%c\n", *p);
                    return 2;
                }
            }
        } else if (nsets < 2) {
            sets[nsets++] = a;
        } else {
            return usage_error(usage);
        }
    }
    if (nsets < 1 || (!del && !squeeze && nsets < 2))
        return usage_error(usage);
    struct charset s1, s2;
    if (parse_charset(sets[0], &s1) < 0 ||
        (nsets == 2 && parse_charset(sets[1], &s2) < 0)) {
        fprintf(stderr, "pawnu: tr: invalid set\n");
        return 2;
    }
    int map[256];
    for (int i = 0; i < 256; i++)
        map[i] = i;
    if (!del && nsets == 2 && s2.n > 0) {
        for (size_t i = 0; i < s1.n; i++) {
            size_t j = i < s2.n ? i : s2.n - 1;
            map[s1.bytes[i]] = s2.bytes[j];
        }
    }
    int c, prev = -1;
    while ((c = getchar()) != EOF) {
        unsigned char b = (unsigned char)c;
        if (del && s1.member[b])
            continue;
        int out = del ? b : map[b];
        if (squeeze) {
            bool in_squeeze_set = nsets == 2 ? s2.member[out]
                                              : s1.member[out];
            if (in_squeeze_set && out == prev)
                continue;
        }
        putchar(out);
        prev = out;
    }
    if (ferror(stdin)) {
        err_msg("standard input");
        return 1;
    }
    return fflush(stdout) == 0 ? 0 : 1;
}

/* ---- find ---- */

struct find_opts {
    const char *name_pat;
    const char *path_pat;
    char type; /* 0 any, f d l */
    long long maxdepth; /* -1 unlimited */
    bool empty_only;
    bool print0;
};

static int find_walk(const struct find_opts *o, const char *path, long long depth)
{
    struct stat st;
    if (lstat(path, &st) < 0) {
        err_msg(path);
        return 1;
    }
    bool is_dir = S_ISDIR(st.st_mode);
    char *bn = base_name(path);
    bool match = true;
    if (o->name_pat && fnmatch(o->name_pat, bn, 0) != 0)
        match = false;
    if (o->path_pat && fnmatch(o->path_pat, path, 0) != 0)
        match = false;
    if (o->type == 'f' && !S_ISREG(st.st_mode))
        match = false;
    if (o->type == 'd' && !is_dir)
        match = false;
    if (o->type == 'l' && !S_ISLNK(st.st_mode))
        match = false;
    if (o->empty_only) {
        if (S_ISREG(st.st_mode) && st.st_size != 0)
            match = false;
        if (is_dir) {
            DIR *d = opendir(path);
            if (d) {
                struct dirent *de;
                bool any = false;
                while ((de = readdir(d)) != NULL)
                    if (strcmp(de->d_name, ".") && strcmp(de->d_name, ".."))
                        any = true;
                closedir(d);
                if (any)
                    match = false;
            }
        }
    }
    free(bn);
    if (match) {
        fputs(path, stdout);
        putchar(o->print0 ? '\0' : '\n');
    }
    if (!is_dir)
        return 0;
    if (o->maxdepth >= 0 && depth >= o->maxdepth)
        return 0;
    DIR *d = opendir(path);
    if (!d) {
        err_msg(path);
        return 1;
    }
    struct lines names = {0};
    struct dirent *de;
    while ((de = readdir(d)) != NULL)
        if (strcmp(de->d_name, ".") && strcmp(de->d_name, ".."))
            lines_push(&names, de->d_name);
    closedir(d);
    qsort(names.items, names.n, sizeof *names.items, cmp_str);
    int status = 0;
    for (size_t i = 0; i < names.n; i++) {
        char *child = join_path(path, names.items[i]);
        if (find_walk(o, child, depth + 1) != 0)
            status = 1;
        free(child);
    }
    lines_free(&names);
    return status;
}

static int tool_find(int argc, char **argv)
{
    const char *usage = "[PATH...] [-name PAT] [-path PAT] [-type f|d|l] [-maxdepth N] [-empty] [-print0]";
    if (help_or_version(argc, argv, usage))
        return 0;
    struct find_opts o = {NULL, NULL, 0, -1, false, false};
    const char **paths = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    int npaths = 0;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (strcmp(a, "-name") == 0 && i + 1 < argc) {
            o.name_pat = argv[++i];
        } else if (strcmp(a, "-path") == 0 && i + 1 < argc) {
            o.path_pat = argv[++i];
        } else if (strcmp(a, "-type") == 0 && i + 1 < argc) {
            const char *t = argv[++i];
            if (strlen(t) != 1 || !strchr("fdl", t[0])) {
                fprintf(stderr, "pawnu: find: unsupported type: %s\n", t);
                free(paths);
                return 2;
            }
            o.type = t[0];
        } else if (strcmp(a, "-maxdepth") == 0 && i + 1 < argc) {
            char *end;
            o.maxdepth = strtoll(argv[++i], &end, 10);
            if (*end || o.maxdepth < 0) {
                free(paths);
                return usage_error(usage);
            }
        } else if (strcmp(a, "-empty") == 0) {
            o.empty_only = true;
        } else if (strcmp(a, "-print") == 0) {
            o.print0 = false;
        } else if (strcmp(a, "-print0") == 0) {
            o.print0 = true;
        } else if (a[0] == '-' && a[1] && npaths > 0) {
            fprintf(stderr, "pawnu: find: unknown predicate: %s\n", a);
            free(paths);
            return 2;
        } else if (a[0] == '-' && a[1] && strcmp(a, "-") != 0 &&
                   (strchr(a, ' ') == NULL) &&
                   (strcmp(a, "-name") == 0 || a[1] == 'n')) {
            fprintf(stderr, "pawnu: find: unknown predicate: %s\n", a);
            free(paths);
            return 2;
        } else {
            paths[npaths++] = a;
        }
    }
    if (npaths == 0)
        paths[npaths++] = ".";
    int status = 0;
    for (int i = 0; i < npaths; i++)
        if (find_walk(&o, paths[i], 0) != 0)
            status = 1;
    free(paths);
    return status;
}

/* ---- awk (small original subset) ---- */

struct awk_val {
    double num;
    char *str;
    bool is_num;
};

struct awk_var {
    char *name;
    struct awk_val val;
};

struct awk_state {
    struct awk_var vars[128];
    int nvars;
    char **fields;
    int nfields;
    char *record;
    long long nr;
    char fs; /* 0 = whitespace */
    bool error;
};

static struct awk_val awk_num(double n)
{
    struct awk_val v;
    v.num = n;
    v.is_num = true;
    char buf[64];
    if (n == (long long)n)
        snprintf(buf, sizeof buf, "%lld", (long long)n);
    else
        snprintf(buf, sizeof buf, "%g", n);
    v.str = xstrdup(buf);
    return v;
}

static struct awk_val awk_str(const char *s)
{
    struct awk_val v;
    v.str = xstrdup(s);
    v.num = strtod(s, NULL);
    v.is_num = false;
    return v;
}

static void awk_val_free(struct awk_val *v)
{
    free(v->str);
    v->str = NULL;
}

static struct awk_val *awk_var_get(struct awk_state *st, const char *name)
{
    for (int i = 0; i < st->nvars; i++)
        if (strcmp(st->vars[i].name, name) == 0)
            return &st->vars[i].val;
    if (st->nvars >= 128)
        return NULL;
    st->vars[st->nvars].name = xstrdup(name);
    st->vars[st->nvars].val = awk_str("");
    return &st->vars[st->nvars++].val;
}

struct awk_parser {
    const char *p;
    struct awk_state *st;
};

static void awk_skip(struct awk_parser *ap)
{
    while (*ap->p == ' ' || *ap->p == '\t')
        ap->p++;
}

static struct awk_val awk_expr(struct awk_parser *ap);

static struct awk_val awk_primary(struct awk_parser *ap)
{
    awk_skip(ap);
    const char *p = ap->p;
    if (*p == '(') {
        ap->p++;
        struct awk_val v = awk_expr(ap);
        awk_skip(ap);
        if (*ap->p == ')')
            ap->p++;
        else
            ap->st->error = true;
        return v;
    }
    if (*p == '"') {
        ap->p++;
        size_t cap = 32, len = 0;
        char *buf = xmalloc(cap);
        while (*ap->p && *ap->p != '"') {
            char ch = *ap->p++;
            if (ch == '\\' && *ap->p) {
                ch = *ap->p++;
                ch = ch == 'n' ? '\n' : ch == 't' ? '\t' : ch;
            }
            if (len + 2 > cap) { cap *= 2; buf = xrealloc(buf, cap); }
            buf[len++] = ch;
        }
        if (*ap->p == '"')
            ap->p++;
        else
            ap->st->error = true;
        buf[len] = '\0';
        struct awk_val v = awk_str(buf);
        free(buf);
        return v;
    }
    if (*p == '$') {
        ap->p++;
        struct awk_val idx = awk_primary(ap);
        long long n = (long long)idx.num;
        awk_val_free(&idx);
        if (n == 0)
            return awk_str(ap->st->record ? ap->st->record : "");
        if (n >= 1 && n <= ap->st->nfields)
            return awk_str(ap->st->fields[n - 1]);
        return awk_str("");
    }
    if (*p == '-' || *p == '+') {
        char op = *p;
        ap->p++;
        struct awk_val v = awk_primary(ap);
        double n = op == '-' ? -v.num : v.num;
        awk_val_free(&v);
        return awk_num(n);
    }
    if (isdigit((unsigned char)*p) ||
        (*p == '.' && isdigit((unsigned char)p[1]))) {
        char *end;
        double n = strtod(p, &end);
        ap->p = end;
        return awk_num(n);
    }
    if (*p == '/') {
        /* regex literal as a value: match against $0, yield 1/0 */
        const char *start = ++ap->p;
        while (*ap->p && !(*ap->p == '/' && ap->p[-1] != '\\'))
            ap->p++;
        char *pat = xmalloc((size_t)(ap->p - start) + 1);
        memcpy(pat, start, (size_t)(ap->p - start));
        pat[ap->p - start] = '\0';
        if (*ap->p == '/')
            ap->p++;
        regex_t re;
        double hit = 0;
        if (regcomp(&re, pat, REG_EXTENDED | REG_NEWLINE) == 0) {
            hit = regexec(&re, ap->st->record ? ap->st->record : "",
                          0, NULL, 0) == 0;
            regfree(&re);
        } else {
            ap->st->error = true;
        }
        free(pat);
        return awk_num(hit);
    }
    if (isalpha((unsigned char)*p) || *p == '_') {
        const char *start = p;
        while (isalnum((unsigned char)*ap->p) || *ap->p == '_')
            ap->p++;
        size_t nl = (size_t)(ap->p - start);
        char *name = xmalloc(nl + 1);
        memcpy(name, start, nl);
        name[nl] = '\0';
        struct awk_val v;
        if (strcmp(name, "NR") == 0)
            v = awk_num((double)ap->st->nr);
        else if (strcmp(name, "NF") == 0)
            v = awk_num(ap->st->nfields);
        else if (strcmp(name, "length") == 0) {
            awk_skip(ap);
            if (*ap->p == '(') {
                ap->p++;
                struct awk_val arg = awk_expr(ap);
                awk_skip(ap);
                if (*ap->p == ')') ap->p++;
                v = awk_num((double)strlen(arg.str));
                awk_val_free(&arg);
            } else {
                v = awk_num((double)strlen(ap->st->record ? ap->st->record : ""));
            }
        } else {
            struct awk_val *var = awk_var_get(ap->st, name);
            v = var ? awk_str(var->str) : awk_str("");
            if (var && var->is_num) {
                awk_val_free(&v);
                v = awk_num(var->num);
            }
        }
        free(name);
        return v;
    }
    ap->st->error = true;
    if (*ap->p)
        ap->p++;
    return awk_str("");
}

static struct awk_val awk_term(struct awk_parser *ap)
{
    struct awk_val left = awk_primary(ap);
    for (;;) {
        awk_skip(ap);
        char op = *ap->p;
        if (op != '*' && op != '/' && op != '%')
            break;
        ap->p++;
        struct awk_val right = awk_primary(ap);
        double n = 0;
        if (op == '*') n = left.num * right.num;
        else if (right.num == 0) { ap->st->error = true; }
        else if (op == '/') n = left.num / right.num;
        else n = (long long)left.num % (long long)right.num;
        awk_val_free(&left);
        awk_val_free(&right);
        left = awk_num(n);
    }
    return left;
}

static struct awk_val awk_add(struct awk_parser *ap)
{
    struct awk_val left = awk_term(ap);
    for (;;) {
        const char *save = ap->p;
        awk_skip(ap);
        char op = *ap->p;
        if (op == '+' || op == '-') {
            /* do not eat a sign that starts the next statement arg */
            ap->p++;
            struct awk_val right = awk_term(ap);
            double n = op == '+' ? left.num + right.num
                                 : left.num - right.num;
            awk_val_free(&left);
            awk_val_free(&right);
            left = awk_num(n);
        } else {
            ap->p = save;
            break;
        }
    }
    return left;
}

/* concatenation binds looser than +/-, tighter than comparison */
static struct awk_val awk_concat(struct awk_parser *ap)
{
    struct awk_val left = awk_add(ap);
    for (;;) {
        const char *save = ap->p;
        awk_skip(ap);
        char c = *ap->p;
        bool starts = c == '"' || c == '$' || c == '(' ||
                      isalpha((unsigned char)c) || c == '_';
        if (!starts) {
            ap->p = save;
            break;
        }
        /* keywords end an expression */
        if (strncmp(ap->p, "print", 5) == 0 &&
            !isalnum((unsigned char)ap->p[5])) {
            ap->p = save;
            break;
        }
        struct awk_val right = awk_add(ap);
        size_t need = strlen(left.str) + strlen(right.str) + 1;
        char *joined = xmalloc(need);
        snprintf(joined, need, "%s%s", left.str, right.str);
        awk_val_free(&left);
        awk_val_free(&right);
        left = awk_str(joined);
        free(joined);
    }
    return left;
}

static struct awk_val awk_expr(struct awk_parser *ap)
{
    struct awk_val left = awk_concat(ap);
    awk_skip(ap);
    const char *ops[] = {"==", "!=", "<=", ">=", "~", "<", ">"};
    for (size_t i = 0; i < sizeof ops / sizeof ops[0]; i++) {
        size_t ol = strlen(ops[i]);
        if (strncmp(ap->p, ops[i], ol) == 0 &&
            !(ops[i][0] == '~' && ap->p[1] == '=')) {
            /* "!~" handled by caller pattern below via two steps */
            ap->p += ol;
            struct awk_val right;
            if (ops[i][0] == '~') {
                awk_skip(ap);
                if (*ap->p == '/') {
                    right = awk_primary(ap); /* regex vs $0 hack below */
                    /* awk_primary matched $0; for expr ~ /re/ redo: */
                    /* right is 1/0 for $0, not left: recompute not
                     * possible here, so treat left==$0 common case. */
                } else {
                    right = awk_concat(ap);
                    regex_t re;
                    double hit = 0;
                    if (regcomp(&re, right.str, REG_EXTENDED | REG_NEWLINE) == 0) {
                        hit = regexec(&re, left.str, 0, NULL, 0) == 0;
                        regfree(&re);
                    }
                    awk_val_free(&left);
                    awk_val_free(&right);
                    return awk_num(hit);
                }
                double hit = right.num;
                awk_val_free(&left);
                awk_val_free(&right);
                return awk_num(hit);
            }
            right = awk_concat(ap);
            char *lend, *rend;
            strtod(left.str, &lend);
            strtod(right.str, &rend);
            bool both_num = (left.is_num || (left.str[0] && *lend == '\0')) &&
                            (right.is_num || (right.str[0] && *rend == '\0'));
            int cmp = both_num
                          ? (left.num < right.num ? -1
                             : left.num > right.num ? 1 : 0)
                          : strcmp(left.str, right.str);
            bool res = false;
            if (strcmp(ops[i], "==") == 0) res = cmp == 0;
            else if (strcmp(ops[i], "!=") == 0) res = cmp != 0;
            else if (strcmp(ops[i], "<=") == 0) res = cmp <= 0;
            else if (strcmp(ops[i], ">=") == 0) res = cmp >= 0;
            else if (strcmp(ops[i], "<") == 0) res = cmp < 0;
            else if (strcmp(ops[i], ">") == 0) res = cmp > 0;
            awk_val_free(&left);
            awk_val_free(&right);
            return awk_num(res ? 1 : 0);
        }
    }
    if (strncmp(ap->p, "!~", 2) == 0) {
        ap->p += 2;
        awk_skip(ap);
        struct awk_val right = awk_primary(ap);
        double hit = right.num ? 0 : 1;
        awk_val_free(&left);
        awk_val_free(&right);
        return awk_num(hit);
    }
    return left;
}

static void awk_split_fields(struct awk_state *st)
{
    for (int i = 0; i < st->nfields; i++)
        free(st->fields[i]);
    free(st->fields);
    st->fields = NULL;
    st->nfields = 0;
    if (!st->record)
        return;
    int cap = 0;
    const char *p = st->record;
    if (st->fs == 0) {
        while (*p) {
            while (*p == ' ' || *p == '\t')
                p++;
            if (!*p)
                break;
            const char *start = p;
            while (*p && *p != ' ' && *p != '\t')
                p++;
            if (st->nfields == cap) {
                cap = cap ? cap * 2 : 16;
                st->fields = xrealloc(st->fields, cap * sizeof *st->fields);
            }
            size_t n = (size_t)(p - start);
            st->fields[st->nfields] = xmalloc(n + 1);
            memcpy(st->fields[st->nfields], start, n);
            st->fields[st->nfields][n] = '\0';
            st->nfields++;
        }
    } else {
        const char *start = p;
        for (;;) {
            if (*p == st->fs || *p == '\0') {
                if (st->nfields == cap) {
                    cap = cap ? cap * 2 : 16;
                    st->fields = xrealloc(st->fields, cap * sizeof *st->fields);
                }
                size_t n = (size_t)(p - start);
                st->fields[st->nfields] = xmalloc(n + 1);
                memcpy(st->fields[st->nfields], start, n);
                st->fields[st->nfields][n] = '\0';
                st->nfields++;
                if (*p == '\0')
                    break;
                start = ++p;
            } else {
                p++;
            }
        }
        if (st->record[0] == '\0')
            st->nfields = 0;
    }
}

/* Execute statements inside one { ... } block (without braces). */
static void awk_exec_block(struct awk_state *st, const char *block)
{
    struct awk_parser ap = {block, st};
    for (;;) {
        awk_skip(&ap);
        while (*ap.p == ';' || *ap.p == '\n') {
            ap.p++;
            awk_skip(&ap);
        }
        if (!*ap.p)
            return;
        if (strncmp(ap.p, "print", 5) == 0 &&
            !isalnum((unsigned char)ap.p[5]) && ap.p[5] != '_') {
            ap.p += 5;
            awk_skip(&ap);
            if (!*ap.p || *ap.p == ';' || *ap.p == '\n') {
                puts(st->record ? st->record : "");
                continue;
            }
            bool first = true;
            for (;;) {
                struct awk_val v = awk_expr(&ap);
                if (!first)
                    putchar(' ');
                fputs(v.str, stdout);
                awk_val_free(&v);
                first = false;
                awk_skip(&ap);
                if (*ap.p == ',') {
                    ap.p++;
                    continue;
                }
                break;
            }
            putchar('\n');
            continue;
        }
        if (strncmp(ap.p, "printf", 6) == 0 &&
            !isalnum((unsigned char)ap.p[6])) {
            ap.p += 6;
            awk_skip(&ap);
            struct awk_val fmt = awk_expr(&ap);
            /* tiny printf: %s %d %f %% in order */
            const char *fp = fmt.str;
            while (*fp) {
                if (*fp != '%') {
                    putchar(*fp++);
                    continue;
                }
                fp++;
                if (*fp == '%') { putchar('%'); fp++; continue; }
                awk_skip(&ap);
                if (*ap.p == ',')
                    ap.p++;
                struct awk_val arg = awk_expr(&ap);
                if (*fp == 'd' || *fp == 'i')
                    printf("%lld", (long long)arg.num);
                else if (*fp == 'f' || *fp == 'g')
                    printf("%g", arg.num);
                else
                    fputs(arg.str, stdout);
                awk_val_free(&arg);
                if (*fp)
                    fp++;
            }
            awk_val_free(&fmt);
            continue;
        }
        /* assignment: name = expr | name += expr | name++ */
        const char *save = ap.p;
        if (isalpha((unsigned char)*ap.p) || *ap.p == '_') {
            const char *start = ap.p;
            while (isalnum((unsigned char)*ap.p) || *ap.p == '_')
                ap.p++;
            size_t nl = (size_t)(ap.p - start);
            char *name = xmalloc(nl + 1);
            memcpy(name, start, nl);
            name[nl] = '\0';
            awk_skip(&ap);
            if (strncmp(ap.p, "++", 2) == 0 || strncmp(ap.p, "--", 2) == 0) {
                struct awk_val *var = awk_var_get(st, name);
                double n = (var ? var->num : 0) + (ap.p[0] == '+' ? 1 : -1);
                ap.p += 2;
                if (var) {
                    awk_val_free(var);
                    *var = awk_num(n);
                }
                free(name);
                continue;
            }
            char aug = 0;
            if ((ap.p[0] == '+' || ap.p[0] == '-' || ap.p[0] == '*') &&
                ap.p[1] == '=')
                aug = ap.p[0];
            if ((*ap.p == '=' && ap.p[1] != '=') || aug) {
                ap.p += aug ? 2 : 1;
                struct awk_val v = awk_expr(&ap);
                struct awk_val *var = awk_var_get(st, name);
                if (var) {
                    double old = var->num;
                    awk_val_free(var);
                    if (aug == '+') *var = awk_num(old + v.num);
                    else if (aug == '-') *var = awk_num(old - v.num);
                    else if (aug == '*') *var = awk_num(old * v.num);
                    else *var = v;
                    if (aug)
                        awk_val_free(&v);
                } else {
                    awk_val_free(&v);
                }
                free(name);
                continue;
            }
            free(name);
            ap.p = save;
        }
        /* bare expression statement: evaluate, discard */
        struct awk_val v = awk_expr(&ap);
        awk_val_free(&v);
        if (st->error)
            return;
    }
}

struct awk_rule {
    int kind; /* 0 main, 1 BEGIN, 2 END */
    char *pattern; /* may be NULL = always */
    char *block;   /* may be NULL = print $0 */
};

static int tool_awk(int argc, char **argv)
{
    const char *usage = "[-F SEP] [-v VAR=VAL] 'PROGRAM' [FILE...]";
    if (help_or_version(argc, argv, usage))
        return 0;
    struct awk_state st;
    memset(&st, 0, sizeof st);
    const char *program = NULL;
    const char **files = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    int nfiles = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0) {
            no_more = true;
        } else if (!no_more && !program && a[0] == '-' && a[1] &&
                   strcmp(a, "-") != 0) {
            if (a[1] == 'F') {
                const char *val = a[2] ? a + 2 : (i + 1 < argc ? argv[++i] : NULL);
                if (!val) { free(files); return usage_error(usage); }
                st.fs = val[0] == '\\' && val[1] == 't' ? '\t' : val[0];
            } else if (a[1] == 'v') {
                const char *val = a[2] ? a + 2 : (i + 1 < argc ? argv[++i] : NULL);
                if (!val) { free(files); return usage_error(usage); }
                const char *eq = strchr(val, '=');
                if (!eq) { free(files); return usage_error(usage); }
                char *name = xmalloc((size_t)(eq - val) + 1);
                memcpy(name, val, (size_t)(eq - val));
                name[eq - val] = '\0';
                struct awk_val *var = awk_var_get(&st, name);
                if (var) {
                    awk_val_free(var);
                    *var = awk_str(eq + 1);
                }
                free(name);
            } else {
                fprintf(stderr, "pawnu: awk: unknown option: %s\n", a);
                free(files);
                return 2;
            }
        } else if (!program) {
            program = a;
        } else {
            files[nfiles++] = a;
        }
    }
    if (!program) {
        free(files);
        return usage_error(usage);
    }
    /* Split program into rules: [pattern] [{ block }] ... */
    struct awk_rule *rules = NULL;
    size_t nrules = 0, caprules = 0;
    const char *p = program;
    while (*p) {
        while (*p == ' ' || *p == '\t' || *p == '\n' || *p == ';')
            p++;
        if (!*p)
            break;
        if (nrules == caprules) {
            caprules = caprules ? caprules * 2 : 8;
            rules = xrealloc(rules, caprules * sizeof *rules);
        }
        struct awk_rule *rule = &rules[nrules];
        memset(rule, 0, sizeof *rule);
        if (strncmp(p, "BEGIN", 5) == 0 &&
            !isalnum((unsigned char)p[5])) {
            rule->kind = 1;
            p += 5;
        } else if (strncmp(p, "END", 3) == 0 &&
                   !isalnum((unsigned char)p[3])) {
            rule->kind = 2;
            p += 3;
        }
        while (*p == ' ' || *p == '\t')
            p++;
        if (*p != '{') {
            /* pattern up to '{' or end of program / newline */
            const char *start = p;
            int depth = 0;
            bool in_str = false, in_re = false;
            while (*p) {
                if (in_str) {
                    if (*p == '"') in_str = false;
                } else if (in_re) {
                    if (*p == '/' && p[-1] != '\\') in_re = false;
                } else if (*p == '"') in_str = true;
                else if (*p == '/' && (p == start || strchr("=~!,( ", p[-1])))
                    in_re = true;
                else if (*p == '(') depth++;
                else if (*p == ')') depth--;
                else if (*p == '{' && depth == 0) break;
                else if (*p == '\n' && depth == 0) break;
                p++;
            }
            size_t n = (size_t)(p - start);
            while (n > 0 && (start[n - 1] == ' ' || start[n - 1] == '\t'))
                n--;
            rule->pattern = xmalloc(n + 1);
            memcpy(rule->pattern, start, n);
            rule->pattern[n] = '\0';
            while (*p == ' ' || *p == '\t' || *p == '\n')
                p++;
        }
        if (*p == '{') {
            const char *start = ++p;
            int depth = 1;
            bool in_str = false;
            while (*p && depth > 0) {
                if (in_str) {
                    if (*p == '"') in_str = false;
                } else if (*p == '"') in_str = true;
                else if (*p == '{') depth++;
                else if (*p == '}') depth--;
                if (depth > 0)
                    p++;
            }
            if (depth != 0) {
                fprintf(stderr, "pawnu: awk: unbalanced braces\n");
                free(files);
                return 2;
            }
            size_t n = (size_t)(p - start);
            rule->block = xmalloc(n + 1);
            memcpy(rule->block, start, n);
            rule->block[n] = '\0';
            p++; /* closing brace */
        }
        nrules++;
    }
    if (nrules == 0) {
        fprintf(stderr, "pawnu: awk: empty program\n");
        free(files);
        return 2;
    }

    st.record = xstrdup("");
    awk_split_fields(&st);
    for (size_t i = 0; i < nrules; i++)
        if (rules[i].kind == 1 && rules[i].block)
            awk_exec_block(&st, rules[i].block);

    int status = 0;
    int ninputs = nfiles ? nfiles : 1;
    for (int fi = 0; fi < ninputs; fi++) {
        const char *label;
        FILE *f = open_input(nfiles ? files[fi] : NULL, &label);
        if (!f) { status = 1; continue; }
        char *line = NULL;
        size_t cap = 0;
        ssize_t got;
        while ((got = getline(&line, &cap, f)) >= 0) {
            bool nl;
            strip_nl(line, &nl);
            free(st.record);
            st.record = xstrdup(line);
            st.nr++;
            awk_split_fields(&st);
            for (size_t i = 0; i < nrules; i++) {
                if (rules[i].kind != 0)
                    continue;
                bool hit = true;
                if (rules[i].pattern && rules[i].pattern[0]) {
                    struct awk_parser ap = {rules[i].pattern, &st};
                    struct awk_val v = awk_expr(&ap);
                    hit = v.num != 0 ||
                          (v.str[0] && strcmp(v.str, "0") != 0 && !v.is_num);
                    awk_val_free(&v);
                }
                if (!hit)
                    continue;
                if (rules[i].block)
                    awk_exec_block(&st, rules[i].block);
                else
                    puts(st.record);
            }
        }
        free(line);
        if (ferror(f)) { err_msg(label); status = 1; }
        if (f != stdin)
            fclose(f);
    }
    for (size_t i = 0; i < nrules; i++)
        if (rules[i].kind == 2 && rules[i].block)
            awk_exec_block(&st, rules[i].block);
    if (st.error) {
        fprintf(stderr, "pawnu: awk: program error\n");
        status = 1;
    }
    for (size_t i = 0; i < nrules; i++) {
        free(rules[i].pattern);
        free(rules[i].block);
    }
    free(rules);
    free(files);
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
    {"grep", tool_grep},   {"sed", tool_sed},     {"awk", tool_awk},
    {"find", tool_find},   {"sort", tool_sort},   {"uniq", tool_uniq},
    {"cut", tool_cut},     {"tr", tool_tr},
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
