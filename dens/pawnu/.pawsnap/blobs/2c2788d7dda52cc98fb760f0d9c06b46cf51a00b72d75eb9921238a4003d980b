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
#define _XOPEN_SOURCE 700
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
#include <grp.h>
#include <netdb.h>
#include <pwd.h>
#include <signal.h>
#include <stdint.h>
#include <sys/ioctl.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/statvfs.h>
#include <sys/utsname.h>
#include <sys/wait.h>
#include <termios.h>
#include <time.h>
#include <utmp.h>
#include <zlib.h>

#define PAWNU_VERSION "0.3.0"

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
    if (m & S_ISUID) out[3] = (m & 0100) ? 's' : 'S';
    if (m & S_ISGID) out[6] = (m & 0010) ? 's' : 'S';
    if (m & S_ISVTX) out[9] = (m & 0001) ? 't' : 'T';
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


/* ---------------- path and file tools ---------------- */

static bool parse_long_strict(const char *s, long *out)
{
    if (!s || !*s)
        return false;
    char *end = NULL;
    errno = 0;
    long v = strtol(s, &end, 10);
    if (errno || !end || *end)
        return false;
    *out = v;
    return true;
}

static char *lexical_absolute(const char *path)
{
    char *joined;
    if (path[0] == '/') {
        joined = xstrdup(path);
    } else {
        char cwd[PATH_MAX];
        if (!getcwd(cwd, sizeof cwd))
            return NULL;
        joined = join_path(cwd, path);
    }
    /* Split into components and fold "." and ".." lexically. */
    struct lines parts = {0};
    char *copy = xstrdup(joined);
    free(joined);
    for (char *tok = strtok(copy, "/"); tok; tok = strtok(NULL, "/")) {
        if (strcmp(tok, ".") == 0)
            continue;
        if (strcmp(tok, "..") == 0) {
            if (parts.n)
                free(parts.items[--parts.n]);
            continue;
        }
        lines_push(&parts, tok);
    }
    free(copy);
    size_t len = 2;
    for (size_t i = 0; i < parts.n; i++)
        len += strlen(parts.items[i]) + 1;
    char *out = xmalloc(len);
    out[0] = '\0';
    if (parts.n == 0)
        strcpy(out, "/");
    for (size_t i = 0; i < parts.n; i++) {
        strcat(out, "/");
        strcat(out, parts.items[i]);
    }
    lines_free(&parts);
    return out;
}

/* Canonicalise the longest existing prefix, fold the rest lexically. */
static char *canonical_path(const char *path, int mode)
{
    /* mode: 0 = prefix may exist, 1 = whole path must exist,
       2 = purely lexical */
    if (mode == 2)
        return lexical_absolute(path);
    char *resolved = realpath(path, NULL);
    if (resolved)
        return resolved;
    if (mode == 1)
        return NULL;
    char *abs = lexical_absolute(path);
    if (!abs)
        return NULL;
    /* Walk up until a prefix resolves, then re-append the tail. */
    char *work = xstrdup(abs);
    struct lines tail = {0};
    char *base = NULL;
    for (;;) {
        base = realpath(work, NULL);
        if (base)
            break;
        char *slash = strrchr(work, '/');
        if (!slash || slash == work) {
            base = xstrdup("/");
            if (slash == work && work[1])
                lines_push(&tail, work + 1);
            break;
        }
        /* prepend component to tail */
        struct lines nt = {0};
        lines_push(&nt, slash + 1);
        for (size_t i = 0; i < tail.n; i++)
            lines_push(&nt, tail.items[i]);
        lines_free(&tail);
        tail = nt;
        *slash = '\0';
    }
    char *out = base;
    for (size_t i = 0; i < tail.n; i++) {
        if (strcmp(tail.items[i], ".") == 0)
            continue;
        if (strcmp(tail.items[i], "..") == 0) {
            char *slash = strrchr(out, '/');
            if (slash && slash != out)
                *slash = '\0';
            else if (slash)
                slash[1] = '\0';
            continue;
        }
        char *next = join_path(out, tail.items[i]);
        free(out);
        out = next;
    }
    lines_free(&tail);
    free(work);
    free(abs);
    return out;
}

static int tool_basename(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-a] [-s SUFFIX] NAME [SUFFIX]"))
        return 0;
    bool all = false;
    const char *suffix = NULL;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (!no_more && strcmp(a, "-a") == 0)
            all = true;
        else if (!no_more && strcmp(a, "-s") == 0 && i + 1 < argc) {
            suffix = argv[++i];
            all = true;
        } else if (!no_more && strncmp(a, "--suffix=", 9) == 0) {
            suffix = a + 9;
            all = true;
        } else if (!no_more && a[0] == '-' && a[1] && ops.n == 0 &&
                   a[1] != '/') {
            /* unknown flag only before first operand; names may
               legitimately start with '-' after -- */
            bool known = true;
            for (const char *p = a + 1; *p; p++)
                if (*p != 'a' && *p != 'z')
                    known = false;
            if (!known) {
                fprintf(stderr, "pawnu: basename: unknown option: %s\n", a);
                free(ops.items);
                return 2;
            }
            all = true;
        } else
            ops.items[ops.n++] = a;
    }
    if (ops.n == 0 || (!all && ops.n > 2)) {
        free(ops.items);
        return usage_error("[-a] [-s SUFFIX] NAME [SUFFIX]");
    }
    const char *sfx = suffix;
    int count = ops.n;
    if (!all && ops.n == 2) {
        sfx = ops.items[1];
        count = 1;
    }
    for (int i = 0; i < count; i++) {
        char *bn = base_name(ops.items[i]);
        if (sfx && *sfx) {
            size_t bl = strlen(bn), sl = strlen(sfx);
            if (bl > sl && strcmp(bn + bl - sl, sfx) == 0)
                bn[bl - sl] = '\0';
        }
        puts(bn);
        free(bn);
    }
    free(ops.items);
    return 0;
}

static int tool_dirname(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-z] NAME..."))
        return 0;
    bool zero = false;
    int start = 1;
    while (start < argc && strcmp(argv[start], "-z") == 0) {
        zero = true;
        start++;
    }
    if (start < argc && strcmp(argv[start], "--") == 0)
        start++;
    if (start >= argc)
        return usage_error("[-z] NAME...");
    for (int i = start; i < argc; i++) {
        const char *path = argv[i];
        size_t len = strlen(path);
        while (len > 1 && path[len - 1] == '/')
            len--;
        const char *slash = NULL;
        for (size_t j = 0; j < len; j++)
            if (path[j] == '/')
                slash = path + j;
        if (!slash) {
            fputs(".", stdout);
        } else if (slash == path) {
            /* "/name" or "//name": keep one or two slashes */
            if (len > 2 && path[1] == '/' && path[2] != '/')
                fputs("//", stdout);
            else
                fputs("/", stdout);
        } else {
            size_t dlen = (size_t)(slash - path);
            while (dlen > 1 && path[dlen - 1] == '/')
                dlen--;
            fwrite(path, 1, dlen, stdout);
        }
        putchar(zero ? '\0' : '\n');
    }
    return 0;
}

static int tool_realpath(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-e] [-m] [-q] PATH..."))
        return 0;
    int mode = 0;
    bool quiet = false;
    struct operands ops;
    bool fl[3] = {false, false, false};
    if (collect_operands(argc, argv, "emq", fl, &ops) < 0) {
        free(ops.items);
        return 2;
    }
    if (fl[0]) mode = 1;
    if (fl[1]) mode = 2;
    quiet = fl[2];
    if (ops.n == 0) {
        free(ops.items);
        return usage_error("[-e] [-m] [-q] PATH...");
    }
    int status = 0;
    for (int i = 0; i < ops.n; i++) {
        char *out = canonical_path(ops.items[i], mode);
        if (!out) {
            if (!quiet)
                err_msg(ops.items[i]);
            status = 1;
            continue;
        }
        puts(out);
        free(out);
    }
    free(ops.items);
    return status;
}

static int tool_readlink(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-f] [-e] [-m] [-n] PATH..."))
        return 0;
    int mode = -1; /* -1 plain, else canonical_path mode */
    bool no_newline = false;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (!no_more && a[0] == '-' && a[1]) {
            for (const char *p = a + 1; *p; p++) {
                if (*p == 'f') mode = 0;
                else if (*p == 'e') mode = 1;
                else if (*p == 'm') mode = 2;
                else if (*p == 'n') no_newline = true;
                else {
                    fprintf(stderr,
                            "pawnu: readlink: unknown option: -%c\n", *p);
                    free(ops.items);
                    return 2;
                }
            }
        } else
            ops.items[ops.n++] = a;
    }
    if (ops.n == 0) {
        free(ops.items);
        return usage_error("[-f] [-e] [-m] [-n] PATH...");
    }
    int status = 0;
    for (int i = 0; i < ops.n; i++) {
        if (mode >= 0) {
            char *out = canonical_path(ops.items[i], mode);
            if (!out) {
                status = 1;
                continue;
            }
            fputs(out, stdout);
            free(out);
        } else {
            char buf[PATH_MAX];
            ssize_t n = readlink(ops.items[i], buf, sizeof buf - 1);
            if (n < 0) {
                status = 1;
                continue;
            }
            buf[n] = '\0';
            fputs(buf, stdout);
        }
        if (!no_newline)
            putchar('\n');
    }
    free(ops.items);
    return status;
}

static int tool_ln(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-s] [-f] [-v] TARGET [LINK_NAME]"))
        return 0;
    bool fl[4] = {false, false, false, false}; /* s f v n */
    struct operands ops;
    if (collect_operands(argc, argv, "sfvn", fl, &ops) < 0) {
        free(ops.items);
        return 2;
    }
    if (ops.n == 0) {
        free(ops.items);
        return usage_error("[-s] [-f] [-v] TARGET [LINK_NAME]");
    }
    int status = 0;
    for (int i = 0; i < ops.n; i++) {
        const char *target = ops.items[i];
        char *dest_alloc = NULL;
        const char *dest;
        if (ops.n == 1) {
            char *bn = base_name(target);
            dest_alloc = bn;
            dest = bn;
        } else if (i == ops.n - 1 && ops.n > 2) {
            break; /* last operand is the directory */
        } else if (ops.n == 2 && !is_dir_path(ops.items[1])) {
            dest = ops.items[1];
            i = ops.n; /* only one link to make */
        } else {
            char *bn = base_name(target);
            dest_alloc = join_path(ops.items[ops.n - 1], bn);
            free(bn);
            dest = dest_alloc;
        }
        struct stat st;
        if (lstat(dest, &st) == 0) {
            if (!fl[1]) {
                fprintf(stderr, "pawnu: ln: %s: file exists\n", dest);
                status = 1;
                free(dest_alloc);
                continue;
            }
            if (S_ISDIR(st.st_mode) && !fl[3]) {
                fprintf(stderr, "pawnu: ln: %s: is a directory\n", dest);
                status = 1;
                free(dest_alloc);
                continue;
            }
            unlink(dest);
        }
        int rc = fl[0] ? symlink(target, dest) : link(target, dest);
        if (rc < 0) {
            err_msg(dest);
            status = 1;
        } else if (fl[2]) {
            printf("'%s' -> '%s'\n", dest, target);
        }
        free(dest_alloc);
    }
    free(ops.items);
    return status;
}

/* Apply one symbolic chmod clause set to a mode. Returns new mode
   or (mode_t)-1 on a parse error. */
static mode_t chmod_symbolic(mode_t mode, const char *spec, bool is_dir)
{
    const char *p = spec;
    while (*p) {
        unsigned who = 0;
        bool any_who = false;
        while (*p && strchr("ugoa", *p)) {
            any_who = true;
            if (*p == 'u') who |= 4;
            else if (*p == 'g') who |= 2;
            else if (*p == 'o') who |= 1;
            else who |= 7;
            p++;
        }
        if (!any_who)
            who = 7;
        if (!*p || !strchr("+-=", *p))
            return (mode_t)-1;
        while (*p && strchr("+-=", *p)) {
            char op = *p++;
            mode_t bits = 0;
            mode_t special = 0;
            bool copy = false;
            mode_t copy_bits = 0;
            while (*p && strchr("rwxXstugo", *p)) {
                char c = *p++;
                if (c == 'r') bits |= 0444;
                else if (c == 'w') bits |= 0222;
                else if (c == 'x') bits |= 0111;
                else if (c == 'X') {
                    if (is_dir || (mode & 0111))
                        bits |= 0111;
                } else if (c == 's') special |= 06000;
                else if (c == 't') special |= 01000;
                else { /* copy from u/g/o */
                    copy = true;
                    int shift = c == 'u' ? 6 : c == 'g' ? 3 : 0;
                    mode_t tri = (mode >> shift) & 7;
                    copy_bits |= tri << 6 | tri << 3 | tri;
                }
            }
            if (copy)
                bits = copy_bits;
            mode_t mask = 0;
            if (who & 4) mask |= 0700 | 04000;
            if (who & 2) mask |= 0070 | 02000;
            if (who & 1) mask |= 0007;
            if (who & 1)
                mask |= 01000; /* sticky follows "o"/"a" loosely */
            mode_t apply = (bits & mask) | (special & mask);
            if (op == '+')
                mode |= apply;
            else if (op == '-')
                mode &= ~apply;
            else
                mode = (mode & ~mask) | apply;
        }
        if (*p == ',')
            p++;
        else if (*p)
            return (mode_t)-1;
    }
    return mode;
}

static int chmod_one(const char *path, const char *spec, bool verbose,
                     bool changes)
{
    struct stat st;
    if (stat(path, &st) < 0) {
        err_msg(path);
        return 1;
    }
    mode_t want;
    bool octal = spec[0] >= '0' && spec[0] <= '7';
    if (octal) {
        char *end = NULL;
        long v = strtol(spec, &end, 8);
        if (!end || *end || v < 0 || v > 07777) {
            fprintf(stderr, "pawnu: chmod: invalid mode: %s\n", spec);
            return 2;
        }
        want = (mode_t)v;
    } else {
        want = chmod_symbolic(st.st_mode & 07777, spec, S_ISDIR(st.st_mode));
        if (want == (mode_t)-1) {
            fprintf(stderr, "pawnu: chmod: invalid mode: %s\n", spec);
            return 2;
        }
    }
    if (chmod(path, want) < 0) {
        err_msg(path);
        return 1;
    }
    if (verbose || (changes && want != (st.st_mode & 07777)))
        printf("mode of '%s' changed to %04o\n", path, (unsigned)want);
    return 0;
}

static int chmod_walk(const char *path, const char *spec, bool rec,
                      bool verbose, bool changes)
{
    int status = chmod_one(path, spec, verbose, changes);
    if (!rec)
        return status;
    struct stat st;
    if (lstat(path, &st) < 0 || !S_ISDIR(st.st_mode))
        return status;
    DIR *d = opendir(path);
    if (!d)
        return 1;
    struct dirent *e;
    while ((e = readdir(d)) != NULL) {
        if (strcmp(e->d_name, ".") == 0 || strcmp(e->d_name, "..") == 0)
            continue;
        char *child = join_path(path, e->d_name);
        struct stat cst;
        if (lstat(child, &cst) == 0 && !S_ISLNK(cst.st_mode)) {
            if (chmod_walk(child, spec, rec, verbose, changes))
                status = 1;
        }
        free(child);
    }
    closedir(d);
    return status;
}

static int tool_chmod(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-R] [-v] [-c] MODE FILE..."))
        return 0;
    bool rec = false, verbose = false, changes = false;
    int i = 1;
    while (i < argc && argv[i][0] == '-' && argv[i][1] &&
           strchr("Rvc", argv[i][1]) && !strchr(argv[i], '+') &&
           !strchr(argv[i], '=') &&
           argv[i][strspn(argv[i] + 1, "Rvc") + 1] == '\0') {
        for (const char *p = argv[i] + 1; *p; p++) {
            if (*p == 'R') rec = true;
            else if (*p == 'v') verbose = true;
            else changes = true;
        }
        i++;
    }
    if (i < argc && strcmp(argv[i], "--") == 0)
        i++;
    if (i + 1 >= argc)
        return usage_error("[-R] [-v] [-c] MODE FILE...");
    const char *spec = argv[i++];
    int status = 0;
    for (; i < argc; i++) {
        int rc = chmod_walk(argv[i], spec, rec, verbose, changes);
        if (rc == 2)
            return 2;
        if (rc)
            status = 1;
    }
    return status;
}

static bool lookup_user(const char *name, uid_t *out)
{
    long v;
    if (parse_long_strict(name, &v)) {
        *out = (uid_t)v;
        return true;
    }
    struct passwd *pw = getpwnam(name);
    if (!pw)
        return false;
    *out = pw->pw_uid;
    return true;
}

static bool lookup_group(const char *name, gid_t *out)
{
    long v;
    if (parse_long_strict(name, &v)) {
        *out = (gid_t)v;
        return true;
    }
    struct group *gr = getgrnam(name);
    if (!gr)
        return false;
    *out = gr->gr_gid;
    return true;
}

static int chown_walk(const char *path, uid_t uid, gid_t gid, bool rec,
                      bool no_deref, bool verbose)
{
    int rc = no_deref ? lchown(path, uid, gid) : chown(path, uid, gid);
    int status = 0;
    if (rc < 0) {
        err_msg(path);
        status = 1;
    } else if (verbose) {
        printf("ownership of '%s' changed\n", path);
    }
    if (!rec)
        return status;
    struct stat st;
    if (lstat(path, &st) < 0 || !S_ISDIR(st.st_mode))
        return status;
    DIR *d = opendir(path);
    if (!d)
        return 1;
    struct dirent *e;
    while ((e = readdir(d)) != NULL) {
        if (strcmp(e->d_name, ".") == 0 || strcmp(e->d_name, "..") == 0)
            continue;
        char *child = join_path(path, e->d_name);
        if (chown_walk(child, uid, gid, rec, no_deref, verbose))
            status = 1;
        free(child);
    }
    closedir(d);
    return status;
}

static int tool_chown(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-R] [-v] [-h] OWNER[:GROUP] FILE..."))
        return 0;
    bool fl[3] = {false, false, false}; /* R v h */
    struct operands ops;
    if (collect_operands(argc, argv, "Rvh", fl, &ops) < 0) {
        free(ops.items);
        return 2;
    }
    if (ops.n < 2) {
        free(ops.items);
        return usage_error("[-R] [-v] [-h] OWNER[:GROUP] FILE...");
    }
    char *spec = xstrdup(ops.items[0]);
    uid_t uid = (uid_t)-1;
    gid_t gid = (gid_t)-1;
    char *colon = strchr(spec, ':');
    if (!colon)
        colon = strchr(spec, '.');
    if (colon) {
        *colon = '\0';
        if (colon[1] && !lookup_group(colon + 1, &gid)) {
            fprintf(stderr, "pawnu: chown: invalid group: %s\n", colon + 1);
            free(spec);
            free(ops.items);
            return 2;
        }
    }
    if (spec[0] && !lookup_user(spec, &uid)) {
        fprintf(stderr, "pawnu: chown: invalid user: %s\n", spec);
        free(spec);
        free(ops.items);
        return 2;
    }
    int status = 0;
    for (int i = 1; i < ops.n; i++)
        if (chown_walk(ops.items[i], uid, gid, fl[0], fl[2], fl[1]))
            status = 1;
    free(spec);
    free(ops.items);
    return status;
}

static const char *file_type_name(mode_t m)
{
    if (S_ISREG(m)) return "regular file";
    if (S_ISDIR(m)) return "directory";
    if (S_ISLNK(m)) return "symbolic link";
    if (S_ISCHR(m)) return "character special file";
    if (S_ISBLK(m)) return "block special file";
    if (S_ISFIFO(m)) return "fifo";
    if (S_ISSOCK(m)) return "socket";
    return "unknown";
}


static const char *user_name(uid_t uid, char *buf, size_t n)
{
    struct passwd *pw = getpwuid(uid);
    if (pw)
        return pw->pw_name;
    snprintf(buf, n, "%u", (unsigned)uid);
    return buf;
}

static const char *group_name(gid_t gid, char *buf, size_t n)
{
    struct group *gr = getgrgid(gid);
    if (gr)
        return gr->gr_name;
    snprintf(buf, n, "%u", (unsigned)gid);
    return buf;
}

static void stat_format(const char *fmt, const char *path,
                        const struct stat *st)
{
    char ms[11], ub[32], gb[32], tb[64];
    mode_string(st->st_mode, ms);
    for (const char *p = fmt; *p; p++) {
        if (*p != '%') {
            putchar(*p);
            continue;
        }
        p++;
        if (!*p)
            break;
        struct tm tmv;
        time_t t;
        switch (*p) {
        case '%': putchar('%'); break;
        case 'n': fputs(path, stdout); break;
        case 's': printf("%lld", (long long)st->st_size); break;
        case 'F': fputs(file_type_name(st->st_mode), stdout); break;
        case 'a': printf("%o", (unsigned)(st->st_mode & 07777)); break;
        case 'A': fputs(ms, stdout); break;
        case 'u': printf("%u", (unsigned)st->st_uid); break;
        case 'U': fputs(user_name(st->st_uid, ub, sizeof ub), stdout); break;
        case 'g': printf("%u", (unsigned)st->st_gid); break;
        case 'G': fputs(group_name(st->st_gid, gb, sizeof gb), stdout); break;
        case 'h': printf("%llu", (unsigned long long)st->st_nlink); break;
        case 'i': printf("%llu", (unsigned long long)st->st_ino); break;
        case 'd': printf("%llu", (unsigned long long)st->st_dev); break;
        case 'b': printf("%lld", (long long)st->st_blocks); break;
        case 'B': printf("%ld", (long)st->st_blksize); break;
        case 'o': printf("%ld", (long)st->st_blksize); break;
        case 'X': printf("%lld", (long long)st->st_atime); break;
        case 'Y': printf("%lld", (long long)st->st_mtime); break;
        case 'Z': printf("%lld", (long long)st->st_ctime); break;
        case 'x': case 'y': case 'z':
            t = *p == 'x' ? st->st_atime :
                *p == 'y' ? st->st_mtime : st->st_ctime;
            localtime_r(&t, &tmv);
            strftime(tb, sizeof tb, "%Y-%m-%d %H:%M:%S %z", &tmv);
            fputs(tb, stdout);
            break;
        default:
            putchar('%');
            putchar(*p);
            break;
        }
    }
    putchar('\n');
}

static int tool_stat(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-c FORMAT] [-t] FILE..."))
        return 0;
    const char *fmt = NULL;
    bool terse = false, deref = true;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (!no_more && strcmp(a, "-c") == 0 && i + 1 < argc)
            fmt = argv[++i];
        else if (!no_more && strncmp(a, "--format=", 9) == 0)
            fmt = a + 9;
        else if (!no_more && strcmp(a, "-t") == 0)
            terse = true;
        else if (!no_more && strcmp(a, "-L") == 0)
            deref = true;
        else if (!no_more && a[0] == '-' && a[1] && ops.n == 0) {
            fprintf(stderr, "pawnu: stat: unknown option: %s\n", a);
            free(ops.items);
            return 2;
        } else
            ops.items[ops.n++] = a;
    }
    if (ops.n == 0) {
        free(ops.items);
        return usage_error("[-c FORMAT] [-t] FILE...");
    }
    int status = 0;
    for (int i = 0; i < ops.n; i++) {
        struct stat st;
        /* stat follows links only when the target exists; fall back
           to lstat so a dangling link still reports itself. */
        if ((deref ? stat(ops.items[i], &st) : lstat(ops.items[i], &st)) < 0 &&
            lstat(ops.items[i], &st) < 0) {
            err_msg(ops.items[i]);
            status = 1;
            continue;
        }
        if (fmt) {
            stat_format(fmt, ops.items[i], &st);
            continue;
        }
        if (terse) {
            printf("%s %lld %lld %o %u %u %llu %llu %llu %lld %lld %lld "
                   "%ld\n",
                   ops.items[i], (long long)st.st_size,
                   (long long)st.st_blocks,
                   (unsigned)(st.st_mode & 07777), (unsigned)st.st_uid,
                   (unsigned)st.st_gid, (unsigned long long)st.st_dev,
                   (unsigned long long)st.st_ino,
                   (unsigned long long)st.st_nlink,
                   (long long)st.st_atime, (long long)st.st_mtime,
                   (long long)st.st_ctime, (long)st.st_blksize);
            continue;
        }
        char ms[11], ub[32], gb[32], tb[64];
        mode_string(st.st_mode, ms);
        printf("  File: %s", ops.items[i]);
        if (S_ISLNK(st.st_mode)) {
            char buf[PATH_MAX];
            ssize_t n = readlink(ops.items[i], buf, sizeof buf - 1);
            if (n >= 0) {
                buf[n] = '\0';
                printf(" -> %s", buf);
            }
        }
        printf("\n  Size: %-12lld Blocks: %-10lld IO Block: %-6ld %s\n",
               (long long)st.st_size, (long long)st.st_blocks,
               (long)st.st_blksize, file_type_name(st.st_mode));
        printf("Device: %llxh/%llud  Inode: %-12llu Links: %llu\n",
               (unsigned long long)st.st_dev,
               (unsigned long long)st.st_dev,
               (unsigned long long)st.st_ino,
               (unsigned long long)st.st_nlink);
        printf("Access: (%04o/%s)  Uid: (%5u/%8s)  Gid: (%5u/%8s)\n",
               (unsigned)(st.st_mode & 07777), ms, (unsigned)st.st_uid,
               user_name(st.st_uid, ub, sizeof ub), (unsigned)st.st_gid,
               group_name(st.st_gid, gb, sizeof gb));
        const char *labels[3] = {"Access", "Modify", "Change"};
        time_t times[3] = {st.st_atime, st.st_mtime, st.st_ctime};
        for (int k = 0; k < 3; k++) {
            struct tm tmv;
            localtime_r(&times[k], &tmv);
            strftime(tb, sizeof tb, "%Y-%m-%d %H:%M:%S %z", &tmv);
            printf("%s: %s\n", labels[k], tb);
        }
    }
    free(ops.items);
    return status;
}

static const char *sniff_type(const unsigned char *b, size_t n,
                              bool *is_text)
{
    *is_text = false;
    if (n == 0)
        return "empty";
    if (n >= 4 && b[0] == 0x7f && memcmp(b + 1, "ELF", 3) == 0)
        return "ELF executable";
    if (n >= 8 && memcmp(b, "\x89PNG\r\n\x1a\n", 8) == 0)
        return "PNG image data";
    if (n >= 3 && b[0] == 0xff && b[1] == 0xd8 && b[2] == 0xff)
        return "JPEG image data";
    if (n >= 6 && (memcmp(b, "GIF87a", 6) == 0 ||
                   memcmp(b, "GIF89a", 6) == 0))
        return "GIF image data";
    if (n >= 4 && memcmp(b, "%PDF", 4) == 0)
        return "PDF document";
    if (n >= 4 && memcmp(b, "PK\x03\x04", 4) == 0)
        return "Zip archive data";
    if (n >= 2 && b[0] == 0x1f && b[1] == 0x8b)
        return "gzip compressed data";
    if (n >= 6 && memcmp(b, "\xfd" "7zXZ\x00", 6) == 0)
        return "XZ compressed data";
    if (n >= 3 && memcmp(b, "BZh", 3) == 0)
        return "bzip2 compressed data";
    if (n >= 262 && memcmp(b + 257, "ustar", 5) == 0)
        return "POSIX tar archive";
    if (n >= 2 && b[0] == '#' && b[1] == '!')
        return "script text executable";
    bool text = true, utf8 = false;
    for (size_t i = 0; i < n; i++) {
        unsigned char c = b[i];
        if (c == 0) { text = false; break; }
        if (c >= 0x80) utf8 = true;
        else if (c < 0x20 && c != '\n' && c != '\t' && c != '\r' &&
                 c != '\f' && c != '\b' && c != 0x1b)
            text = false;
    }
    *is_text = text;
    if (text)
        return utf8 ? "UTF-8 text" : "ASCII text";
    return "data";
}

static const char *sniff_mime(const char *desc)
{
    if (strstr(desc, "ELF")) return "application/x-executable";
    if (strstr(desc, "PNG")) return "image/png";
    if (strstr(desc, "JPEG")) return "image/jpeg";
    if (strstr(desc, "GIF")) return "image/gif";
    if (strstr(desc, "PDF")) return "application/pdf";
    if (strstr(desc, "Zip")) return "application/zip";
    if (strstr(desc, "gzip")) return "application/gzip";
    if (strstr(desc, "XZ")) return "application/x-xz";
    if (strstr(desc, "bzip2")) return "application/x-bzip2";
    if (strstr(desc, "tar")) return "application/x-tar";
    if (strstr(desc, "empty")) return "inode/x-empty";
    if (strstr(desc, "directory")) return "inode/directory";
    if (strstr(desc, "symbolic")) return "inode/symlink";
    if (strstr(desc, "text") || strstr(desc, "script"))
        return "text/plain";
    return "application/octet-stream";
}

static int tool_file(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-b] [-i] FILE..."))
        return 0;
    bool fl[2] = {false, false}; /* b i */
    struct operands ops;
    if (collect_operands(argc, argv, "bi", fl, &ops) < 0) {
        free(ops.items);
        return 2;
    }
    if (ops.n == 0) {
        free(ops.items);
        return usage_error("[-b] [-i] FILE...");
    }
    int status = 0;
    for (int i = 0; i < ops.n; i++) {
        const char *path = ops.items[i];
        char desc[PATH_MAX + 64];
        struct stat st;
        if (strcmp(path, "-") == 0) {
            unsigned char buf[8192];
            ssize_t n = read(STDIN_FILENO, buf, sizeof buf);
            bool text;
            const char *d = sniff_type(buf, n > 0 ? (size_t)n : 0, &text);
            snprintf(desc, sizeof desc, "%s", d);
            path = "/dev/stdin";
        } else if (lstat(path, &st) < 0) {
            snprintf(desc, sizeof desc, "cannot open (%s)",
                     strerror(errno));
            status = 1;
        } else if (S_ISDIR(st.st_mode)) {
            snprintf(desc, sizeof desc, "directory");
        } else if (S_ISLNK(st.st_mode)) {
            char buf[PATH_MAX];
            ssize_t n = readlink(path, buf, sizeof buf - 1);
            if (n >= 0) buf[n] = '\0'; else buf[0] = '\0';
            snprintf(desc, sizeof desc, "symbolic link to %s", buf);
        } else if (!S_ISREG(st.st_mode)) {
            snprintf(desc, sizeof desc, "%s", file_type_name(st.st_mode));
        } else {
            FILE *f = fopen(path, "rb");
            if (!f) {
                snprintf(desc, sizeof desc, "cannot open (%s)",
                         strerror(errno));
                status = 1;
            } else {
                unsigned char buf[8192];
                size_t n = fread(buf, 1, sizeof buf, f);
                fclose(f);
                bool text;
                const char *d = sniff_type(buf, n, &text);
                if (strcmp(d, "ELF executable") == 0 && n >= 20) {
                    snprintf(desc, sizeof desc, "ELF %d-bit %s executable",
                             buf[4] == 2 ? 64 : 32,
                             buf[5] == 2 ? "MSB" : "LSB");
                } else if (strcmp(d, "script text executable") == 0) {
                    char line[128];
                    size_t ln = 0;
                    while (ln < n && ln < sizeof line - 1 && buf[ln] != '\n')
                        ln++;
                    memcpy(line, buf, ln);
                    line[ln] = '\0';
                    snprintf(desc, sizeof desc, "%s script text executable",
                             line + 2);
                } else {
                    snprintf(desc, sizeof desc, "%s", d);
                }
            }
        }
        if (!fl[0])
            printf("%s: ", path);
        puts(fl[1] ? sniff_mime(desc) : desc);
    }
    free(ops.items);
    return status;
}

static void human_size(double v, char *buf, size_t n)
{
    const char *units = "KMGTPE";
    int u = -1;
    while (v >= 1024.0 && u < 5) {
        v /= 1024.0;
        u++;
    }
    if (u < 0)
        snprintf(buf, n, "%.0f", v);
    else if (v >= 100.0)
        snprintf(buf, n, "%.0f%c", v, units[u]);
    else
        snprintf(buf, n, "%.1f%c", v, units[u]);
}

struct du_ctx {
    bool summary, human, all, apparent;
    long max_depth;
    long block_size; /* output unit in bytes */
    ino_t *seen;
    size_t nseen, capseen;
};

static bool du_seen(struct du_ctx *c, ino_t ino, dev_t dev)
{
    (void)dev;
    for (size_t i = 0; i < c->nseen; i++)
        if (c->seen[i] == ino)
            return true;
    if (c->nseen == c->capseen) {
        c->capseen = c->capseen ? c->capseen * 2 : 128;
        c->seen = xrealloc(c->seen, c->capseen * sizeof *c->seen);
    }
    c->seen[c->nseen++] = ino;
    return false;
}

static void du_print(struct du_ctx *c, long long bytes, const char *path)
{
    if (c->human) {
        char buf[32];
        human_size((double)bytes, buf, sizeof buf);
        printf("%s\t%s\n", buf, path);
    } else {
        long long units = (bytes + c->block_size - 1) / c->block_size;
        printf("%lld\t%s\n", units, path);
    }
}

static long long du_walk(struct du_ctx *c, const char *path, long depth,
                         int *status)
{
    struct stat st;
    if (lstat(path, &st) < 0) {
        err_msg(path);
        *status = 1;
        return 0;
    }
    long long mine = c->apparent ? (long long)st.st_size
                                 : (long long)st.st_blocks * 512;
    if (S_ISREG(st.st_mode) && st.st_nlink > 1 &&
        du_seen(c, st.st_ino, st.st_dev))
        mine = 0;
    long long total = mine;
    if (S_ISDIR(st.st_mode)) {
        DIR *d = opendir(path);
        if (!d) {
            err_msg(path);
            *status = 1;
        } else {
            struct dirent *e;
            while ((e = readdir(d)) != NULL) {
                if (strcmp(e->d_name, ".") == 0 ||
                    strcmp(e->d_name, "..") == 0)
                    continue;
                char *child = join_path(path, e->d_name);
                total += du_walk(c, child, depth + 1, status);
                free(child);
            }
            closedir(d);
        }
        if (!c->summary &&
            (c->max_depth < 0 || depth <= c->max_depth))
            du_print(c, total, path);
    } else if (c->all && !c->summary && depth > 0 &&
               (c->max_depth < 0 || depth <= c->max_depth)) {
        du_print(c, total, path);
    }
    return total;
}

static int tool_du(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-s] [-h] [-a] [-c] [-b] [PATH...]"))
        return 0;
    struct du_ctx c = {0};
    c.max_depth = -1;
    c.block_size = 1024;
    bool total_flag = false;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (!no_more && strncmp(a, "--max-depth=", 12) == 0)
            parse_long_strict(a + 12, &c.max_depth);
        else if (!no_more && a[0] == '-' && a[1]) {
            for (const char *p = a + 1; *p; p++) {
                if (*p == 's') c.summary = true;
                else if (*p == 'h') c.human = true;
                else if (*p == 'a') c.all = true;
                else if (*p == 'c') total_flag = true;
                else if (*p == 'b') { c.apparent = true; c.block_size = 1; }
                else if (*p == 'k') c.block_size = 1024;
                else if (*p == 'm') c.block_size = 1024 * 1024;
                else if (*p == 'd' && p[1]) {
                    parse_long_strict(p + 1, &c.max_depth);
                    break;
                } else {
                    fprintf(stderr, "pawnu: du: unknown option: -%c\n", *p);
                    free(ops.items);
                    return 2;
                }
            }
        } else
            ops.items[ops.n++] = a;
    }
    if (c.summary && c.all) {
        err_plain("cannot both summarize and show all entries");
        free(ops.items);
        return 2;
    }
    int status = 0;
    long long grand = 0;
    int n = ops.n ? ops.n : 1;
    for (int i = 0; i < n; i++) {
        const char *path = ops.n ? ops.items[i] : ".";
        long long sub = du_walk(&c, path, 0, &status);
        grand += sub;
        if (c.summary)
            du_print(&c, sub, path);
        else if (!is_dir_path(path)) {
            struct stat st;
            if (lstat(path, &st) == 0)
                du_print(&c, sub, path);
        }
    }
    if (total_flag)
        du_print(&c, grand, "total");
    free(c.seen);
    free(ops.items);
    return status;
}

static void df_row(const char *fs, const char *mount, bool human,
                   long unit)
{
    struct statvfs v;
    if (statvfs(mount, &v) < 0) {
        err_msg(mount);
        return;
    }
    double total = (double)v.f_blocks * (double)v.f_frsize;
    double avail = (double)v.f_bavail * (double)v.f_frsize;
    double freeb = (double)v.f_bfree * (double)v.f_frsize;
    double used = total - freeb;
    int pct = total > 0 ? (int)(100.0 * used / (used + avail) + 0.5) : 0;
    if (used + avail == 0)
        pct = 0;
    if (human) {
        char tb[32], ub[32], ab[32];
        human_size(total, tb, sizeof tb);
        human_size(used, ub, sizeof ub);
        human_size(avail, ab, sizeof ab);
        printf("%-20s %8s %8s %8s %4d%% %s\n", fs, tb, ub, ab, pct, mount);
    } else {
        printf("%-20s %10lld %10lld %10lld %4d%% %s\n", fs,
               (long long)(total / unit), (long long)(used / unit),
               (long long)(avail / unit), pct, mount);
    }
}

static int tool_df(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-h] [-k] [-m] [-P] [PATH...]"))
        return 0;
    bool human = false;
    long unit = 1024;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (!no_more && a[0] == '-' && a[1]) {
            for (const char *p = a + 1; *p; p++) {
                if (*p == 'h') human = true;
                else if (*p == 'k') { human = false; unit = 1024; }
                else if (*p == 'm') { human = false; unit = 1024 * 1024; }
                else if (*p == 'P' || *p == 'T' || *p == 'a') { }
                else {
                    fprintf(stderr, "pawnu: df: unknown option: -%c\n", *p);
                    free(ops.items);
                    return 2;
                }
            }
        } else
            ops.items[ops.n++] = a;
    }
    if (human)
        printf("%-20s %8s %8s %8s %5s %s\n", "Filesystem", "Size", "Used",
               "Avail", "Use%", "Mounted on");
    else
        printf("%-20s %10s %10s %10s %5s %s\n", "Filesystem",
               unit == 1024 ? "1K-blocks" : "1M-blocks", "Used",
               "Available", "Use%", "Mounted on");
    int status = 0;
    if (ops.n) {
        for (int i = 0; i < ops.n; i++) {
            struct stat st;
            if (stat(ops.items[i], &st) < 0) {
                err_msg(ops.items[i]);
                status = 1;
                continue;
            }
            /* Find the mount point by walking up to a device change. */
            char *abs = canonical_path(ops.items[i], 0);
            char *mount = xstrdup(abs ? abs : ops.items[i]);
            dev_t dev = st.st_dev;
            for (;;) {
                char *slash = strrchr(mount, '/');
                if (!slash || slash == mount)
                    break;
                *slash = '\0';
                struct stat pst;
                if (stat(mount, &pst) < 0 || pst.st_dev != dev) {
                    *slash = '/';
                    break;
                }
            }
            if (mount[0] == '\0')
                strcpy(mount, "/");
            char fsname[256];
            snprintf(fsname, sizeof fsname, "%s", ops.items[i]);
            FILE *mf = fopen("/proc/mounts", "r");
            if (mf) {
                char *mline = NULL;
                size_t mcap = 0;
                size_t best = 0;
                while (getline(&mline, &mcap, mf) >= 0) {
                    char mfs[256], mmount[PATH_MAX];
                    if (sscanf(mline, "%255s %4095s", mfs, mmount) != 2)
                        continue;
                    size_t ml = strlen(mmount);
                    if (strncmp(mount, mmount, ml) == 0 &&
                        (mount[ml] == '/' || mount[ml] == '\0' ||
                         ml == 1) && ml >= best) {
                        best = ml;
                        snprintf(fsname, sizeof fsname, "%s", mfs);
                        /* remember the real mount point too */
                        char *new_mount = xstrdup(mmount);
                        free(mount);
                        mount = new_mount;
                    }
                }
                free(mline);
                fclose(mf);
            }
            df_row(fsname, mount, human, unit);
            free(mount);
            free(abs);
        }
    } else {
        FILE *f = fopen("/proc/mounts", "r");
        if (!f) {
            df_row("/", "/", human, unit);
        } else {
            char *line = NULL;
            size_t cap = 0;
            struct lines seen = {0};
            while (getline(&line, &cap, f) >= 0) {
                char fs[256], mount[PATH_MAX], type[64];
                if (sscanf(line, "%255s %4095s %63s", fs, mount, type) != 3)
                    continue;
                struct statvfs v;
                if (statvfs(mount, &v) < 0 || v.f_blocks == 0)
                    continue;
                bool dup = false;
                for (size_t k = 0; k < seen.n; k++)
                    if (strcmp(seen.items[k], mount) == 0)
                        dup = true;
                if (dup)
                    continue;
                lines_push(&seen, mount);
                df_row(fs, mount, human, unit);
            }
            free(line);
            lines_free(&seen);
            fclose(f);
        }
    }
    free(ops.items);
    return status;
}

/* ---------------- system information tools ---------------- */

extern char **environ;

static long long meminfo_kb(const char *key)
{
    FILE *f = fopen("/proc/meminfo", "r");
    if (!f)
        return -1;
    char *line = NULL;
    size_t cap = 0;
    long long val = -1;
    size_t kl = strlen(key);
    while (getline(&line, &cap, f) >= 0) {
        if (strncmp(line, key, kl) == 0 && line[kl] == ':') {
            val = strtoll(line + kl + 1, NULL, 10);
            break;
        }
    }
    free(line);
    fclose(f);
    return val;
}

static int tool_free(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-h] [-k] [-m] [-g]"))
        return 0;
    bool human = false;
    long unit_kb = 1;
    const char *unit_name = "kibibytes";
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (a[0] != '-' || !a[1])
            return usage_error("[-h] [-k] [-m] [-g]");
        for (const char *p = a + 1; *p; p++) {
            if (*p == 'h') human = true;
            else if (*p == 'k') { unit_kb = 1; unit_name = "kibibytes"; }
            else if (*p == 'm') { unit_kb = 1024; unit_name = "mebibytes"; }
            else if (*p == 'g') { unit_kb = 1024 * 1024; unit_name = "gibibytes"; }
            else if (*p == 'b') { unit_kb = 0; unit_name = "bytes"; }
            else return usage_error("[-h] [-k] [-m] [-g]");
        }
    }
    long long total = meminfo_kb("MemTotal");
    if (total < 0) {
        err_plain("/proc/meminfo unavailable on this system");
        return 1;
    }
    long long freeb = meminfo_kb("MemFree");
    long long avail = meminfo_kb("MemAvailable");
    long long buffers = meminfo_kb("Buffers");
    long long cached = meminfo_kb("Cached");
    long long shared = meminfo_kb("Shmem");
    long long swap_total = meminfo_kb("SwapTotal");
    long long swap_free = meminfo_kb("SwapFree");
    if (avail < 0) avail = freeb;
    if (buffers < 0) buffers = 0;
    if (cached < 0) cached = 0;
    if (shared < 0) shared = 0;
    long long buffcache = buffers + cached;
    long long used = total - freeb - buffcache;
    if (used < 0) used = 0;
    long long swap_used = swap_total > 0 ? swap_total - swap_free : 0;
    if (human) {
        char b[7][32];
        long long vals[7] = {total, used, freeb, shared, buffcache,
                             avail, swap_total};
        for (int i = 0; i < 7; i++)
            human_size((double)vals[i] * 1024.0, b[i], sizeof b[i]);
        char su[32], sf[32];
        human_size((double)swap_used * 1024.0, su, sizeof su);
        human_size((double)(swap_free > 0 ? swap_free : 0) * 1024.0,
                   sf, sizeof sf);
        printf("%14s %10s %10s %10s %10s %10s\n", "total", "used", "free",
               "shared", "buff/cache", "available");
        printf("Mem:%11s %10s %10s %10s %10s %10s\n", b[0], b[1], b[2],
               b[3], b[4], b[5]);
        printf("Swap:%10s %10s %10s\n", b[6], su, sf);
    } else {
        long long div = unit_kb ? unit_kb : 1;
        long long mul = unit_kb ? 1 : 1024;
        printf("               total        used        free      shared  "
               "buff/cache   available\n");
        printf("Mem:%14lld %11lld %11lld %11lld %11lld %11lld\n",
               total * mul / div, used * mul / div, freeb * mul / div,
               shared * mul / div, buffcache * mul / div,
               avail * mul / div);
        printf("Swap:%13lld %11lld %11lld\n", swap_total * mul / div,
               swap_used * mul / div,
               (swap_free > 0 ? swap_free : 0) * mul / div);
        (void)unit_name;
    }
    return 0;
}

static int tool_uname(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-a] [-s] [-n] [-r] [-v] [-m]"))
        return 0;
    bool want[6] = {false, false, false, false, false, false};
    /* s n r v m o */
    bool any = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (strcmp(a, "--all") == 0) {
            for (int k = 0; k < 5; k++) want[k] = true;
            any = true;
            continue;
        }
        if (a[0] != '-' || !a[1])
            return usage_error("[-a] [-s] [-n] [-r] [-v] [-m]");
        for (const char *p = a + 1; *p; p++) {
            const char *hit = strchr("snrvmpioa", *p);
            if (!hit)
                return usage_error("[-a] [-s] [-n] [-r] [-v] [-m]");
            any = true;
            if (*p == 'a') {
                for (int k = 0; k < 5; k++) want[k] = true;
            } else if (*p == 'p' || *p == 'i') {
                want[4] = true;
            } else if (*p == 'o') {
                want[5] = true;
            } else {
                want[hit - "snrvmpioa"] = true;
            }
        }
    }
    if (!any)
        want[0] = true;
    struct utsname u;
    if (uname(&u) < 0) {
        err_msg("uname");
        return 1;
    }
    const char *fields[6] = {u.sysname, u.nodename, u.release, u.version,
                             u.machine, u.sysname};
    bool first = true;
    for (int k = 0; k < 6; k++) {
        if (!want[k])
            continue;
        if (!first)
            putchar(' ');
        fputs(fields[k], stdout);
        first = false;
    }
    putchar('\n');
    return 0;
}

static int tool_arch(int argc, char **argv)
{
    if (help_or_version(argc, argv, ""))
        return 0;
    if (argc > 1)
        return usage_error("");
    struct utsname u;
    if (uname(&u) < 0) {
        err_msg("uname");
        return 1;
    }
    puts(u.machine);
    return 0;
}

static int tool_hostname(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-s] [-f] [-i] [NAME]"))
        return 0;
    bool short_name = false, fqdn = false, ip = false;
    const char *set_name = NULL;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (a[0] == '-' && a[1]) {
            for (const char *p = a + 1; *p; p++) {
                if (*p == 's') short_name = true;
                else if (*p == 'f') fqdn = true;
                else if (*p == 'i' || *p == 'I') ip = true;
                else return usage_error("[-s] [-f] [-i] [NAME]");
            }
        } else if (!set_name) {
            set_name = a;
        } else {
            return usage_error("[-s] [-f] [-i] [NAME]");
        }
    }
    if (set_name) {
        if (sethostname(set_name, strlen(set_name)) < 0) {
            err_msg("sethostname");
            return 1;
        }
        return 0;
    }
    char host[256];
    if (gethostname(host, sizeof host) < 0) {
        err_msg("gethostname");
        return 1;
    }
    host[sizeof host - 1] = '\0';
    if (short_name) {
        char *dot = strchr(host, '.');
        if (dot)
            *dot = '\0';
        puts(host);
        return 0;
    }
    if (fqdn || ip) {
        struct addrinfo hints = {0}, *res = NULL;
        hints.ai_family = AF_UNSPEC;
        hints.ai_socktype = SOCK_STREAM;
        hints.ai_flags = AI_CANONNAME;
        if (getaddrinfo(host, NULL, &hints, &res) == 0 && res) {
            if (fqdn) {
                puts(res->ai_canonname ? res->ai_canonname : host);
            } else {
                bool first = true;
                for (struct addrinfo *r = res; r; r = r->ai_next) {
                    char buf[NI_MAXHOST];
                    if (getnameinfo(r->ai_addr, r->ai_addrlen, buf,
                                    sizeof buf, NULL, 0,
                                    NI_NUMERICHOST) == 0) {
                        if (!first) putchar(' ');
                        fputs(buf, stdout);
                        first = false;
                    }
                }
                putchar('\n');
            }
            freeaddrinfo(res);
            return 0;
        }
        if (fqdn) {
            puts(host);
            return 0;
        }
        err_plain("cannot resolve host address");
        return 1;
    }
    puts(host);
    return 0;
}

static int tool_whoami(int argc, char **argv)
{
    if (help_or_version(argc, argv, ""))
        return 0;
    if (argc > 1)
        return usage_error("");
    char buf[32];
    puts(user_name(geteuid(), buf, sizeof buf));
    return 0;
}

static int tool_logname(int argc, char **argv)
{
    if (help_or_version(argc, argv, ""))
        return 0;
    if (argc > 1)
        return usage_error("");
    const char *name = getlogin();
    if (!name || !*name)
        name = getenv("LOGNAME");
    if (!name || !*name)
        name = getenv("USER");
    if (!name || !*name) {
        err_plain("no login name");
        return 1;
    }
    puts(name);
    return 0;
}

static int group_list(uid_t uid, gid_t gid, gid_t **out)
{
    int n = getgrouplist("", gid, NULL, &(int){0});
    (void)n;
    struct passwd *pw = getpwuid(uid);
    int ngroups = 0;
    gid_t *groups = NULL;
    if (pw) {
        ngroups = 0;
        getgrouplist(pw->pw_name, gid, NULL, &ngroups);
        groups = xmalloc(sizeof(gid_t) * (size_t)(ngroups > 0 ? ngroups : 1));
        int cap = ngroups;
        if (getgrouplist(pw->pw_name, gid, groups, &cap) < 0)
            ngroups = 0;
        else
            ngroups = cap;
    }
    if (ngroups == 0) {
        groups = xmalloc(sizeof(gid_t));
        groups[0] = gid;
        ngroups = 1;
    }
    *out = groups;
    return ngroups;
}

static int tool_id(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-u] [-g] [-G] [-n] [-r] [USER]"))
        return 0;
    bool fl[5] = {false, false, false, false, false}; /* u g G n r */
    struct operands ops;
    if (collect_operands(argc, argv, "ugGnr", fl, &ops) < 0) {
        free(ops.items);
        return 2;
    }
    if (ops.n > 1) {
        free(ops.items);
        return usage_error("[-u] [-g] [-G] [-n] [-r] [USER]");
    }
    uid_t uid, euid;
    gid_t gid, egid;
    if (ops.n == 1) {
        struct passwd *pw = getpwnam(ops.items[0]);
        long v;
        if (!pw && parse_long_strict(ops.items[0], &v))
            pw = getpwuid((uid_t)v);
        if (!pw) {
            fprintf(stderr, "pawnu: id: %s: no such user\n", ops.items[0]);
            free(ops.items);
            return 1;
        }
        uid = euid = pw->pw_uid;
        gid = egid = pw->pw_gid;
    } else {
        uid = getuid();
        euid = geteuid();
        gid = getgid();
        egid = getegid();
    }
    uid_t show_uid = fl[4] ? uid : euid;
    gid_t show_gid = fl[4] ? gid : egid;
    char ub[32], gb[32];
    int modes = (fl[0] ? 1 : 0) + (fl[1] ? 1 : 0) + (fl[2] ? 1 : 0);
    if (modes > 1) {
        free(ops.items);
        return usage_error("[-u] [-g] [-G] [-n] [-r] [USER]");
    }
    if (fl[0]) {
        if (fl[3]) puts(user_name(show_uid, ub, sizeof ub));
        else printf("%u\n", (unsigned)show_uid);
    } else if (fl[1]) {
        if (fl[3]) puts(group_name(show_gid, gb, sizeof gb));
        else printf("%u\n", (unsigned)show_gid);
    } else if (fl[2]) {
        gid_t *groups;
        int n = group_list(uid, gid, &groups);
        for (int i = 0; i < n; i++) {
            if (i) putchar(' ');
            if (fl[3]) fputs(group_name(groups[i], gb, sizeof gb), stdout);
            else printf("%u", (unsigned)groups[i]);
        }
        putchar('\n');
        free(groups);
    } else {
        printf("uid=%u(%s) gid=%u(%s)", (unsigned)uid,
               user_name(uid, ub, sizeof ub), (unsigned)gid,
               group_name(gid, gb, sizeof gb));
        if (euid != uid)
            printf(" euid=%u(%s)", (unsigned)euid,
                   user_name(euid, ub, sizeof ub));
        if (egid != gid)
            printf(" egid=%u(%s)", (unsigned)egid,
                   group_name(egid, gb, sizeof gb));
        gid_t *groups;
        int n = group_list(uid, gid, &groups);
        printf(" groups=");
        for (int i = 0; i < n; i++) {
            if (i) putchar(',');
            printf("%u(%s)", (unsigned)groups[i],
                   group_name(groups[i], gb, sizeof gb));
        }
        putchar('\n');
        free(groups);
    }
    free(ops.items);
    return 0;
}

static int tool_groups(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[USER...]"))
        return 0;
    int status = 0;
    int n = argc > 1 ? argc - 1 : 1;
    for (int i = 0; i < n; i++) {
        uid_t uid;
        gid_t gid;
        const char *who = NULL;
        if (argc > 1) {
            who = argv[1 + i];
            if (strcmp(who, "--") == 0)
                continue;
            struct passwd *pw = getpwnam(who);
            if (!pw) {
                fprintf(stderr, "pawnu: groups: %s: no such user\n", who);
                status = 1;
                continue;
            }
            uid = pw->pw_uid;
            gid = pw->pw_gid;
            printf("%s : ", who);
        } else {
            uid = getuid();
            gid = getgid();
        }
        gid_t *groups;
        int ng = group_list(uid, gid, &groups);
        char gb[32];
        for (int k = 0; k < ng; k++) {
            if (k) putchar(' ');
            fputs(group_name(groups[k], gb, sizeof gb), stdout);
        }
        putchar('\n');
        free(groups);
    }
    return status;
}

static int count_utmp_users(struct lines *names)
{
    FILE *f = fopen("/var/run/utmp", "rb");
    if (!f)
        f = fopen("/run/utmp", "rb");
    if (!f)
        return 0;
    struct utmp rec;
    int count = 0;
    while (fread(&rec, sizeof rec, 1, f) == 1) {
        if (rec.ut_type == USER_PROCESS && rec.ut_user[0]) {
            count++;
            if (names) {
                char name[sizeof rec.ut_user + 1];
                memcpy(name, rec.ut_user, sizeof rec.ut_user);
                name[sizeof rec.ut_user] = '\0';
                lines_push(names, name);
            }
        }
    }
    fclose(f);
    return count;
}

static int tool_users(int argc, char **argv)
{
    if (help_or_version(argc, argv, ""))
        return 0;
    if (argc > 1 && strcmp(argv[1], "--") != 0)
        return usage_error("");
    struct lines names = {0};
    count_utmp_users(&names);
    for (size_t i = 0; i < names.n; i++) {
        if (i) putchar(' ');
        fputs(names.items[i], stdout);
    }
    putchar('\n');
    lines_free(&names);
    return 0;
}

static int tool_env(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-i] [-u NAME] [NAME=VALUE...] [COMMAND...]"))
        return 0;
    bool ignore = false;
    int i = 1;
    while (i < argc) {
        const char *a = argv[i];
        if (strcmp(a, "-i") == 0 || strcmp(a, "--ignore-environment") == 0) {
            ignore = true;
            i++;
        } else if (strcmp(a, "-u") == 0 && i + 1 < argc) {
            unsetenv(argv[i + 1]);
            i += 2;
        } else if (strncmp(a, "--unset=", 8) == 0) {
            unsetenv(a + 8);
            i++;
        } else if (strcmp(a, "--") == 0) {
            i++;
            break;
        } else if (a[0] == '-' && a[1] && !strchr(a, '=')) {
            fprintf(stderr, "pawnu: env: unknown option: %s\n", a);
            return 2;
        } else {
            break;
        }
    }
    if (ignore)
        clearenv();
    while (i < argc && strchr(argv[i], '=') &&
           strchr(argv[i], '=') != argv[i]) {
        char *copy = xstrdup(argv[i]);
        char *eq = strchr(copy, '=');
        *eq = '\0';
        setenv(copy, eq + 1, 1);
        free(copy);
        i++;
    }
    if (i >= argc) {
        for (char **e = environ; *e; e++)
            puts(*e);
        return 0;
    }
    execvp(argv[i], argv + i);
    err_msg(argv[i]);
    return errno == ENOENT ? 127 : 126;
}

static int tool_printenv(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[NAME...]"))
        return 0;
    int start = 1;
    if (start < argc && strcmp(argv[start], "--") == 0)
        start++;
    if (start >= argc) {
        for (char **e = environ; *e; e++)
            puts(*e);
        return 0;
    }
    int status = 0;
    for (int i = start; i < argc; i++) {
        const char *v = getenv(argv[i]);
        if (!v)
            status = 1;
        else
            puts(v);
    }
    return status;
}

static int tool_date(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-u] [-d DATE] [-r FILE] [+FORMAT]"))
        return 0;
    bool utc = false;
    const char *fmt = NULL;
    time_t when = time(NULL);
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (strcmp(a, "-u") == 0 || strcmp(a, "--utc") == 0) {
            utc = true;
        } else if (strcmp(a, "-d") == 0 && i + 1 < argc) {
            const char *spec = argv[++i];
            if (spec[0] == '@') {
                when = (time_t)strtoll(spec + 1, NULL, 10);
            } else {
                struct tm tmv = {0};
                tmv.tm_isdst = -1;
                char *end = NULL;
                const char *fmts[] = {"%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
                                      "%Y-%m-%d", "%H:%M:%S", "%H:%M"};
                bool ok = false;
                for (size_t k = 0; k < sizeof fmts / sizeof fmts[0]; k++) {
                    struct tm trial = {0};
                    trial.tm_isdst = -1;
                    if (k >= 3) {
                        time_t now = time(NULL);
                        localtime_r(&now, &trial);
                    }
                    end = strptime(spec, fmts[k], &trial);
                    if (end && *end == '\0') {
                        tmv = trial;
                        ok = true;
                        break;
                    }
                }
                if (!ok) {
                    fprintf(stderr, "pawnu: date: invalid date: %s\n", spec);
                    return 2;
                }
                when = utc ? timegm(&tmv) : mktime(&tmv);
            }
        } else if (strcmp(a, "-r") == 0 && i + 1 < argc) {
            struct stat st;
            if (stat(argv[++i], &st) < 0) {
                err_msg(argv[i]);
                return 1;
            }
            when = st.st_mtime;
        } else if (a[0] == '+') {
            fmt = a + 1;
        } else if (strcmp(a, "-I") == 0 || strcmp(a, "--iso-8601") == 0) {
            fmt = "%Y-%m-%d";
        } else if (strncmp(a, "-I", 2) == 0 || strcmp(a, "-R") == 0 ||
                   strcmp(a, "--rfc-email") == 0) {
            fmt = "%a, %d %b %Y %H:%M:%S %z";
        } else {
            fprintf(stderr, "pawnu: date: unknown option: %s\n", a);
            return 2;
        }
    }
    struct tm tmv;
    if (utc)
        gmtime_r(&when, &tmv);
    else
        localtime_r(&when, &tmv);
    char buf[1024];
    const char *use = fmt ? fmt : "%a %b %e %H:%M:%S %Z %Y";
    if (strftime(buf, sizeof buf, use, &tmv) == 0 && use[0]) {
        /* format longer than buffer or empty result */
        err_plain("format too long");
        return 1;
    }
    puts(buf);
    return 0;
}

static bool parse_duration(const char *s, double *out)
{
    if (!s || !*s)
        return false;
    char *end = NULL;
    double v = strtod(s, &end);
    if (end == s || v < 0)
        return false;
    double mul = 1.0;
    if (*end) {
        if (strcmp(end, "s") == 0) mul = 1.0;
        else if (strcmp(end, "m") == 0) mul = 60.0;
        else if (strcmp(end, "h") == 0) mul = 3600.0;
        else if (strcmp(end, "d") == 0) mul = 86400.0;
        else return false;
    }
    *out = v * mul;
    return true;
}

static void sleep_seconds(double secs)
{
    struct timespec ts;
    ts.tv_sec = (time_t)secs;
    ts.tv_nsec = (long)((secs - (double)ts.tv_sec) * 1e9);
    while (nanosleep(&ts, &ts) < 0 && errno == EINTR)
        ;
}

static int tool_sleep(int argc, char **argv)
{
    if (help_or_version(argc, argv, "NUMBER[SUFFIX]..."))
        return 0;
    if (argc < 2)
        return usage_error("NUMBER[SUFFIX]...");
    double total = 0;
    for (int i = 1; i < argc; i++) {
        double v;
        if (!parse_duration(argv[i], &v)) {
            fprintf(stderr, "pawnu: sleep: invalid time interval: %s\n",
                    argv[i]);
            return 2;
        }
        total += v;
    }
    sleep_seconds(total);
    return 0;
}

static int tool_seq(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-w] [-s SEP] [-f FORMAT] [FIRST [INCR]] LAST"))
        return 0;
    bool pad = false;
    const char *sep = "\n";
    const char *fmt = NULL;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (strcmp(a, "-w") == 0) pad = true;
        else if (strcmp(a, "-s") == 0 && i + 1 < argc) sep = argv[++i];
        else if (strncmp(a, "-s", 2) == 0 && a[2]) sep = a + 2;
        else if (strcmp(a, "-f") == 0 && i + 1 < argc) fmt = argv[++i];
        else if (strncmp(a, "-f", 2) == 0 && a[2]) fmt = a + 2;
        else if (strcmp(a, "--") == 0) {
            for (i++; i < argc; i++)
                ops.items[ops.n++] = argv[i];
            break;
        } else
            ops.items[ops.n++] = a;
    }
    if (ops.n < 1 || ops.n > 3) {
        free(ops.items);
        return usage_error("[-w] [-s SEP] [-f FORMAT] [FIRST [INCR]] LAST");
    }
    double first = 1, incr = 1, last;
    const char *texts[3];
    if (ops.n == 1) {
        texts[0] = "1"; texts[1] = "1"; texts[2] = ops.items[0];
    } else if (ops.n == 2) {
        texts[0] = ops.items[0]; texts[1] = "1"; texts[2] = ops.items[1];
        if (strtod(texts[0], NULL) > strtod(texts[2], NULL))
            texts[1] = "-1";
    } else {
        texts[0] = ops.items[0]; texts[1] = ops.items[1];
        texts[2] = ops.items[2];
    }
    char *end;
    first = strtod(texts[0], &end);
    if (*end) goto invalid;
    incr = strtod(texts[1], &end);
    if (*end) goto invalid;
    last = strtod(texts[2], &end);
    if (*end) goto invalid;
    if (incr == 0) {
        err_plain("zero increment");
        free(ops.items);
        return 2;
    }
    {
        int prec = 0;
        for (int k = 0; k < 3; k++) {
            const char *dot = strchr(texts[k], '.');
            if (dot) {
                int d = 0;
                for (const char *p = dot + 1; isdigit((unsigned char)*p); p++)
                    d++;
                if (d > prec) prec = d;
            }
        }
        size_t width = 0;
        if (pad) {
            char tmp[64];
            snprintf(tmp, sizeof tmp, "%.*f", prec, first);
            width = strlen(tmp);
            snprintf(tmp, sizeof tmp, "%.*f", prec, last);
            if (strlen(tmp) > width) width = strlen(tmp);
        }
        bool first_out = true;
        double eps = 1e-9;
        for (double v = first;
             incr > 0 ? v <= last + eps : v >= last - eps;
             v += incr) {
            if (!first_out)
                fputs(sep, stdout);
            first_out = false;
            if (fmt) {
                printf(fmt, v);
            } else if (pad) {
                /* zero-pad keeping a leading minus in front */
                char tmp[64];
                snprintf(tmp, sizeof tmp, "%.*f", prec, v);
                if (tmp[0] == '-' && strlen(tmp) < width) {
                    putchar('-');
                    for (size_t z = strlen(tmp); z < width; z++)
                        putchar('0');
                    fputs(tmp + 1, stdout);
                } else {
                    for (size_t z = strlen(tmp); z < width; z++)
                        putchar('0');
                    fputs(tmp, stdout);
                }
            } else {
                printf("%.*f", prec, v);
            }
            if (ferror(stdout))
                break;
        }
        if (!first_out)
            putchar('\n');
    }
    free(ops.items);
    return 0;
invalid:
    fprintf(stderr, "pawnu: seq: invalid number\n");
    free(ops.items);
    return 2;
}

static int tool_yes(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[STRING...]"))
        return 0;
    signal(SIGPIPE, SIG_DFL);
    char line[8192];
    if (argc < 2) {
        strcpy(line, "y\n");
    } else {
        size_t off = 0;
        for (int i = 1; i < argc; i++) {
            size_t n = strlen(argv[i]);
            if (off + n + 2 >= sizeof line)
                n = sizeof line - off - 2;
            memcpy(line + off, argv[i], n);
            off += n;
            line[off++] = i + 1 < argc ? ' ' : '\n';
        }
        line[off] = '\0';
    }
    size_t len = strlen(line);
    /* Fill a block with copies for speed, write until EPIPE. */
    char block[65536];
    size_t filled = 0;
    while (filled + len <= sizeof block) {
        memcpy(block + filled, line, len);
        filled += len;
    }
    for (;;) {
        ssize_t w = write(STDOUT_FILENO, block, filled);
        if (w < 0) {
            if (errno == EINTR)
                continue;
            return errno == EPIPE ? 0 : 1;
        }
    }
}

static int tool_true(int argc, char **argv)
{
    if (help_or_version(argc, argv, ""))
        return 0;
    (void)argc;
    return 0;
}

static int tool_false(int argc, char **argv)
{
    if (help_or_version(argc, argv, ""))
        return 0;
    (void)argc;
    return 1;
}

static int tool_nproc(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[--all] [--ignore=N]"))
        return 0;
    bool all = false;
    long ignore = 0;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--all") == 0)
            all = true;
        else if (strncmp(argv[i], "--ignore=", 9) == 0)
            parse_long_strict(argv[i] + 9, &ignore);
        else
            return usage_error("[--all] [--ignore=N]");
    }
    long n = sysconf(all ? _SC_NPROCESSORS_CONF : _SC_NPROCESSORS_ONLN);
    if (n < 1)
        n = 1;
    n -= ignore;
    if (n < 1)
        n = 1;
    printf("%ld\n", n);
    return 0;
}

static int tool_uptime(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-p] [-s]"))
        return 0;
    bool pretty = false, since = false;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "-p") == 0) pretty = true;
        else if (strcmp(argv[i], "-s") == 0) since = true;
        else return usage_error("[-p] [-s]");
    }
    double up = 0;
    FILE *f = fopen("/proc/uptime", "r");
    if (f) {
        if (fscanf(f, "%lf", &up) != 1)
            up = 0;
        fclose(f);
    }
    time_t now = time(NULL);
    if (since) {
        time_t boot = now - (time_t)up;
        struct tm tmv;
        localtime_r(&boot, &tmv);
        char buf[64];
        strftime(buf, sizeof buf, "%Y-%m-%d %H:%M:%S", &tmv);
        puts(buf);
        return 0;
    }
    long total_min = (long)(up / 60.0);
    long days = total_min / (60 * 24);
    long hours = (total_min / 60) % 24;
    long mins = total_min % 60;
    if (pretty) {
        printf("up");
        if (days) printf(" %ld day%s,", days, days == 1 ? "" : "s");
        if (hours) printf(" %ld hour%s,", hours, hours == 1 ? "" : "s");
        printf(" %ld minute%s\n", mins, mins == 1 ? "" : "s");
        return 0;
    }
    double load[3] = {0, 0, 0};
    getloadavg(load, 3);
    struct tm tmv;
    localtime_r(&now, &tmv);
    char clock_buf[16];
    strftime(clock_buf, sizeof clock_buf, "%H:%M:%S", &tmv);
    int users = count_utmp_users(NULL);
    printf(" %s up ", clock_buf);
    if (days)
        printf("%ld day%s, %2ld:%02ld", days, days == 1 ? "" : "s",
               hours, mins);
    else if (hours)
        printf("%ld:%02ld", hours, mins);
    else
        printf("%ld min", mins);
    printf(",  %d user%s,  load average: %.2f, %.2f, %.2f\n", users,
           users == 1 ? "" : "s", load[0], load[1], load[2]);
    return 0;
}

static int tool_tty(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-s]"))
        return 0;
    bool silent = false;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "-s") == 0)
            silent = true;
        else
            return usage_error("[-s]");
    }
    if (!isatty(STDIN_FILENO)) {
        if (!silent)
            puts("not a tty");
        return 1;
    }
    if (!silent) {
        const char *name = ttyname(STDIN_FILENO);
        puts(name ? name : "not a tty");
        if (!name)
            return 1;
    }
    return 0;
}

static int tool_stty(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-a] [sane|raw|echo|-echo|size|rows N|cols N]"))
        return 0;
    struct termios tio;
    if (tcgetattr(STDIN_FILENO, &tio) < 0) {
        err_msg("standard input");
        return 1;
    }
    if (argc < 2 || (argc == 2 && strcmp(argv[1], "-a") == 0)) {
        struct winsize ws = {0};
        ioctl(STDIN_FILENO, TIOCGWINSZ, &ws);
        printf("speed %d baud; rows %d; columns %d; line = 0;\n",
               (int)cfgetospeed(&tio) ? 38400 : 0, ws.ws_row, ws.ws_col);
        printf("%secho %sechoe %sechonl %sicanon %sisig %siexten "
               "%sixon %sixon %sopost\n",
               tio.c_lflag & ECHO ? "" : "-",
               tio.c_lflag & ECHOE ? "" : "-",
               tio.c_lflag & ECHONL ? "" : "-",
               tio.c_lflag & ICANON ? "" : "-",
               tio.c_lflag & ISIG ? "" : "-",
               tio.c_lflag & IEXTEN ? "" : "-",
               tio.c_iflag & IXON ? "" : "-",
               tio.c_iflag & IXON ? "" : "-",
               tio.c_oflag & OPOST ? "" : "-");
        return 0;
    }
    bool changed = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (strcmp(a, "size") == 0) {
            struct winsize ws = {0};
            ioctl(STDIN_FILENO, TIOCGWINSZ, &ws);
            printf("%d %d\n", ws.ws_row, ws.ws_col);
        } else if (strcmp(a, "sane") == 0) {
            tio.c_iflag |= BRKINT | ICRNL | IXON;
            tio.c_oflag |= OPOST;
            tio.c_lflag |= ECHO | ECHOE | ICANON | ISIG | IEXTEN;
            tio.c_cflag |= CS8;
            tio.c_cc[VMIN] = 1;
            tio.c_cc[VTIME] = 0;
            changed = true;
        } else if (strcmp(a, "raw") == 0) {
            cfmakeraw(&tio);
            changed = true;
        } else if (strcmp(a, "cooked") == 0 || strcmp(a, "-raw") == 0) {
            tio.c_iflag |= BRKINT | ICRNL | IXON;
            tio.c_oflag |= OPOST;
            tio.c_lflag |= ICANON | ISIG | IEXTEN;
            changed = true;
        } else if (strcmp(a, "echo") == 0) {
            tio.c_lflag |= ECHO;
            changed = true;
        } else if (strcmp(a, "-echo") == 0) {
            tio.c_lflag &= ~(tcflag_t)ECHO;
            changed = true;
        } else if (strcmp(a, "icanon") == 0) {
            tio.c_lflag |= ICANON;
            changed = true;
        } else if (strcmp(a, "-icanon") == 0) {
            tio.c_lflag &= ~(tcflag_t)ICANON;
            changed = true;
        } else if ((strcmp(a, "rows") == 0 || strcmp(a, "cols") == 0) &&
                   i + 1 < argc) {
            long v;
            if (!parse_long_strict(argv[++i], &v) || v < 0)
                return usage_error("rows N / cols N");
            struct winsize ws = {0};
            ioctl(STDIN_FILENO, TIOCGWINSZ, &ws);
            if (a[0] == 'r') ws.ws_row = (unsigned short)v;
            else ws.ws_col = (unsigned short)v;
            ioctl(STDIN_FILENO, TIOCSWINSZ, &ws);
        } else {
            fprintf(stderr, "pawnu: stty: unknown setting: %s\n", a);
            return 2;
        }
    }
    if (changed && tcsetattr(STDIN_FILENO, TCSANOW, &tio) < 0) {
        err_msg("standard input");
        return 1;
    }
    return 0;
}

static int tool_clear(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-x]"))
        return 0;
    bool keep_scrollback = false;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "-x") == 0)
            keep_scrollback = true;
        else
            return usage_error("[-x]");
    }
    fputs("\033[H\033[2J", stdout);
    if (!keep_scrollback)
        fputs("\033[3J", stdout);
    fflush(stdout);
    return 0;
}

static int tool_reset(int argc, char **argv)
{
    if (help_or_version(argc, argv, ""))
        return 0;
    if (argc > 1)
        return usage_error("");
    fputs("\033c", stdout);
    fflush(stdout);
    struct termios tio;
    if (tcgetattr(STDIN_FILENO, &tio) == 0) {
        tio.c_iflag |= BRKINT | ICRNL | IXON;
        tio.c_oflag |= OPOST;
        tio.c_lflag |= ECHO | ECHOE | ICANON | ISIG | IEXTEN;
        tcsetattr(STDIN_FILENO, TCSANOW, &tio);
    }
    return 0;
}

static int tool_tput(int argc, char **argv)
{
    if (help_or_version(argc, argv, "CAPABILITY [ARGS...]"))
        return 0;
    if (argc < 2)
        return usage_error("CAPABILITY [ARGS...]");
    const char *cap = argv[1];
    struct winsize ws = {0};
    ioctl(STDOUT_FILENO, TIOCGWINSZ, &ws);
    if (strcmp(cap, "cols") == 0) {
        printf("%d\n", ws.ws_col ? ws.ws_col : 80);
    } else if (strcmp(cap, "lines") == 0) {
        printf("%d\n", ws.ws_row ? ws.ws_row : 24);
    } else if (strcmp(cap, "colors") == 0) {
        const char *term = getenv("TERM");
        if (!term || strcmp(term, "dumb") == 0)
            puts("-1");
        else if (strstr(term, "256color") || getenv("COLORTERM"))
            puts("256");
        else
            puts("8");
    } else if (strcmp(cap, "clear") == 0) {
        fputs("\033[H\033[2J", stdout);
    } else if (strcmp(cap, "cup") == 0 && argc >= 4) {
        long r, c;
        if (!parse_long_strict(argv[2], &r) ||
            !parse_long_strict(argv[3], &c))
            return 2;
        printf("\033[%ld;%ldH", r + 1, c + 1);
    } else if (strcmp(cap, "bold") == 0) fputs("\033[1m", stdout);
    else if (strcmp(cap, "dim") == 0) fputs("\033[2m", stdout);
    else if (strcmp(cap, "smul") == 0) fputs("\033[4m", stdout);
    else if (strcmp(cap, "rmul") == 0) fputs("\033[24m", stdout);
    else if (strcmp(cap, "rev") == 0) fputs("\033[7m", stdout);
    else if (strcmp(cap, "invis") == 0) fputs("\033[8m", stdout);
    else if (strcmp(cap, "blink") == 0) fputs("\033[5m", stdout);
    else if (strcmp(cap, "sgr0") == 0) fputs("\033(B\033[m", stdout);
    else if (strcmp(cap, "civis") == 0) fputs("\033[?25l", stdout);
    else if (strcmp(cap, "cnorm") == 0) fputs("\033[?25h", stdout);
    else if (strcmp(cap, "home") == 0) fputs("\033[H", stdout);
    else if (strcmp(cap, "el") == 0) fputs("\033[K", stdout);
    else if (strcmp(cap, "ed") == 0) fputs("\033[J", stdout);
    else if (strcmp(cap, "bel") == 0) putchar('\a');
    else if (strcmp(cap, "setaf") == 0 && argc >= 3) {
        long c;
        if (!parse_long_strict(argv[2], &c))
            return 2;
        if (c < 8) printf("\033[3%ldm", c);
        else printf("\033[38;5;%ldm", c);
    } else if (strcmp(cap, "setab") == 0 && argc >= 3) {
        long c;
        if (!parse_long_strict(argv[2], &c))
            return 2;
        if (c < 8) printf("\033[4%ldm", c);
        else printf("\033[48;5;%ldm", c);
    } else {
        fprintf(stderr, "pawnu: tput: unknown capability: %s\n", cap);
        return 1;
    }
    fflush(stdout);
    return 0;
}

/* ---------------- test / printf / tee / xargs ---------------- */

struct test_parser {
    char **args;
    int n, pos;
    bool error;
};

static bool test_expr(struct test_parser *p);

static bool test_primary(struct test_parser *p)
{
    if (p->pos >= p->n) {
        p->error = true;
        return false;
    }
    const char *a = p->args[p->pos];
    if (strcmp(a, "(") == 0) {
        p->pos++;
        bool v = test_expr(p);
        if (p->pos >= p->n || strcmp(p->args[p->pos], ")") != 0)
            p->error = true;
        else
            p->pos++;
        return v;
    }
    if (strcmp(a, "!") == 0) {
        p->pos++;
        return !test_primary(p);
    }
    /* unary file/string operators */
    if (a[0] == '-' && a[1] && !a[2] && strchr("efdrwxLsbcpgukOGNznh", a[1])) {
        if (p->pos + 1 >= p->n) {
            p->error = true;
            return false;
        }
        const char *operand = p->args[p->pos + 1];
        p->pos += 2;
        if (a[1] == 'z') return operand[0] == '\0';
        if (a[1] == 'n') return operand[0] != '\0';
        struct stat st;
        bool lst = lstat(operand, &st) == 0;
        switch (a[1]) {
        case 'e': return stat(operand, &st) == 0 || lst;
        case 'f': return stat(operand, &st) == 0 && S_ISREG(st.st_mode);
        case 'd': return stat(operand, &st) == 0 && S_ISDIR(st.st_mode);
        case 'L': case 'h': return lst && S_ISLNK(st.st_mode);
        case 'b': return stat(operand, &st) == 0 && S_ISBLK(st.st_mode);
        case 'c': return stat(operand, &st) == 0 && S_ISCHR(st.st_mode);
        case 'p': return stat(operand, &st) == 0 && S_ISFIFO(st.st_mode);
        case 'S': return stat(operand, &st) == 0 && S_ISSOCK(st.st_mode);
        case 's': return stat(operand, &st) == 0 && st.st_size > 0;
        case 'r': return access(operand, R_OK) == 0;
        case 'w': return access(operand, W_OK) == 0;
        case 'x': return access(operand, X_OK) == 0;
        case 'g': return stat(operand, &st) == 0 && (st.st_mode & S_ISGID);
        case 'u': return stat(operand, &st) == 0 && (st.st_mode & S_ISUID);
        case 'k': return stat(operand, &st) == 0 && (st.st_mode & S_ISVTX);
        case 'O': return stat(operand, &st) == 0 && st.st_uid == geteuid();
        case 'G': return stat(operand, &st) == 0 && st.st_gid == getegid();
        case 'N': return stat(operand, &st) == 0 && st.st_mtime > st.st_atime;
        }
        return false;
    }
    /* binary operators */
    if (p->pos + 2 < p->n + 1 && p->pos + 2 <= p->n - 1) {
        const char *op = p->args[p->pos + 1];
        const char *rhs = p->args[p->pos + 2];
        bool is_binop = strcmp(op, "=") == 0 || strcmp(op, "==") == 0 ||
                        strcmp(op, "!=") == 0 || strcmp(op, "<") == 0 ||
                        strcmp(op, ">") == 0 || op[0] == '-';
        if (is_binop && op[0] == '-' &&
            !(strcmp(op, "-eq") == 0 || strcmp(op, "-ne") == 0 ||
              strcmp(op, "-lt") == 0 || strcmp(op, "-le") == 0 ||
              strcmp(op, "-gt") == 0 || strcmp(op, "-ge") == 0 ||
              strcmp(op, "-nt") == 0 || strcmp(op, "-ot") == 0 ||
              strcmp(op, "-ef") == 0))
            is_binop = false;
        if (is_binop) {
            p->pos += 3;
            if (strcmp(op, "=") == 0 || strcmp(op, "==") == 0)
                return strcmp(a, rhs) == 0;
            if (strcmp(op, "!=") == 0)
                return strcmp(a, rhs) != 0;
            if (strcmp(op, "<") == 0)
                return strcmp(a, rhs) < 0;
            if (strcmp(op, ">") == 0)
                return strcmp(a, rhs) > 0;
            if (strcmp(op, "-nt") == 0 || strcmp(op, "-ot") == 0 ||
                strcmp(op, "-ef") == 0) {
                struct stat sa, sb;
                bool oka = stat(a, &sa) == 0, okb = stat(rhs, &sb) == 0;
                if (strcmp(op, "-nt") == 0)
                    return oka && (!okb || sa.st_mtime > sb.st_mtime);
                if (strcmp(op, "-ot") == 0)
                    return okb && (!oka || sa.st_mtime < sb.st_mtime);
                return oka && okb && sa.st_dev == sb.st_dev &&
                       sa.st_ino == sb.st_ino;
            }
            long lv, rv;
            if (!parse_long_strict(a, &lv) || !parse_long_strict(rhs, &rv)) {
                p->error = true;
                return false;
            }
            if (strcmp(op, "-eq") == 0) return lv == rv;
            if (strcmp(op, "-ne") == 0) return lv != rv;
            if (strcmp(op, "-lt") == 0) return lv < rv;
            if (strcmp(op, "-le") == 0) return lv <= rv;
            if (strcmp(op, "-gt") == 0) return lv > rv;
            return lv >= rv;
        }
    }
    p->pos++;
    return a[0] != '\0';
}

static bool test_expr(struct test_parser *p)
{
    bool v = test_primary(p);
    while (p->pos < p->n) {
        if (strcmp(p->args[p->pos], "-a") == 0) {
            p->pos++;
            bool rhs = test_primary(p);
            v = v && rhs;
        } else if (strcmp(p->args[p->pos], "-o") == 0) {
            p->pos++;
            bool rhs = test_primary(p);
            v = v || rhs;
        } else {
            break;
        }
    }
    return v;
}

static int tool_test(int argc, char **argv)
{
    if (help_or_version(argc, argv, "EXPRESSION"))
        return 0;
    int n = argc - 1;
    char **args = argv + 1;
    if (strcmp(g_tool, "[") == 0) {
        if (n < 1 || strcmp(args[n - 1], "]") != 0) {
            err_plain("missing closing bracket");
            return 2;
        }
        n--;
    }
    if (n == 0)
        return 1;
    struct test_parser p = {args, n, 0, false};
    bool v = test_expr(&p);
    if (p.error || p.pos != p.n) {
        err_plain("invalid expression");
        return 2;
    }
    return v ? 0 : 1;
}

static long long printf_number(const char *s, bool *ok)
{
    *ok = true;
    if (!s || !*s)
        return 0;
    if (s[0] == '\'' || s[0] == '"')
        return (unsigned char)s[1];
    char *end = NULL;
    long long v = strtoll(s, &end, 0);
    if (end == s)
        *ok = false;
    return v;
}

static void printf_escapes(const char *s, bool stop_at_c, bool *stopped)
{
    *stopped = false;
    for (const char *p = s; *p; p++) {
        if (*p != '\\') {
            putchar((unsigned char)*p);
            continue;
        }
        p++;
        switch (*p) {
        case 'n': putchar('\n'); break;
        case 't': putchar('\t'); break;
        case 'r': putchar('\r'); break;
        case 'a': putchar('\a'); break;
        case 'b': putchar('\b'); break;
        case 'f': putchar('\f'); break;
        case 'v': putchar('\v'); break;
        case '\\': putchar('\\'); break;
        case 'c':
            if (stop_at_c) {
                *stopped = true;
                return;
            }
            putchar('c');
            break;
        case '0': case '1': case '2': case '3':
        case '4': case '5': case '6': case '7': {
            int v = *p - '0';
            for (int k = 0; k < 2 && p[1] >= '0' && p[1] <= '7'; k++)
                v = v * 8 + (*++p - '0');
            putchar(v & 0xff);
            break;
        }
        case 'x': {
            int v = 0, digits = 0;
            while (digits < 2 && isxdigit((unsigned char)p[1])) {
                p++;
                v = v * 16 + (isdigit((unsigned char)*p)
                                   ? *p - '0'
                                   : tolower((unsigned char)*p) - 'a' + 10);
                digits++;
            }
            if (digits) putchar(v & 0xff);
            else fputs("\\x", stdout);
            break;
        }
        case '\0':
            putchar('\\');
            return;
        default:
            putchar('\\');
            putchar((unsigned char)*p);
            break;
        }
    }
}

static int tool_printf(int argc, char **argv)
{
    if (help_or_version(argc, argv, "FORMAT [ARG...]"))
        return 0;
    if (argc < 2)
        return usage_error("FORMAT [ARG...]");
    const char *fmt = argv[1];
    int argi = 2;
    int status = 0;
    bool stopped = false;
    /* Reuse the format until arguments run out (at least once). */
    do {
        int consumed_before = argi;
        for (const char *p = fmt; *p && !stopped; p++) {
            if (*p == '\\') {
                char esc[8];
                size_t n = 0;
                esc[n++] = *p++;
                if (*p == 'x') {
                    esc[n++] = *p;
                    while (n < 4 && isxdigit((unsigned char)p[1]))
                        esc[n++] = *++p;
                } else if (*p >= '0' && *p <= '7') {
                    esc[n++] = *p;
                    while (n < 4 && p[1] >= '0' && p[1] <= '7')
                        esc[n++] = *++p;
                } else if (*p) {
                    esc[n++] = *p;
                }
                esc[n] = '\0';
                printf_escapes(esc, false, &stopped);
                continue;
            }
            if (*p != '%') {
                putchar((unsigned char)*p);
                continue;
            }
            /* Collect one conversion specification. */
            char spec[64];
            size_t sn = 0;
            spec[sn++] = '%';
            p++;
            if (*p == '%') {
                putchar('%');
                continue;
            }
            while (*p && strchr("-+ #0'", *p) && sn < sizeof spec - 8)
                spec[sn++] = *p++;
            long width = -1, prec = -1;
            bool have_width = false, have_prec = false;
            if (*p == '*') {
                p++;
                bool ok;
                width = (long)printf_number(
                    argi < argc ? argv[argi++] : "0", &ok);
                have_width = true;
            } else {
                while (isdigit((unsigned char)*p) && sn < sizeof spec - 8)
                    spec[sn++] = *p++;
            }
            if (*p == '.') {
                spec[sn++] = *p++;
                if (*p == '*') {
                    p++;
                    bool ok;
                    prec = (long)printf_number(
                        argi < argc ? argv[argi++] : "0", &ok);
                    have_prec = true;
                } else {
                    while (isdigit((unsigned char)*p) &&
                           sn < sizeof spec - 8)
                        spec[sn++] = *p++;
                }
            }
            char conv = *p;
            if (!conv) {
                err_plain("missing conversion specifier");
                return 2;
            }
            const char *arg = argi < argc ? argv[argi++] : "";
            bool ok = true;
            if (conv == 'b') {
                printf_escapes(arg, true, &stopped);
                continue;
            }
            /* Rebuild spec with ll/length as needed. */
            char full[80];
            size_t fn = 0;
            for (size_t k = 0; k < sn; k++)
                full[fn++] = spec[k];
            if (have_width)
                fn += (size_t)snprintf(full + fn, sizeof full - fn,
                                       "%ld", width);
            if (have_prec) {
                if (prec >= 0)
                    fn += (size_t)snprintf(full + fn, sizeof full - fn,
                                           "%ld", prec);
            }
            bool is_int = strchr("diouxX", conv) != NULL;
            bool is_float = strchr("fFeEgGaA", conv) != NULL;
            if (is_int) {
                full[fn++] = 'l';
                full[fn++] = 'l';
            }
            full[fn++] = conv;
            full[fn] = '\0';
            if (is_int) {
                long long v = printf_number(arg, &ok);
                if (!ok) status = 1;
                if (conv == 'd' || conv == 'i')
                    printf(full, v);
                else
                    printf(full, (unsigned long long)v);
            } else if (is_float) {
                char *end = NULL;
                double v = strtod(arg, &end);
                if (end == arg && arg[0])
                    status = 1;
                if (arg[0] == '\'' || arg[0] == '"')
                    v = (unsigned char)arg[1];
                printf(full, v);
            } else if (conv == 'c') {
                printf(full, arg[0] ? arg[0] : 0);
            } else if (conv == 's') {
                printf(full, arg);
            } else {
                fprintf(stderr, "pawnu: printf: invalid conversion: %%%c\n",
                        conv);
                status = 1;
            }
        }
        if (argi == consumed_before)
            break; /* format consumed no arguments */
    } while (argi < argc && !stopped);
    return status;
}

static int tool_tee(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-a] [-i] [FILE...]"))
        return 0;
    bool fl[2] = {false, false}; /* a i */
    struct operands ops;
    if (collect_operands(argc, argv, "ai", fl, &ops) < 0) {
        free(ops.items);
        return 2;
    }
    if (fl[1])
        signal(SIGINT, SIG_IGN);
    FILE **outs = xmalloc(sizeof(FILE *) * (size_t)(ops.n + 1));
    int status = 0;
    for (int i = 0; i < ops.n; i++) {
        outs[i] = fopen(ops.items[i], fl[0] ? "ab" : "wb");
        if (!outs[i]) {
            err_msg(ops.items[i]);
            status = 1;
        }
    }
    char buf[65536];
    ssize_t r;
    while ((r = read(STDIN_FILENO, buf, sizeof buf)) > 0) {
        if (fwrite(buf, 1, (size_t)r, stdout) != (size_t)r)
            status = 1;
        for (int i = 0; i < ops.n; i++)
            if (outs[i] && fwrite(buf, 1, (size_t)r, outs[i]) != (size_t)r)
                status = 1;
        fflush(stdout);
    }
    if (r < 0) {
        err_msg("standard input");
        status = 1;
    }
    for (int i = 0; i < ops.n; i++)
        if (outs[i] && fclose(outs[i]) != 0)
            status = 1;
    free(outs);
    free(ops.items);
    return status;
}

/* Run one xargs command; returns child exit status or 127/126. */
static int run_command(char **argv)
{
    pid_t pid = fork();
    if (pid < 0)
        return 1;
    if (pid == 0) {
        execvp(argv[0], argv);
        fprintf(stderr, "pawnu: %s: %s\n", argv[0], strerror(errno));
        _exit(errno == ENOENT ? 127 : 126);
    }
    int st;
    while (waitpid(pid, &st, 0) < 0 && errno == EINTR)
        ;
    if (WIFEXITED(st))
        return WEXITSTATUS(st);
    if (WIFSIGNALED(st))
        return 128 + WTERMSIG(st);
    return 1;
}

static int tool_xargs(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-0] [-n N] [-I REPL] [-d DELIM] [-r] [-t] [COMMAND...]"))
        return 0;
    bool nul = false, no_run_if_empty = false, verbose = false;
    long max_args = 0;
    const char *replace = NULL;
    char delim = 0;
    const char *eof_str = NULL;
    int i = 1;
    while (i < argc) {
        const char *a = argv[i];
        if (strcmp(a, "--") == 0) { i++; break; }
        if (a[0] != '-' || !a[1])
            break;
        bool consumed_next = false;
        bool ok = true;
        for (const char *p = a + 1; *p && ok; p++) {
            if (*p == '0') nul = true;
            else if (*p == 'r') no_run_if_empty = true;
            else if (*p == 't') verbose = true;
            else if (*p == 'n' || *p == 'I' || *p == 'd' || *p == 'E' ||
                     *p == 'L') {
                const char *val = p[1] ? p + 1 : NULL;
                if (!val && i + 1 < argc) {
                    val = argv[i + 1];
                    consumed_next = true;
                }
                if (!val) { ok = false; break; }
                if (*p == 'n' || *p == 'L')
                    parse_long_strict(val, &max_args);
                else if (*p == 'I')
                    replace = val;
                else if (*p == 'd')
                    delim = val[0];
                else
                    eof_str = val;
                break;
            } else {
                ok = false;
            }
        }
        if (!ok)
            break;
        i += consumed_next ? 2 : 1;
    }
    char **cmd = argv + i;
    int cmd_n = argc - i;
    char *default_cmd[] = {(char *)"echo", NULL};
    if (cmd_n == 0) {
        cmd = default_cmd;
        cmd_n = 1;
    }
    size_t in_len = 0;
    char *input = read_all(STDIN_FILENO, &in_len);
    if (!input) {
        err_msg("standard input");
        return 1;
    }
    struct lines items = {0};
    if (replace) {
        /* one item per line, blanks trimmed */
        char *copy = xmalloc(in_len + 1);
        memcpy(copy, input, in_len);
        copy[in_len] = '\0';
        char *save = NULL;
        for (char *line = strtok_r(copy, "\n", &save); line;
             line = strtok_r(NULL, "\n", &save)) {
            while (*line == ' ' || *line == '\t')
                line++;
            size_t n = strlen(line);
            while (n && (line[n - 1] == ' ' || line[n - 1] == '\t' ||
                         line[n - 1] == '\r'))
                line[--n] = '\0';
            if (eof_str && strcmp(line, eof_str) == 0)
                break;
            if (*line)
                lines_push(&items, line);
        }
        free(copy);
    } else if (nul || delim) {
        char sep = nul ? '\0' : delim;
        size_t start = 0;
        for (size_t k = 0; k <= in_len; k++) {
            if (k == in_len || input[k] == sep) {
                if (k > start || (sep && k < in_len && k > start)) {
                    char *item = xmalloc(k - start + 1);
                    memcpy(item, input + start, k - start);
                    item[k - start] = '\0';
                    if (eof_str && strcmp(item, eof_str) == 0) {
                        free(item);
                        start = in_len + 1;
                        break;
                    }
                    lines_push(&items, item);
                    free(item);
                }
                start = k + 1;
            }
        }
    } else {
        /* whitespace split with quote and backslash handling */
        size_t k = 0;
        while (k < in_len) {
            while (k < in_len && isspace((unsigned char)input[k]))
                k++;
            if (k >= in_len)
                break;
            char *item = xmalloc(in_len + 1);
            size_t on = 0;
            while (k < in_len && !isspace((unsigned char)input[k])) {
                char c = input[k++];
                if (c == '\\' && k < in_len) {
                    item[on++] = input[k++];
                } else if (c == '\'' || c == '"') {
                    char q = c;
                    while (k < in_len && input[k] != q)
                        item[on++] = input[k++];
                    if (k < in_len)
                        k++;
                } else {
                    item[on++] = c;
                }
            }
            item[on] = '\0';
            if (eof_str && strcmp(item, eof_str) == 0) {
                free(item);
                break;
            }
            lines_push(&items, item);
            free(item);
        }
    }
    free(input);
    int status = 0;
    if (items.n == 0 && no_run_if_empty) {
        lines_free(&items);
        return 0;
    }
    if (replace) {
        for (size_t k = 0; k < items.n; k++) {
            char **run = xmalloc(sizeof(char *) * (size_t)(cmd_n + 1));
            bool substituted = false;
            for (int c = 0; c < cmd_n; c++) {
                const char *hit = strstr(cmd[c], replace);
                if (!hit) {
                    run[c] = cmd[c];
                    continue;
                }
                substituted = true;
                size_t cap = strlen(cmd[c]) + strlen(items.items[k]) *
                                 (strlen(cmd[c]) / strlen(replace) + 1) + 1;
                char *out = xmalloc(cap);
                out[0] = '\0';
                const char *p = cmd[c];
                const char *h;
                while ((h = strstr(p, replace)) != NULL) {
                    strncat(out, p, (size_t)(h - p));
                    strcat(out, items.items[k]);
                    p = h + strlen(replace);
                }
                strcat(out, p);
                run[c] = out;
            }
            if (!substituted) {
                /* append item as final argument */
                run = xrealloc(run, sizeof(char *) * (size_t)(cmd_n + 2));
                run[cmd_n] = items.items[k];
                run[cmd_n + 1] = NULL;
            } else {
                run[cmd_n] = NULL;
            }
            if (verbose) {
                for (int c = 0; run[c]; c++)
                    fprintf(stderr, "%s%s", c ? " " : "", run[c]);
                fputc('\n', stderr);
            }
            int rc = run_command(run);
            if (rc != 0)
                status = rc == 127 || rc == 126 ? rc : 123;
            for (int c = 0; c < cmd_n; c++)
                if (run[c] != cmd[c])
                    free(run[c]);
            free(run);
        }
    } else {
        size_t batch = max_args > 0 ? (size_t)max_args : items.n;
        if (batch == 0)
            batch = 1;
        size_t done = 0;
        do {
            size_t take = items.n - done < batch ? items.n - done : batch;
            char **run = xmalloc(sizeof(char *) *
                                 (size_t)(cmd_n + (int)take + 1));
            for (int c = 0; c < cmd_n; c++)
                run[c] = cmd[c];
            for (size_t k = 0; k < take; k++)
                run[cmd_n + (int)k] = items.items[done + k];
            run[cmd_n + (int)take] = NULL;
            if (verbose) {
                for (int c = 0; run[c]; c++)
                    fprintf(stderr, "%s%s", c ? " " : "", run[c]);
                fputc('\n', stderr);
            }
            int rc = run_command(run);
            if (rc != 0)
                status = rc == 127 || rc == 126 ? rc : 123;
            free(run);
            done += take;
        } while (done < items.n);
    }
    lines_free(&items);
    return status;
}

/* ---------------- comparison and text layout tools ---------------- */

static int load_lines_path(const char *path, struct lines *ls)
{
    const char *label;
    FILE *f = open_input(path, &label);
    if (!f)
        return -1;
    int rc = read_lines(f, ls);
    if (f != stdin)
        fclose(f);
    if (rc < 0)
        err_msg(label);
    return rc;
}

static bool file_has_nul(const char *path)
{
    if (strcmp(path, "-") == 0)
        return false;
    FILE *f = fopen(path, "rb");
    if (!f)
        return false;
    unsigned char buf[8192];
    size_t n = fread(buf, 1, sizeof buf, f);
    fclose(f);
    for (size_t i = 0; i < n; i++)
        if (buf[i] == 0)
            return true;
    return false;
}

/* LCS-based diff. ops: ' ' keep, '-' delete from a, '+' add from b. */
struct diff_op {
    char kind;
    size_t ai, bi;
};

static struct diff_op *diff_compute(const struct lines *a,
                                    const struct lines *b, size_t *out_n,
                                    bool ignore_case, bool ignore_space,
                                    bool ignore_blank)
{
    (void)ignore_blank;
    size_t n = a->n, m = b->n;
    /* Trim common prefix/suffix to keep the DP table small. */
    size_t pre = 0;
    while (pre < n && pre < m &&
           strcmp(a->items[pre], b->items[pre]) == 0)
        pre++;
    size_t suf = 0;
    while (suf < n - pre && suf < m - pre &&
           strcmp(a->items[n - 1 - suf], b->items[m - 1 - suf]) == 0)
        suf++;
    size_t nn = n - pre - suf, mm = m - pre - suf;
    int *dp = xmalloc(sizeof(int) * (nn + 1) * (mm + 1));
    #define DP(i, j) dp[(i) * (mm + 1) + (j)]
    for (size_t i = 0; i <= nn; i++) DP(i, mm) = 0;
    for (size_t j = 0; j <= mm; j++) DP(nn, j) = 0;
    for (size_t ii = nn; ii-- > 0;) {
        for (size_t jj = mm; jj-- > 0;) {
            const char *x = a->items[pre + ii];
            const char *y = b->items[pre + jj];
            bool eq;
            if (ignore_case)
                eq = strcasecmp(x, y) == 0;
            else if (ignore_space) {
                /* compare with all whitespace removed */
                size_t xi = 0, yi = 0;
                eq = true;
                for (;;) {
                    while (x[xi] == ' ' || x[xi] == '\t') xi++;
                    while (y[yi] == ' ' || y[yi] == '\t') yi++;
                    if (x[xi] != y[yi]) { eq = false; break; }
                    if (!x[xi]) break;
                    xi++; yi++;
                }
            } else
                eq = strcmp(x, y) == 0;
            DP(ii, jj) = eq ? DP(ii + 1, jj + 1) + 1
                            : (DP(ii + 1, jj) > DP(ii, jj + 1)
                                   ? DP(ii + 1, jj)
                                   : DP(ii, jj + 1));
        }
    }
    struct diff_op *ops = xmalloc(sizeof *ops * (n + m + 1));
    size_t on = 0;
    for (size_t i = 0; i < pre; i++)
        ops[on++] = (struct diff_op){' ', i, i};
    size_t i = 0, j = 0;
    while (i < nn && j < mm) {
        const char *x = a->items[pre + i];
        const char *y = b->items[pre + j];
        bool eq = ignore_case ? strcasecmp(x, y) == 0
                              : strcmp(x, y) == 0;
        if (!eq && ignore_space) {
            size_t xi = 0, yi = 0;
            eq = true;
            for (;;) {
                while (x[xi] == ' ' || x[xi] == '\t') xi++;
                while (y[yi] == ' ' || y[yi] == '\t') yi++;
                if (x[xi] != y[yi]) { eq = false; break; }
                if (!x[xi]) break;
                xi++; yi++;
            }
        }
        if (eq) {
            ops[on++] = (struct diff_op){' ', pre + i, pre + j};
            i++; j++;
        } else if (DP(i + 1, j) >= DP(i, j + 1)) {
            ops[on++] = (struct diff_op){'-', pre + i, pre + j};
            i++;
        } else {
            ops[on++] = (struct diff_op){'+', pre + i, pre + j};
            j++;
        }
    }
    while (i < nn) {
        ops[on++] = (struct diff_op){'-', pre + i, pre + j};
        i++;
    }
    while (j < mm) {
        ops[on++] = (struct diff_op){'+', pre + i, pre + j};
        j++;
    }
    for (size_t k = 0; k < suf; k++)
        ops[on++] = (struct diff_op){' ', n - suf + k, m - suf + k};
    free(dp);
    #undef DP
    *out_n = on;
    return ops;
}

static int diff_files(const char *pa, const char *pb, bool unified,
                      bool brief, bool ignore_case, bool ignore_space,
                      const char *label_a, const char *label_b)
{
    struct lines a = {0}, b = {0};
    if (load_lines_path(pa, &a) < 0 || load_lines_path(pb, &b) < 0) {
        lines_free(&a);
        lines_free(&b);
        return 2;
    }
    size_t on = 0;
    struct diff_op *ops = diff_compute(&a, &b, &on, ignore_case,
                                       ignore_space, false);
    bool differ = false;
    for (size_t i = 0; i < on; i++)
        if (ops[i].kind != ' ')
            differ = true;
    if (!differ) {
        free(ops);
        lines_free(&a);
        lines_free(&b);
        return 0;
    }
    if (brief) {
        printf("Files %s and %s differ\n", pa, pb);
        free(ops);
        lines_free(&a);
        lines_free(&b);
        return 1;
    }
    if ((file_has_nul(pa) || file_has_nul(pb)) && !unified) {
        printf("Binary files %s and %s differ\n", pa, pb);
        free(ops);
        lines_free(&a);
        lines_free(&b);
        return 1;
    }
    if (unified) {
        printf("--- %s\n+++ %s\n", label_a ? label_a : pa,
               label_b ? label_b : pb);
        size_t i = 0;
        while (i < on) {
            /* find next change */
            size_t start = i;
            while (start < on && ops[start].kind == ' ')
                start++;
            if (start >= on)
                break;
            size_t hunk_begin = start > 3 ? start - 3 : 0;
            if (hunk_begin < i)
                hunk_begin = i;
            size_t last_change = start;
            size_t scan = start;
            while (scan < on) {
                if (ops[scan].kind != ' ')
                    last_change = scan;
                else if (scan - last_change > 6)
                    break;
                scan++;
            }
            size_t hunk_end = last_change + 4;
            if (hunk_end > on)
                hunk_end = on;
            size_t a_start = ops[hunk_begin].ai;
            size_t b_start = ops[hunk_begin].bi;
            size_t a_count = 0, b_count = 0;
            for (size_t k = hunk_begin; k < hunk_end; k++) {
                if (ops[k].kind != '+') a_count++;
                if (ops[k].kind != '-') b_count++;
            }
            printf("@@ -%zu,%zu +%zu,%zu @@\n",
                   a_count ? a_start + 1 : a_start, a_count,
                   b_count ? b_start + 1 : b_start, b_count);
            for (size_t k = hunk_begin; k < hunk_end; k++) {
                if (ops[k].kind == ' ')
                    printf(" %s\n", a.items[ops[k].ai]);
                else if (ops[k].kind == '-')
                    printf("-%s\n", a.items[ops[k].ai]);
                else
                    printf("+%s\n", b.items[ops[k].bi]);
            }
            i = hunk_end;
        }
    } else {
        size_t i = 0;
        while (i < on) {
            if (ops[i].kind == ' ') {
                i++;
                continue;
            }
            size_t j = i;
            size_t a_lo = ops[i].ai, b_lo = ops[i].bi;
            size_t a_hi = a_lo, b_hi = b_lo;
            bool has_del = false, has_add = false;
            while (j < on && ops[j].kind != ' ') {
                if (ops[j].kind == '-') {
                    has_del = true;
                    a_hi = ops[j].ai + 1;
                } else {
                    has_add = true;
                    b_hi = ops[j].bi + 1;
                }
                j++;
            }
            char kind = has_del && has_add ? 'c' : has_del ? 'd' : 'a';
            if (kind == 'a')
                printf("%zu", a_lo);
            else if (a_hi - a_lo == 1)
                printf("%zu", a_lo + 1);
            else
                printf("%zu,%zu", a_lo + 1, a_hi);
            putchar(kind);
            if (kind == 'd')
                printf("%zu", b_lo);
            else if (b_hi - b_lo == 1)
                printf("%zu", b_lo + 1);
            else
                printf("%zu,%zu", b_lo + 1, b_hi);
            putchar('\n');
            for (size_t k = i; k < j; k++)
                if (ops[k].kind == '-')
                    printf("< %s\n", a.items[ops[k].ai]);
            if (kind == 'c')
                printf("---\n");
            for (size_t k = i; k < j; k++)
                if (ops[k].kind == '+')
                    printf("> %s\n", b.items[ops[k].bi]);
            i = j;
        }
    }
    free(ops);
    lines_free(&a);
    lines_free(&b);
    return 1;
}

static int diff_dirs(const char *pa, const char *pb, bool unified,
                     bool brief, bool ignore_case, bool ignore_space)
{
    DIR *d = opendir(pa);
    if (!d) {
        err_msg(pa);
        return 2;
    }
    struct lines names = {0};
    struct dirent *e;
    while ((e = readdir(d)) != NULL) {
        if (strcmp(e->d_name, ".") && strcmp(e->d_name, ".."))
            lines_push(&names, e->d_name);
    }
    closedir(d);
    /* simple sort */
    for (size_t i = 0; i < names.n; i++)
        for (size_t j = i + 1; j < names.n; j++)
            if (strcmp(names.items[i], names.items[j]) > 0) {
                char *t = names.items[i];
                names.items[i] = names.items[j];
                names.items[j] = t;
            }
    int status = 0;
    for (size_t i = 0; i < names.n; i++) {
        char *ca = join_path(pa, names.items[i]);
        char *cb = join_path(pb, names.items[i]);
        struct stat sa, sb;
        bool oka = lstat(ca, &sa) == 0, okb = lstat(cb, &sb) == 0;
        if (oka && !okb) {
            printf("Only in %s: %s\n", pa, names.items[i]);
            status = 1;
        } else if (oka && okb && S_ISDIR(sa.st_mode) && S_ISDIR(sb.st_mode)) {
            int rc = diff_dirs(ca, cb, unified, brief, ignore_case,
                               ignore_space);
            if (rc) status = rc == 2 ? 2 : 1;
        } else if (oka && okb && S_ISREG(sa.st_mode) && S_ISREG(sb.st_mode)) {
            int rc = diff_files(ca, cb, unified, brief, ignore_case,
                                ignore_space, NULL, NULL);
            if (rc) status = rc == 2 ? 2 : 1;
        }
        free(ca);
        free(cb);
    }
    /* entries only in b */
    d = opendir(pb);
    if (d) {
        while ((e = readdir(d)) != NULL) {
            if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, ".."))
                continue;
            char *ca = join_path(pa, e->d_name);
            struct stat sa;
            if (lstat(ca, &sa) < 0) {
                printf("Only in %s: %s\n", pb, e->d_name);
                status = 1;
            }
            free(ca);
        }
        closedir(d);
    }
    lines_free(&names);
    return status;
}

static int tool_diff(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-u] [-q] [-r] [-i] [-w] FILE1 FILE2"))
        return 0;
    bool unified = false, brief = false, rec = false;
    bool ignore_case = false, ignore_space = false;
    const char *labels[2] = {NULL, NULL};
    int nlabels = 0;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (!no_more && strcmp(a, "-L") == 0 && i + 1 < argc &&
                 nlabels < 2)
            labels[nlabels++] = argv[++i];
        else if (!no_more && a[0] == '-' && a[1] && strcmp(a, "-") != 0) {
            for (const char *p = a + 1; *p; p++) {
                if (*p == 'u') unified = true;
                else if (*p == 'q') brief = true;
                else if (*p == 'r') rec = true;
                else if (*p == 'i') ignore_case = true;
                else if (*p == 'w' || *p == 'b') ignore_space = true;
                else if (*p == 'B' || *p == 'N' || *p == 'a') { }
                else if (*p == 'U' && isdigit((unsigned char)p[1])) {
                    unified = true;
                    break;
                } else {
                    fprintf(stderr, "pawnu: diff: unknown option: -%c\n", *p);
                    free(ops.items);
                    return 2;
                }
            }
        } else
            ops.items[ops.n++] = a;
    }
    if (ops.n != 2) {
        free(ops.items);
        return usage_error("[-u] [-q] [-r] [-i] [-w] FILE1 FILE2");
    }
    int rc;
    if (rec && is_dir_path(ops.items[0]) && is_dir_path(ops.items[1]))
        rc = diff_dirs(ops.items[0], ops.items[1], unified, brief,
                       ignore_case, ignore_space);
    else
        rc = diff_files(ops.items[0], ops.items[1], unified, brief,
                        ignore_case, ignore_space, labels[0], labels[1]);
    free(ops.items);
    return rc;
}

static int tool_cmp(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-l] [-s] [-n N] FILE1 FILE2 [SKIP1 [SKIP2]]"))
        return 0;
    bool list = false, silent = false;
    long long limit = -1;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (!no_more && strcmp(a, "-n") == 0 && i + 1 < argc)
            limit = strtoll(argv[++i], NULL, 0);
        else if (!no_more && a[0] == '-' && a[1] && strcmp(a, "-") != 0) {
            for (const char *p = a + 1; *p; p++) {
                if (*p == 'l') list = true;
                else if (*p == 's') silent = true;
                else if (*p == 'n' && p[1]) {
                    limit = strtoll(p + 1, NULL, 0);
                    break;
                } else {
                    fprintf(stderr, "pawnu: cmp: unknown option: -%c\n", *p);
                    free(ops.items);
                    return 2;
                }
            }
        } else
            ops.items[ops.n++] = a;
    }
    if (ops.n < 2 || ops.n > 4) {
        free(ops.items);
        return usage_error("[-l] [-s] [-n N] FILE1 FILE2 [SKIP1 [SKIP2]]");
    }
    long long skip1 = ops.n > 2 ? strtoll(ops.items[2], NULL, 0) : 0;
    long long skip2 = ops.n > 3 ? strtoll(ops.items[3], NULL, 0) : 0;
    FILE *fa = strcmp(ops.items[0], "-") == 0 ? stdin
                                              : fopen(ops.items[0], "rb");
    FILE *fb = strcmp(ops.items[1], "-") == 0 ? stdin
                                              : fopen(ops.items[1], "rb");
    if (!fa || !fb) {
        if (!silent)
            err_msg(!fa ? ops.items[0] : ops.items[1]);
        free(ops.items);
        return 2;
    }
    for (long long k = 0; k < skip1; k++) fgetc(fa);
    for (long long k = 0; k < skip2; k++) fgetc(fb);
    long long pos = 0, line = 1;
    int status = 0;
    for (;;) {
        if (limit >= 0 && pos >= limit)
            break;
        int ca = fgetc(fa), cb = fgetc(fb);
        if (ca == EOF && cb == EOF)
            break;
        pos++;
        if (ca == EOF || cb == EOF) {
            if (!silent)
                printf("cmp: EOF on %s after byte %lld, line %lld\n",
                       ca == EOF ? ops.items[0] : ops.items[1],
                       pos - 1, line);
            status = 1;
            break;
        }
        if (ca != cb) {
            status = 1;
            if (list) {
                printf("%lld %03o %03o\n", pos, ca, cb);
            } else {
                if (!silent)
                    printf("%s %s differ: byte %lld, line %lld\n",
                           ops.items[0], ops.items[1], pos, line);
                break;
            }
        }
        if (ca == '\n')
            line++;
    }
    if (fa != stdin) fclose(fa);
    if (fb != stdin) fclose(fb);
    free(ops.items);
    return status;
}

static int tool_comm(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-1] [-2] [-3] FILE1 FILE2"))
        return 0;
    bool hide[3] = {false, false, false};
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (a[0] == '-' && a[1] && strcmp(a, "-") != 0 &&
            strspn(a + 1, "123") == strlen(a + 1)) {
            for (const char *p = a + 1; *p; p++)
                hide[*p - '1'] = true;
        } else
            ops.items[ops.n++] = a;
    }
    if (ops.n != 2) {
        free(ops.items);
        return usage_error("[-1] [-2] [-3] FILE1 FILE2");
    }
    struct lines a = {0}, b = {0};
    if (load_lines_path(ops.items[0], &a) < 0 ||
        load_lines_path(ops.items[1], &b) < 0) {
        lines_free(&a); lines_free(&b); free(ops.items);
        return 2;
    }
    size_t i = 0, j = 0;
    while (i < a.n || j < b.n) {
        int cmp;
        if (j >= b.n) cmp = -1;
        else if (i >= a.n) cmp = 1;
        else cmp = strcmp(a.items[i], b.items[j]);
        if (cmp < 0) {
            if (!hide[0]) printf("%s\n", a.items[i]);
            i++;
        } else if (cmp > 0) {
            if (!hide[1]) printf("%s%s\n", hide[0] ? "" : "\t", b.items[j]);
            j++;
        } else {
            if (!hide[2])
                printf("%s%s%s\n", hide[0] ? "" : "\t",
                       hide[1] ? "" : "\t", a.items[i]);
            i++; j++;
        }
    }
    lines_free(&a); lines_free(&b); free(ops.items);
    return 0;
}

static char **split_fields(char *line, char delim, int *out_n)
{
    int cap = 8, n = 0;
    char **fields = xmalloc(sizeof(char *) * (size_t)cap);
    if (delim) {
        char *p = line;
        for (;;) {
            if (n == cap) {
                cap *= 2;
                fields = xrealloc(fields, sizeof(char *) * (size_t)cap);
            }
            fields[n++] = p;
            char *hit = strchr(p, delim);
            if (!hit)
                break;
            *hit = '\0';
            p = hit + 1;
        }
    } else {
        char *save = NULL;
        for (char *tok = strtok_r(line, " \t", &save); tok;
             tok = strtok_r(NULL, " \t", &save)) {
            if (n == cap) {
                cap *= 2;
                fields = xrealloc(fields, sizeof(char *) * (size_t)cap);
            }
            fields[n++] = tok;
        }
        if (n == 0) {
            fields[n++] = line;
        }
    }
    *out_n = n;
    return fields;
}

static int tool_join(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-t CHAR] [-1 N] [-2 N] [-a 1|2] FILE1 FILE2"))
        return 0;
    char delim = 0;
    int field1 = 1, field2 = 1;
    bool unpaired[2] = {false, false};
    const char *empty_fill = NULL;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (strcmp(a, "-t") == 0 && i + 1 < argc)
            delim = argv[++i][0];
        else if (strncmp(a, "-t", 2) == 0 && a[2])
            delim = a[2];
        else if (strcmp(a, "-1") == 0 && i + 1 < argc)
            field1 = atoi(argv[++i]);
        else if (strcmp(a, "-2") == 0 && i + 1 < argc)
            field2 = atoi(argv[++i]);
        else if (strncmp(a, "-1", 2) == 0 && a[2])
            field1 = atoi(a + 2);
        else if (strncmp(a, "-2", 2) == 0 && a[2])
            field2 = atoi(a + 2);
        else if (strcmp(a, "-a") == 0 && i + 1 < argc) {
            int which = atoi(argv[++i]);
            if (which == 1 || which == 2)
                unpaired[which - 1] = true;
        } else if (strncmp(a, "-a", 2) == 0 && a[2]) {
            int which = atoi(a + 2);
            if (which == 1 || which == 2)
                unpaired[which - 1] = true;
        } else if (strcmp(a, "-e") == 0 && i + 1 < argc)
            empty_fill = argv[++i];
        else if (a[0] == '-' && a[1] && strcmp(a, "-") != 0) {
            fprintf(stderr, "pawnu: join: unknown option: %s\n", a);
            free(ops.items);
            return 2;
        } else
            ops.items[ops.n++] = a;
    }
    if (ops.n != 2 || field1 < 1 || field2 < 1) {
        free(ops.items);
        return usage_error("[-t CHAR] [-1 N] [-2 N] [-a 1|2] FILE1 FILE2");
    }
    struct lines a = {0}, b = {0};
    if (load_lines_path(ops.items[0], &a) < 0 ||
        load_lines_path(ops.items[1], &b) < 0) {
        lines_free(&a); lines_free(&b); free(ops.items);
        return 2;
    }
    char out_delim = delim ? delim : ' ';
    /* Pre-split both sides. */
    char ***af = xmalloc(sizeof(char **) * (a.n + 1));
    char ***bf = xmalloc(sizeof(char **) * (b.n + 1));
    int *an = xmalloc(sizeof(int) * (a.n + 1));
    int *bn = xmalloc(sizeof(int) * (b.n + 1));
    char **acopy = xmalloc(sizeof(char *) * (a.n + 1));
    char **bcopy = xmalloc(sizeof(char *) * (b.n + 1));
    for (size_t i = 0; i < a.n; i++) {
        acopy[i] = xstrdup(a.items[i]);
        af[i] = split_fields(acopy[i], delim, &an[i]);
    }
    for (size_t i = 0; i < b.n; i++) {
        bcopy[i] = xstrdup(b.items[i]);
        bf[i] = split_fields(bcopy[i], delim, &bn[i]);
    }
    #define KEY(f, n, field) ((field) <= (n) ? (f)[(field) - 1] : "")
    size_t i = 0, j = 0;
    while (i < a.n || j < b.n) {
        int cmp;
        if (j >= b.n) cmp = -1;
        else if (i >= a.n) cmp = 1;
        else cmp = strcmp(KEY(af[i], an[i], field1),
                          KEY(bf[j], bn[j], field2));
        if (cmp < 0) {
            if (unpaired[0]) {
                printf("%s", KEY(af[i], an[i], field1));
                for (int k = 0; k < an[i]; k++)
                    if (k != field1 - 1)
                        printf("%c%s", out_delim,
                               af[i][k][0] || !empty_fill ? af[i][k]
                                                           : empty_fill);
                putchar('\n');
            }
            i++;
        } else if (cmp > 0) {
            if (unpaired[1]) {
                printf("%s", KEY(bf[j], bn[j], field2));
                for (int k = 0; k < bn[j]; k++)
                    if (k != field2 - 1)
                        printf("%c%s", out_delim, bf[j][k]);
                putchar('\n');
            }
            j++;
        } else {
            size_t i2 = i, j2 = j;
            while (i2 < a.n &&
                   strcmp(KEY(af[i2], an[i2], field1),
                          KEY(af[i], an[i], field1)) == 0)
                i2++;
            while (j2 < b.n &&
                   strcmp(KEY(bf[j2], bn[j2], field2),
                          KEY(bf[j], bn[j], field2)) == 0)
                j2++;
            for (size_t x = i; x < i2; x++) {
                for (size_t y = j; y < j2; y++) {
                    printf("%s", KEY(af[x], an[x], field1));
                    for (int k = 0; k < an[x]; k++)
                        if (k != field1 - 1)
                            printf("%c%s", out_delim, af[x][k]);
                    for (int k = 0; k < bn[y]; k++)
                        if (k != field2 - 1)
                            printf("%c%s", out_delim, bf[y][k]);
                    putchar('\n');
                }
            }
            i = i2;
            j = j2;
        }
    }
    #undef KEY
    for (size_t k = 0; k < a.n; k++) { free(af[k]); free(acopy[k]); }
    for (size_t k = 0; k < b.n; k++) { free(bf[k]); free(bcopy[k]); }
    free(af); free(bf); free(an); free(bn); free(acopy); free(bcopy);
    lines_free(&a); lines_free(&b); free(ops.items);
    return 0;
}

static int tool_paste(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-d LIST] [-s] [FILE...]"))
        return 0;
    const char *delims = "\t";
    bool serial = false;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (!no_more && strcmp(a, "-d") == 0 && i + 1 < argc)
            delims = argv[++i];
        else if (!no_more && strncmp(a, "-d", 2) == 0 && a[2])
            delims = a + 2;
        else if (!no_more && strcmp(a, "-s") == 0)
            serial = true;
        else if (!no_more && a[0] == '-' && a[1] && strcmp(a, "-") != 0) {
            fprintf(stderr, "pawnu: paste: unknown option: %s\n", a);
            free(ops.items);
            return 2;
        } else
            ops.items[ops.n++] = a;
    }
    /* Expand delimiter escapes into a byte list; \0 means empty. */
    char dlist[64];
    size_t dn = 0;
    for (const char *p = delims; *p && dn < sizeof dlist; p++) {
        if (*p == '\\' && p[1]) {
            p++;
            if (*p == 'n') dlist[dn++] = '\n';
            else if (*p == 't') dlist[dn++] = '\t';
            else if (*p == '\\') dlist[dn++] = '\\';
            else if (*p == '0') dlist[dn++] = '\0';
            else dlist[dn++] = *p;
        } else {
            dlist[dn++] = *p;
        }
    }
    if (dn == 0)
        dlist[dn++] = '\t';
    int nfiles = ops.n ? ops.n : 1;
    struct lines *all = xmalloc(sizeof(struct lines) * (size_t)nfiles);
    int status = 0;
    for (int i = 0; i < nfiles; i++) {
        memset(&all[i], 0, sizeof all[i]);
        if (load_lines_path(ops.n ? ops.items[i] : "-", &all[i]) < 0)
            status = 1;
    }
    if (serial) {
        for (int i = 0; i < nfiles; i++) {
            for (size_t k = 0; k < all[i].n; k++) {
                if (k) {
                    char d = dlist[(k - 1) % dn];
                    if (d) putchar(d);
                }
                fputs(all[i].items[k], stdout);
            }
            putchar('\n');
        }
    } else {
        size_t maxn = 0;
        for (int i = 0; i < nfiles; i++)
            if (all[i].n > maxn) maxn = all[i].n;
        for (size_t row = 0; row < maxn; row++) {
            for (int i = 0; i < nfiles; i++) {
                if (i) {
                    char d = dlist[(size_t)(i - 1) % dn];
                    if (d) putchar(d);
                }
                if (row < all[i].n)
                    fputs(all[i].items[row], stdout);
            }
            putchar('\n');
        }
    }
    for (int i = 0; i < nfiles; i++)
        lines_free(&all[i]);
    free(all);
    free(ops.items);
    return status;
}

/* Shared option parsing for expand/unexpand: returns tab width. */
static int parse_tab_width(int argc, char **argv, long *width,
                           bool *all_flag, bool *initial_flag,
                           struct operands *ops)
{
    *width = 8;
    *all_flag = false;
    *initial_flag = false;
    ops->items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops->n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (!no_more && strcmp(a, "-t") == 0 && i + 1 < argc) {
            /* take first stop of a list as the width */
            *width = strtol(argv[++i], NULL, 10);
        } else if (!no_more && strncmp(a, "-t", 2) == 0 && a[2]) {
            *width = strtol(a + 2, NULL, 10);
        } else if (!no_more && a[0] == '-' && isdigit((unsigned char)a[1])) {
            *width = strtol(a + 1, NULL, 10);
        } else if (!no_more && strcmp(a, "-a") == 0) {
            *all_flag = true;
        } else if (!no_more && strcmp(a, "-i") == 0) {
            *initial_flag = true;
        } else if (!no_more && strcmp(a, "--first-only") == 0) {
            *initial_flag = true;
        } else if (!no_more && a[0] == '-' && a[1] && strcmp(a, "-") != 0) {
            fprintf(stderr, "pawnu: %s: unknown option: %s\n", g_tool, a);
            return -1;
        } else
            ops->items[ops->n++] = a;
    }
    if (*width < 1)
        *width = 8;
    return 0;
}

static int tool_expand(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-t N] [-i] [FILE...]"))
        return 0;
    long width;
    bool all_flag, initial;
    struct operands ops;
    if (parse_tab_width(argc, argv, &width, &all_flag, &initial, &ops) < 0) {
        free(ops.items);
        return 2;
    }
    (void)all_flag;
    int status = 0;
    int n = ops.n ? ops.n : 1;
    for (int i = 0; i < n; i++) {
        struct lines ls = {0};
        if (load_lines_path(ops.n ? ops.items[i] : "-", &ls) < 0) {
            status = 1;
            continue;
        }
        for (size_t k = 0; k < ls.n; k++) {
            long col = 0;
            bool leading = true;
            for (const char *p = ls.items[k]; *p; p++) {
                if (*p == '\t' && (!initial || leading)) {
                    long spaces = width - (col % width);
                    for (long s = 0; s < spaces; s++)
                        putchar(' ');
                    col += spaces;
                } else {
                    putchar((unsigned char)*p);
                    if (*p != ' ' && *p != '\t')
                        leading = false;
                    col++;
                }
            }
            putchar('\n');
        }
        lines_free(&ls);
    }
    free(ops.items);
    return status;
}

static int tool_unexpand(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-t N] [-a] [FILE...]"))
        return 0;
    long width;
    bool all_flag, initial;
    struct operands ops;
    if (parse_tab_width(argc, argv, &width, &all_flag, &initial, &ops) < 0) {
        free(ops.items);
        return 2;
    }
    (void)initial;
    int status = 0;
    int n = ops.n ? ops.n : 1;
    for (int i = 0; i < n; i++) {
        struct lines ls = {0};
        if (load_lines_path(ops.n ? ops.items[i] : "-", &ls) < 0) {
            status = 1;
            continue;
        }
        for (size_t k = 0; k < ls.n; k++) {
            const char *p = ls.items[k];
            long col = 0;
            bool leading = true;
            while (*p) {
                if (*p == ' ' && (all_flag || leading)) {
                    long run = 0;
                    while (p[run] == ' ')
                        run++;
                    long remaining = run;
                    while (remaining > 0) {
                        long to_tab = width - (col % width);
                        if (remaining >= to_tab && to_tab > 1) {
                            putchar('\t');
                            col += to_tab;
                            remaining -= to_tab;
                        } else if (remaining >= width && to_tab == 1) {
                            /* one space then a full tab stop */
                            putchar(' ');
                            col++;
                            remaining--;
                        } else {
                            for (long s = 0; s < remaining; s++)
                                putchar(' ');
                            col += remaining;
                            remaining = 0;
                        }
                    }
                    p += run;
                } else {
                    putchar((unsigned char)*p);
                    if (*p == '\t')
                        col += width - (col % width);
                    else {
                        col++;
                        if (*p != ' ')
                            leading = false;
                    }
                    p++;
                }
            }
            putchar('\n');
        }
        lines_free(&ls);
    }
    free(ops.items);
    return status;
}

static int tool_fold(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-w N] [-s] [FILE...]"))
        return 0;
    long width = 80;
    bool at_spaces = false;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (!no_more && strcmp(a, "-w") == 0 && i + 1 < argc)
            width = strtol(argv[++i], NULL, 10);
        else if (!no_more && strncmp(a, "-w", 2) == 0 && a[2])
            width = strtol(a + 2, NULL, 10);
        else if (!no_more && a[0] == '-' && isdigit((unsigned char)a[1]))
            width = strtol(a + 1, NULL, 10);
        else if (!no_more && strcmp(a, "-s") == 0)
            at_spaces = true;
        else if (!no_more && strcmp(a, "-b") == 0) { }
        else if (!no_more && a[0] == '-' && a[1] && strcmp(a, "-") != 0) {
            fprintf(stderr, "pawnu: fold: unknown option: %s\n", a);
            free(ops.items);
            return 2;
        } else
            ops.items[ops.n++] = a;
    }
    if (width < 1) {
        free(ops.items);
        return usage_error("[-w N] [-s] [FILE...]");
    }
    int status = 0;
    int n = ops.n ? ops.n : 1;
    for (int i = 0; i < n; i++) {
        struct lines ls = {0};
        if (load_lines_path(ops.n ? ops.items[i] : "-", &ls) < 0) {
            status = 1;
            continue;
        }
        for (size_t k = 0; k < ls.n; k++) {
            const char *p = ls.items[k];
            size_t len = strlen(p);
            size_t pos = 0;
            if (len == 0) {
                putchar('\n');
                continue;
            }
            while (pos < len) {
                size_t take = len - pos;
                if (take > (size_t)width) {
                    take = (size_t)width;
                    if (at_spaces) {
                        size_t cut = take;
                        while (cut > 0 && p[pos + cut - 1] != ' ' &&
                               p[pos + cut - 1] != '\t')
                            cut--;
                        if (cut > 0)
                            take = cut;
                    }
                }
                fwrite(p + pos, 1, take, stdout);
                putchar('\n');
                pos += take;
            }
        }
        lines_free(&ls);
    }
    free(ops.items);
    return status;
}

static int tool_fmt(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-w N] [FILE...]"))
        return 0;
    long width = 75;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (!no_more && strcmp(a, "-w") == 0 && i + 1 < argc)
            width = strtol(argv[++i], NULL, 10);
        else if (!no_more && strncmp(a, "-w", 2) == 0 && a[2])
            width = strtol(a + 2, NULL, 10);
        else if (!no_more && a[0] == '-' && isdigit((unsigned char)a[1]))
            width = strtol(a + 1, NULL, 10);
        else if (!no_more && a[0] == '-' && a[1] && strcmp(a, "-") != 0) {
            fprintf(stderr, "pawnu: fmt: unknown option: %s\n", a);
            free(ops.items);
            return 2;
        } else
            ops.items[ops.n++] = a;
    }
    if (width < 1) {
        free(ops.items);
        return usage_error("[-w N] [FILE...]");
    }
    int status = 0;
    int n = ops.n ? ops.n : 1;
    for (int i = 0; i < n; i++) {
        struct lines ls = {0};
        if (load_lines_path(ops.n ? ops.items[i] : "-", &ls) < 0) {
            status = 1;
            continue;
        }
        long col = 0;
        bool at_para_start = true;
        for (size_t k = 0; k < ls.n; k++) {
            const char *line = ls.items[k];
            /* blank line ends the paragraph */
            bool blank = true;
            for (const char *p = line; *p; p++)
                if (*p != ' ' && *p != '\t')
                    blank = false;
            if (blank) {
                if (!at_para_start)
                    putchar('\n');
                putchar('\n');
                col = 0;
                at_para_start = true;
                continue;
            }
            char *copy = xstrdup(line);
            char *save = NULL;
            for (char *word = strtok_r(copy, " \t", &save); word;
                 word = strtok_r(NULL, " \t", &save)) {
                long wl = (long)strlen(word);
                if (col == 0) {
                    fputs(word, stdout);
                    col = wl;
                } else if (col + 1 + wl <= width) {
                    putchar(' ');
                    fputs(word, stdout);
                    col += 1 + wl;
                } else {
                    putchar('\n');
                    fputs(word, stdout);
                    col = wl;
                }
                at_para_start = false;
            }
            free(copy);
        }
        if (!at_para_start)
            putchar('\n');
        lines_free(&ls);
    }
    free(ops.items);
    return status;
}

static int tool_nl(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-b a|t|n] [-n ln|rn|rz] [-w N] [-s SEP] [FILE...]"))
        return 0;
    char body = 't';
    char format[3] = "rn";
    long width = 6, start = 1, incr = 1;
    const char *sep = "\t";
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        const char *val = NULL;
        char opt = 0;
        if (!no_more && a[0] == '-' && a[1] && strchr("bnwsvi", a[1]) &&
            strcmp(a, "-") != 0) {
            opt = a[1];
            if (a[2]) val = a + 2;
            else if (i + 1 < argc) val = argv[++i];
            if (!val) {
                free(ops.items);
                return usage_error("[-b a|t|n] [-n ln|rn|rz] [-w N] [FILE...]");
            }
        }
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (opt == 'b') body = val[0];
        else if (opt == 'n') snprintf(format, sizeof format, "%s", val);
        else if (opt == 'w') width = strtol(val, NULL, 10);
        else if (opt == 's') sep = val;
        else if (opt == 'v') start = strtol(val, NULL, 10);
        else if (opt == 'i') incr = strtol(val, NULL, 10);
        else if (!no_more && a[0] == '-' && a[1] && strcmp(a, "-") != 0) {
            fprintf(stderr, "pawnu: nl: unknown option: %s\n", a);
            free(ops.items);
            return 2;
        } else
            ops.items[ops.n++] = a;
    }
    long number = start;
    int status = 0;
    int n = ops.n ? ops.n : 1;
    for (int i = 0; i < n; i++) {
        struct lines ls = {0};
        if (load_lines_path(ops.n ? ops.items[i] : "-", &ls) < 0) {
            status = 1;
            continue;
        }
        for (size_t k = 0; k < ls.n; k++) {
            bool number_it = body == 'a' ||
                             (body == 't' && ls.items[k][0] != '\0');
            if (number_it) {
                if (strcmp(format, "ln") == 0)
                    printf("%-*ld", (int)width, number);
                else if (strcmp(format, "rz") == 0)
                    printf("%0*ld", (int)width, number);
                else
                    printf("%*ld", (int)width, number);
                fputs(sep, stdout);
                number += incr;
            } else {
                for (long s = 0; s < width; s++)
                    putchar(' ');
                fputs(sep, stdout);
            }
            puts(ls.items[k]);
        }
        lines_free(&ls);
    }
    free(ops.items);
    return status;
}

static unsigned char *read_operands_bytes(struct operands *ops,
                                          size_t *out_len, int *status)
{
    size_t cap = 65536, len = 0;
    unsigned char *buf = xmalloc(cap);
    int n = ops->n ? ops->n : 1;
    for (int i = 0; i < n; i++) {
        const char *path = ops->n ? ops->items[i] : "-";
        FILE *f = strcmp(path, "-") == 0 ? stdin : fopen(path, "rb");
        if (!f) {
            err_msg(path);
            *status = 1;
            continue;
        }
        size_t got;
        unsigned char chunk[32768];
        while ((got = fread(chunk, 1, sizeof chunk, f)) > 0) {
            if (len + got > cap) {
                while (len + got > cap)
                    cap *= 2;
                buf = xrealloc(buf, cap);
            }
            memcpy(buf + len, chunk, got);
            len += got;
        }
        if (f != stdin)
            fclose(f);
    }
    *out_len = len;
    return buf;
}

static int tool_od(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-A d|o|x|n] [-t TYPE] [-v] [-j N] [-N N] [FILE...]"))
        return 0;
    char addr = 'o';
    const char *type = "o2";
    bool verbose = false;
    long long skip = 0, limit = -1;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (!no_more && strcmp(a, "-A") == 0 && i + 1 < argc)
            addr = argv[++i][0];
        else if (!no_more && strncmp(a, "-A", 2) == 0 && a[2])
            addr = a[2];
        else if (!no_more && strcmp(a, "-t") == 0 && i + 1 < argc)
            type = argv[++i];
        else if (!no_more && strncmp(a, "-t", 2) == 0 && a[2])
            type = a + 2;
        else if (!no_more && strcmp(a, "-j") == 0 && i + 1 < argc)
            skip = strtoll(argv[++i], NULL, 0);
        else if (!no_more && strcmp(a, "-N") == 0 && i + 1 < argc)
            limit = strtoll(argv[++i], NULL, 0);
        else if (!no_more && a[0] == '-' && a[1] && strcmp(a, "-") != 0) {
            for (const char *p = a + 1; *p; p++) {
                if (*p == 'v') verbose = true;
                else if (*p == 'c') type = "c";
                else if (*p == 'x') type = "x2";
                else if (*p == 'd') type = "u2";
                else if (*p == 'o') type = "o2";
                else if (*p == 'b') type = "o1";
                else {
                    fprintf(stderr, "pawnu: od: unknown option: -%c\n", *p);
                    free(ops.items);
                    return 2;
                }
            }
        } else
            ops.items[ops.n++] = a;
    }
    int status = 0;
    size_t len = 0;
    unsigned char *data = read_operands_bytes(&ops, &len, &status);
    if (skip > 0) {
        if ((size_t)skip >= len)
            len = 0;
        else {
            memmove(data, data + skip, len - (size_t)skip);
            len -= (size_t)skip;
        }
    }
    if (limit >= 0 && (size_t)limit < len)
        len = (size_t)limit;
    int unit = 2;
    if (type[1] >= '1' && type[1] <= '8')
        unit = type[1] - '0';
    if (type[0] == 'c' || type[0] == 'a')
        unit = 1;
    size_t per_line = 16;
    unsigned char prev[16];
    bool have_prev = false, star_printed = false;
    for (size_t off = 0; off < len; off += per_line) {
        size_t chunk = len - off < per_line ? len - off : per_line;
        if (!verbose && have_prev && chunk == per_line &&
            memcmp(prev, data + off, per_line) == 0) {
            if (!star_printed) {
                puts("*");
                star_printed = true;
            }
            continue;
        }
        star_printed = false;
        memcpy(prev, data + off, chunk);
        have_prev = true;
        if (addr == 'd') printf("%07zu", off + (size_t)skip);
        else if (addr == 'x') printf("%06zx", off + (size_t)skip);
        else if (addr == 'o') printf("%07zo", off + (size_t)skip);
        for (size_t k = 0; k < chunk; k += (size_t)unit) {
            unsigned long long v = 0;
            size_t avail = chunk - k < (size_t)unit ? chunk - k
                                                    : (size_t)unit;
            for (size_t bidx = avail; bidx-- > 0;)
                v = (v << 8) | data[off + k + bidx];
            putchar(' ');
            switch (type[0]) {
            case 'x':
                printf("%0*llx", unit * 2, v);
                break;
            case 'o':
                printf("%0*llo", unit == 1 ? 3 : unit == 2 ? 6 : 11, v);
                break;
            case 'u':
                printf("%*llu", unit == 1 ? 3 : unit == 2 ? 5 : 10, v);
                break;
            case 'd': {
                long long sv = (long long)v;
                int bits = unit * 8;
                if (bits < 64 && (v >> (bits - 1)) & 1)
                    sv = (long long)(v - (1ULL << bits));
                printf("%*lld", unit == 1 ? 4 : unit == 2 ? 6 : 11, sv);
                break;
            }
            case 'c': {
                unsigned char c = data[off + k];
                if (c == '\n') printf(" \\n");
                else if (c == '\t') printf(" \\t");
                else if (c == '\r') printf(" \\r");
                else if (c == 0) printf(" \\0");
                else if (isprint(c)) printf("  %c", c);
                else printf(" %03o", c);
                break;
            }
            case 'a': {
                unsigned char c = data[off + k];
                printf("%3s", isprint(c) ? (char[]){(char)c, 0} :
                       c == ' ' ? "sp" : c == '\n' ? "nl" : "nul");
                break;
            }
            default:
                printf("%0*llo", 6, v);
                break;
            }
        }
        putchar('\n');
    }
    if (addr == 'd') printf("%07zu\n", len + (size_t)skip);
    else if (addr == 'x') printf("%06zx\n", len + (size_t)skip);
    else if (addr == 'o') printf("%07zo\n", len + (size_t)skip);
    free(data);
    free(ops.items);
    return status;
}

static int tool_hexdump(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-C] [-n N] [-s N] [FILE...]"))
        return 0;
    bool canonical = false;
    long long limit = -1, skip = 0;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (!no_more && strcmp(a, "-C") == 0)
            canonical = true;
        else if (!no_more && strcmp(a, "-n") == 0 && i + 1 < argc)
            limit = strtoll(argv[++i], NULL, 0);
        else if (!no_more && strncmp(a, "-n", 2) == 0 && a[2])
            limit = strtoll(a + 2, NULL, 0);
        else if (!no_more && strcmp(a, "-s") == 0 && i + 1 < argc)
            skip = strtoll(argv[++i], NULL, 0);
        else if (!no_more && a[0] == '-' && a[1] && strcmp(a, "-") != 0) {
            fprintf(stderr, "pawnu: hexdump: unknown option: %s\n", a);
            free(ops.items);
            return 2;
        } else
            ops.items[ops.n++] = a;
    }
    int status = 0;
    size_t len = 0;
    unsigned char *data = read_operands_bytes(&ops, &len, &status);
    if (skip > 0) {
        if ((size_t)skip >= len)
            len = 0;
        else {
            memmove(data, data + skip, len - (size_t)skip);
            len -= (size_t)skip;
        }
    }
    if (limit >= 0 && (size_t)limit < len)
        len = (size_t)limit;
    unsigned char prev[16];
    bool have_prev = false, star = false;
    for (size_t off = 0; off < len; off += 16) {
        size_t chunk = len - off < 16 ? len - off : 16;
        if (have_prev && chunk == 16 && memcmp(prev, data + off, 16) == 0) {
            if (!star) {
                puts("*");
                star = true;
            }
            continue;
        }
        star = false;
        memcpy(prev, data + off, chunk);
        have_prev = true;
        if (canonical) {
            printf("%08zx  ", off + (size_t)skip);
            for (size_t k = 0; k < 16; k++) {
                if (k == 8)
                    putchar(' ');
                if (k < chunk)
                    printf("%02x ", data[off + k]);
                else
                    printf("   ");
            }
            printf(" |");
            for (size_t k = 0; k < chunk; k++)
                putchar(isprint(data[off + k]) ? data[off + k] : '.');
            printf("|\n");
        } else {
            printf("%07zx ", off + (size_t)skip);
            for (size_t k = 0; k + 1 < chunk + (chunk % 2); k += 2) {
                unsigned v = data[off + k];
                if (k + 1 < chunk)
                    v |= (unsigned)data[off + k + 1] << 8;
                printf(" %04x", v);
            }
            putchar('\n');
        }
    }
    printf(canonical ? "%08zx\n" : "%07zx\n", len + (size_t)skip);
    free(data);
    free(ops.items);
    return status;
}

/* ---------------- hashes, base64, archives ---------------- */

/* MD5 and SHA-256 written from their public specifications
   (RFC 1321 / FIPS 180-4) for PawNU. */

struct md5_ctx {
    uint32_t h[4];
    uint64_t len;
    unsigned char buf[64];
    size_t buflen;
};

static const uint32_t MD5_K[64] = {
    0xd76aa478,0xe8c7b756,0x242070db,0xc1bdceee,0xf57c0faf,0x4787c62a,
    0xa8304613,0xfd469501,0x698098d8,0x8b44f7af,0xffff5bb1,0x895cd7be,
    0x6b901122,0xfd987193,0xa679438e,0x49b40821,0xf61e2562,0xc040b340,
    0x265e5a51,0xe9b6c7aa,0xd62f105d,0x02441453,0xd8a1e681,0xe7d3fbc8,
    0x21e1cde6,0xc33707d6,0xf4d50d87,0x455a14ed,0xa9e3e905,0xfcefa3f8,
    0x676f02d9,0x8d2a4c8a,0xfffa3942,0x8771f681,0x6d9d6122,0xfde5380c,
    0xa4beea44,0x4bdecfa9,0xf6bb4b60,0xbebfbc70,0x289b7ec6,0xeaa127fa,
    0xd4ef3085,0x04881d05,0xd9d4d039,0xe6db99e5,0x1fa27cf8,0xc4ac5665,
    0xf4292244,0x432aff97,0xab9423a7,0xfc93a039,0x655b59c3,0x8f0ccc92,
    0xffeff47d,0x85845dd1,0x6fa87e4f,0xfe2ce6e0,0xa3014314,0x4e0811a1,
    0xf7537e82,0xbd3af235,0x2ad7d2bb,0xeb86d391
};
static const int MD5_S[64] = {
    7,12,17,22,7,12,17,22,7,12,17,22,7,12,17,22,
    5,9,14,20,5,9,14,20,5,9,14,20,5,9,14,20,
    4,11,16,23,4,11,16,23,4,11,16,23,4,11,16,23,
    6,10,15,21,6,10,15,21,6,10,15,21,6,10,15,21
};

static uint32_t rol32(uint32_t v, int n)
{
    return (v << n) | (v >> (32 - n));
}

static void md5_block(struct md5_ctx *c, const unsigned char *p)
{
    uint32_t w[16];
    for (int i = 0; i < 16; i++)
        w[i] = (uint32_t)p[i * 4] | (uint32_t)p[i * 4 + 1] << 8 |
               (uint32_t)p[i * 4 + 2] << 16 | (uint32_t)p[i * 4 + 3] << 24;
    uint32_t a = c->h[0], b = c->h[1], cc = c->h[2], d = c->h[3];
    for (int i = 0; i < 64; i++) {
        uint32_t f;
        int g;
        if (i < 16)      { f = (b & cc) | (~b & d); g = i; }
        else if (i < 32) { f = (d & b) | (~d & cc); g = (5 * i + 1) % 16; }
        else if (i < 48) { f = b ^ cc ^ d;          g = (3 * i + 5) % 16; }
        else             { f = cc ^ (b | ~d);       g = (7 * i) % 16; }
        uint32_t tmp = d;
        d = cc;
        cc = b;
        b = b + rol32(a + f + MD5_K[i] + w[g], MD5_S[i]);
        a = tmp;
    }
    c->h[0] += a; c->h[1] += b; c->h[2] += cc; c->h[3] += d;
}

static void md5_init(struct md5_ctx *c)
{
    c->h[0] = 0x67452301; c->h[1] = 0xefcdab89;
    c->h[2] = 0x98badcfe; c->h[3] = 0x10325476;
    c->len = 0;
    c->buflen = 0;
}

static void md5_update(struct md5_ctx *c, const unsigned char *data,
                       size_t len)
{
    c->len += len;
    while (len) {
        size_t take = 64 - c->buflen;
        if (take > len) take = len;
        memcpy(c->buf + c->buflen, data, take);
        c->buflen += take;
        data += take;
        len -= take;
        if (c->buflen == 64) {
            md5_block(c, c->buf);
            c->buflen = 0;
        }
    }
}

static void md5_final(struct md5_ctx *c, unsigned char out[16])
{
    uint64_t bits = c->len * 8;
    unsigned char pad = 0x80;
    md5_update(c, &pad, 1);
    unsigned char zero = 0;
    while (c->buflen != 56)
        md5_update(c, &zero, 1);
    unsigned char lenbuf[8];
    for (int i = 0; i < 8; i++)
        lenbuf[i] = (unsigned char)(bits >> (8 * i));
    /* feed length without touching c->len accounting further */
    for (int i = 0; i < 8; i++) {
        c->buf[c->buflen++] = lenbuf[i];
        if (c->buflen == 64) {
            md5_block(c, c->buf);
            c->buflen = 0;
        }
    }
    for (int i = 0; i < 4; i++)
        for (int j = 0; j < 4; j++)
            out[i * 4 + j] = (unsigned char)(c->h[i] >> (8 * j));
}

struct sha256_ctx {
    uint32_t h[8];
    uint64_t len;
    unsigned char buf[64];
    size_t buflen;
};

static const uint32_t SHA256_K[64] = {
    0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,
    0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,
    0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,
    0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,
    0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,
    0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,
    0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,
    0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,
    0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
};

static uint32_t ror32(uint32_t v, int n)
{
    return (v >> n) | (v << (32 - n));
}

static void sha256_block(struct sha256_ctx *c, const unsigned char *p)
{
    uint32_t w[64];
    for (int i = 0; i < 16; i++)
        w[i] = (uint32_t)p[i * 4] << 24 | (uint32_t)p[i * 4 + 1] << 16 |
               (uint32_t)p[i * 4 + 2] << 8 | (uint32_t)p[i * 4 + 3];
    for (int i = 16; i < 64; i++) {
        uint32_t s0 = ror32(w[i - 15], 7) ^ ror32(w[i - 15], 18) ^
                      (w[i - 15] >> 3);
        uint32_t s1 = ror32(w[i - 2], 17) ^ ror32(w[i - 2], 19) ^
                      (w[i - 2] >> 10);
        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    uint32_t a = c->h[0], b = c->h[1], cc = c->h[2], d = c->h[3];
    uint32_t e = c->h[4], f = c->h[5], g = c->h[6], h = c->h[7];
    for (int i = 0; i < 64; i++) {
        uint32_t s1 = ror32(e, 6) ^ ror32(e, 11) ^ ror32(e, 25);
        uint32_t ch = (e & f) ^ (~e & g);
        uint32_t t1 = h + s1 + ch + SHA256_K[i] + w[i];
        uint32_t s0 = ror32(a, 2) ^ ror32(a, 13) ^ ror32(a, 22);
        uint32_t maj = (a & b) ^ (a & cc) ^ (b & cc);
        uint32_t t2 = s0 + maj;
        h = g; g = f; f = e; e = d + t1;
        d = cc; cc = b; b = a; a = t1 + t2;
    }
    c->h[0] += a; c->h[1] += b; c->h[2] += cc; c->h[3] += d;
    c->h[4] += e; c->h[5] += f; c->h[6] += g; c->h[7] += h;
}

static void sha256_init(struct sha256_ctx *c)
{
    static const uint32_t init[8] = {
        0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,
        0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19
    };
    memcpy(c->h, init, sizeof init);
    c->len = 0;
    c->buflen = 0;
}

static void sha256_update(struct sha256_ctx *c, const unsigned char *data,
                          size_t len)
{
    c->len += len;
    while (len) {
        size_t take = 64 - c->buflen;
        if (take > len) take = len;
        memcpy(c->buf + c->buflen, data, take);
        c->buflen += take;
        data += take;
        len -= take;
        if (c->buflen == 64) {
            sha256_block(c, c->buf);
            c->buflen = 0;
        }
    }
}

static void sha256_final(struct sha256_ctx *c, unsigned char out[32])
{
    uint64_t bits = c->len * 8;
    unsigned char pad = 0x80;
    sha256_update(c, &pad, 1);
    unsigned char zero = 0;
    while (c->buflen != 56)
        sha256_update(c, &zero, 1);
    for (int i = 7; i >= 0; i--) {
        c->buf[c->buflen++] = (unsigned char)(bits >> (8 * i));
        if (c->buflen == 64) {
            sha256_block(c, c->buf);
            c->buflen = 0;
        }
    }
    for (int i = 0; i < 8; i++)
        for (int j = 0; j < 4; j++)
            out[i * 4 + j] = (unsigned char)(c->h[i] >> (24 - 8 * j));
}

static int hash_stream(FILE *f, bool use_sha, char *hex, size_t hexcap)
{
    unsigned char buf[32768];
    size_t n;
    if (use_sha) {
        struct sha256_ctx c;
        sha256_init(&c);
        while ((n = fread(buf, 1, sizeof buf, f)) > 0)
            sha256_update(&c, buf, n);
        if (ferror(f))
            return -1;
        unsigned char digest[32];
        sha256_final(&c, digest);
        for (int i = 0; i < 32 && (size_t)(i * 2 + 2) < hexcap; i++)
            snprintf(hex + i * 2, 3, "%02x", digest[i]);
    } else {
        struct md5_ctx c;
        md5_init(&c);
        while ((n = fread(buf, 1, sizeof buf, f)) > 0)
            md5_update(&c, buf, n);
        if (ferror(f))
            return -1;
        unsigned char digest[16];
        md5_final(&c, digest);
        for (int i = 0; i < 16 && (size_t)(i * 2 + 2) < hexcap; i++)
            snprintf(hex + i * 2, 3, "%02x", digest[i]);
    }
    return 0;
}

static int tool_hashsum(int argc, char **argv, bool use_sha)
{
    if (help_or_version(argc, argv, "[-c] [-b] [-t] [FILE...]"))
        return 0;
    bool check = false, binary = false;
    struct operands ops;
    if (collect_operands(argc, argv, "cbt", (bool[]){false, false, false},
                         &ops) < 0) {
        free(ops.items);
        return 2;
    }
    /* re-scan flags (collect_operands already validated them) */
    for (int i = 1; i < argc; i++) {
        if (argv[i][0] == '-' && argv[i][1] && strcmp(argv[i], "-") != 0) {
            if (strchr(argv[i], 'c')) check = true;
            if (strchr(argv[i], 'b')) binary = true;
            if (strcmp(argv[i], "--") == 0)
                break;
        }
    }
    int status = 0;
    int n = ops.n ? ops.n : 1;
    size_t hexlen = use_sha ? 64 : 32;
    for (int i = 0; i < n; i++) {
        const char *path = ops.n ? ops.items[i] : "-";
        if (!check) {
            FILE *f = strcmp(path, "-") == 0 ? stdin : fopen(path, "rb");
            if (!f) {
                err_msg(path);
                status = 1;
                continue;
            }
            char hex[65] = {0};
            if (hash_stream(f, use_sha, hex, sizeof hex) < 0) {
                err_msg(path);
                status = 1;
            } else {
                printf("%s %c%s\n", hex, binary ? '*' : ' ', path);
            }
            if (f != stdin)
                fclose(f);
        } else {
            struct lines ls = {0};
            if (load_lines_path(path, &ls) < 0) {
                status = 1;
                continue;
            }
            for (size_t k = 0; k < ls.n; k++) {
                const char *line = ls.items[k];
                if (strlen(line) < hexlen + 2 || line[hexlen] != ' ') {
                    fprintf(stderr, "pawnu: %s: improperly formatted "
                                    "checksum line\n", g_tool);
                    status = 1;
                    continue;
                }
                char expected[65];
                memcpy(expected, line, hexlen);
                expected[hexlen] = '\0';
                const char *file = line + hexlen + 1;
                if (*file == '*' || *file == ' ')
                    file++;
                FILE *f = strcmp(file, "-") == 0 ? stdin
                                                 : fopen(file, "rb");
                if (!f) {
                    printf("%s: FAILED open or read\n", file);
                    status = 1;
                    continue;
                }
                char hex[65] = {0};
                hash_stream(f, use_sha, hex, sizeof hex);
                if (f != stdin)
                    fclose(f);
                bool ok = strcmp(hex, expected) == 0;
                printf("%s: %s\n", file, ok ? "OK" : "FAILED");
                if (!ok)
                    status = 1;
            }
            lines_free(&ls);
        }
    }
    free(ops.items);
    return status;
}

static int tool_md5sum(int argc, char **argv)
{
    return tool_hashsum(argc, argv, false);
}

static int tool_sha256sum(int argc, char **argv)
{
    return tool_hashsum(argc, argv, true);
}

static int tool_base64(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-d] [-w COLS] [-i] [FILE...]"))
        return 0;
    bool decode = false, ignore_garbage = false;
    long wrap = 76;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (!no_more && strcmp(a, "-w") == 0 && i + 1 < argc)
            wrap = strtol(argv[++i], NULL, 10);
        else if (!no_more && strncmp(a, "-w", 2) == 0 && a[2])
            wrap = strtol(a + 2, NULL, 10);
        else if (!no_more && a[0] == '-' && a[1] && strcmp(a, "-") != 0) {
            for (const char *p = a + 1; *p; p++) {
                if (*p == 'd') decode = true;
                else if (*p == 'i') ignore_garbage = true;
                else {
                    fprintf(stderr, "pawnu: base64: unknown option: -%c\n",
                            *p);
                    free(ops.items);
                    return 2;
                }
            }
        } else
            ops.items[ops.n++] = a;
    }
    int status = 0;
    size_t len = 0;
    unsigned char *data = read_operands_bytes(&ops, &len, &status);
    static const char alpha[] =
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    if (!decode) {
        long col = 0;
        for (size_t i = 0; i < len; i += 3) {
            size_t rem = len - i;
            unsigned v = (unsigned)data[i] << 16;
            if (rem > 1) v |= (unsigned)data[i + 1] << 8;
            if (rem > 2) v |= data[i + 2];
            char out[4];
            out[0] = alpha[(v >> 18) & 63];
            out[1] = alpha[(v >> 12) & 63];
            out[2] = rem > 1 ? alpha[(v >> 6) & 63] : '=';
            out[3] = rem > 2 ? alpha[v & 63] : '=';
            for (int k = 0; k < 4; k++) {
                putchar(out[k]);
                col++;
                if (wrap > 0 && col >= wrap) {
                    putchar('\n');
                    col = 0;
                }
            }
        }
        if (col > 0)
            putchar('\n');
    } else {
        int vals[4], vn = 0;
        for (size_t i = 0; i < len; i++) {
            unsigned char c = data[i];
            if (isspace(c))
                continue;
            if (c == '=') {
                vals[vn++] = -1;
            } else {
                const char *hit = strchr(alpha, c);
                if (!hit) {
                    if (ignore_garbage)
                        continue;
                    err_plain("invalid input");
                    free(data);
                    free(ops.items);
                    return 1;
                }
                vals[vn++] = (int)(hit - alpha);
            }
            if (vn == 4) {
                unsigned v = 0;
                int pads = 0;
                for (int k = 0; k < 4; k++) {
                    if (vals[k] < 0) {
                        pads++;
                        v <<= 6;
                    } else {
                        v = (v << 6) | (unsigned)vals[k];
                    }
                }
                putchar((int)(v >> 16) & 0xff);
                if (pads < 2)
                    putchar((int)(v >> 8) & 0xff);
                if (pads < 1)
                    putchar((int)v & 0xff);
                vn = 0;
            }
        }
        if (vn != 0) {
            err_plain("invalid input length");
            status = 1;
        }
    }
    free(data);
    free(ops.items);
    return status;
}

/* ---- tar (ustar) ---- */

static void tar_octal(char *field, size_t width, unsigned long long v)
{
    /* width includes the trailing NUL/space */
    char tmp[32];
    snprintf(tmp, sizeof tmp, "%0*llo", (int)width - 1, v);
    memcpy(field, tmp, width - 1);
    field[width - 1] = '\0';
}

static unsigned long long tar_number(const char *field, size_t width)
{
    char tmp[32];
    size_t n = width < sizeof tmp - 1 ? width : sizeof tmp - 1;
    memcpy(tmp, field, n);
    tmp[n] = '\0';
    return strtoull(tmp, NULL, 8);
}

static int tar_write_header(FILE *out, const char *name,
                            const struct stat *st, char type,
                            const char *linkname)
{
    unsigned char block[512];
    memset(block, 0, sizeof block);
    const char *prefix = "";
    char prefix_buf[156] = "";
    const char *short_name = name;
    if (strlen(name) > 100) {
        /* split at a slash so prefix <= 155 and name <= 100 */
        const char *best = NULL;
        for (const char *p = name; *p; p++) {
            if (*p == '/' && (size_t)(p - name) <= 155 &&
                strlen(p + 1) <= 100)
                best = p;
        }
        if (!best) {
            fprintf(stderr, "pawnu: tar: name too long: %s\n", name);
            return -1;
        }
        size_t pl = (size_t)(best - name);
        memcpy(prefix_buf, name, pl);
        prefix_buf[pl] = '\0';
        prefix = prefix_buf;
        short_name = best + 1;
    }
    memcpy(block, short_name, strlen(short_name));
    tar_octal((char *)block + 100, 8, (unsigned)(st->st_mode & 07777));
    tar_octal((char *)block + 108, 8, st->st_uid);
    tar_octal((char *)block + 116, 8, st->st_gid);
    tar_octal((char *)block + 124, 12,
              type == '0' ? (unsigned long long)st->st_size : 0);
    tar_octal((char *)block + 136, 12,
              (unsigned long long)st->st_mtime);
    memset(block + 148, ' ', 8);
    block[156] = (unsigned char)type;
    if (linkname)
        memcpy(block + 157, linkname,
               strlen(linkname) < 100 ? strlen(linkname) : 100);
    memcpy(block + 257, "ustar", 6);
    memcpy(block + 263, "00", 2);
    char ub[32], gb[32];
    const char *un = user_name(st->st_uid, ub, sizeof ub);
    const char *gn = group_name(st->st_gid, gb, sizeof gb);
    memcpy(block + 265, un, strlen(un) < 32 ? strlen(un) : 31);
    memcpy(block + 297, gn, strlen(gn) < 32 ? strlen(gn) : 31);
    tar_octal((char *)block + 329, 8, 0);
    tar_octal((char *)block + 337, 8, 0);
    if (prefix[0])
        memcpy(block + 345, prefix, strlen(prefix));
    unsigned sum = 0;
    for (int i = 0; i < 512; i++)
        sum += block[i];
    char chk[16];
    snprintf(chk, sizeof chk, "%06o", sum);
    memcpy(block + 148, chk, 6);
    block[154] = '\0';
    block[155] = ' ';
    return fwrite(block, 1, 512, out) == 512 ? 0 : -1;
}

static int tar_add(FILE *out, const char *path, bool verbose)
{
    struct stat st;
    if (lstat(path, &st) < 0) {
        err_msg(path);
        return 1;
    }
    /* strip leading / and ./ for archive names */
    const char *name = path;
    while (name[0] == '/' || (name[0] == '.' && name[1] == '/'))
        name += name[0] == '/' ? 1 : 2;
    if (!*name)
        name = ".";
    int status = 0;
    if (S_ISDIR(st.st_mode)) {
        char dirname_buf[PATH_MAX];
        snprintf(dirname_buf, sizeof dirname_buf, "%s%s", name,
                 name[strlen(name) - 1] == '/' ? "" : "/");
        if (strcmp(name, ".") != 0) {
            if (tar_write_header(out, dirname_buf, &st, '5', NULL) < 0)
                return 1;
            if (verbose)
                puts(dirname_buf);
        }
        DIR *d = opendir(path);
        if (!d) {
            err_msg(path);
            return 1;
        }
        struct lines names = {0};
        struct dirent *e;
        while ((e = readdir(d)) != NULL)
            if (strcmp(e->d_name, ".") && strcmp(e->d_name, ".."))
                lines_push(&names, e->d_name);
        closedir(d);
        for (size_t i = 0; i < names.n; i++)
            for (size_t j = i + 1; j < names.n; j++)
                if (strcmp(names.items[i], names.items[j]) > 0) {
                    char *t = names.items[i];
                    names.items[i] = names.items[j];
                    names.items[j] = t;
                }
        for (size_t i = 0; i < names.n; i++) {
            char *child = join_path(path, names.items[i]);
            if (tar_add(out, child, verbose))
                status = 1;
            free(child);
        }
        lines_free(&names);
        return status;
    }
    if (S_ISLNK(st.st_mode)) {
        char target[PATH_MAX];
        ssize_t n = readlink(path, target, sizeof target - 1);
        if (n < 0) {
            err_msg(path);
            return 1;
        }
        target[n] = '\0';
        if (tar_write_header(out, name, &st, '2', target) < 0)
            return 1;
        if (verbose)
            puts(name);
        return 0;
    }
    if (!S_ISREG(st.st_mode)) {
        fprintf(stderr, "pawnu: tar: %s: not a regular file, skipped\n",
                path);
        return 1;
    }
    FILE *f = fopen(path, "rb");
    if (!f) {
        err_msg(path);
        return 1;
    }
    if (tar_write_header(out, name, &st, '0', NULL) < 0) {
        fclose(f);
        return 1;
    }
    if (verbose)
        puts(name);
    char buf[32768];
    size_t got;
    unsigned long long written = 0;
    while ((got = fread(buf, 1, sizeof buf, f)) > 0) {
        fwrite(buf, 1, got, out);
        written += got;
    }
    fclose(f);
    size_t pad = (512 - (written % 512)) % 512;
    static const char zeros[512] = {0};
    if (pad)
        fwrite(zeros, 1, pad, out);
    return 0;
}

static bool tar_name_safe(const char *name)
{
    if (name[0] == '/')
        return false;
    const char *p = name;
    while (*p) {
        if ((p == name || p[-1] == '/') && p[0] == '.' && p[1] == '.' &&
            (p[2] == '/' || p[2] == '\0'))
            return false;
        p++;
    }
    return true;
}

static void make_parent_dirs(const char *path)
{
    char *copy = xstrdup(path);
    for (char *p = copy + 1; *p; p++) {
        if (*p == '/') {
            *p = '\0';
            mkdir(copy, 0777);
            *p = '/';
        }
    }
    free(copy);
}

static int tool_tar(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-c|-t|-x] [-z] [-v] -f ARCHIVE [FILE...]"))
        return 0;
    char mode = 0;
    bool verbose = false, gzip_flag = false;
    const char *archive = NULL;
    const char *chdir_to = NULL;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    int i = 1;
    /* old-style first argument without a dash, e.g. "tar cf a.tar f" */
    if (i < argc && argv[i][0] != '-' &&
        strspn(argv[i], "ctxzvf") == strlen(argv[i]) && argv[i][0]) {
        for (const char *p = argv[i]; *p; p++) {
            if (*p == 'c' || *p == 't' || *p == 'x') mode = *p;
            else if (*p == 'v') verbose = true;
            else if (*p == 'z') gzip_flag = true;
            else if (*p == 'f' && i + 1 < argc) archive = argv[i + 1];
        }
        i += archive ? 2 : 1;
    }
    bool no_more = false;
    for (; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (!no_more && a[0] == '-' && a[1] &&
                 strspn(a + 1, "ctxzvfC") == strlen(a + 1)) {
            for (const char *p = a + 1; *p; p++) {
                if (*p == 'c' || *p == 't' || *p == 'x') mode = *p;
                else if (*p == 'v') verbose = true;
                else if (*p == 'z') gzip_flag = true;
                else if (*p == 'f') {
                    if (p[1]) { archive = p + 1; break; }
                    if (i + 1 < argc) archive = argv[++i];
                } else if (*p == 'C') {
                    if (p[1]) { chdir_to = p + 1; break; }
                    if (i + 1 < argc) chdir_to = argv[++i];
                }
            }
        } else if (!no_more && a[0] == '-' && a[1] &&
                   (strncmp(a, "-f", 2) == 0 || strncmp(a, "-C", 2) == 0)) {
            if (a[1] == 'f') archive = a + 2;
            else chdir_to = a + 2;
        } else if (!no_more && a[0] == '-' && a[1]) {
            fprintf(stderr, "pawnu: tar: unknown option: %s\n", a);
            free(ops.items);
            return 2;
        } else
            ops.items[ops.n++] = a;
    }
    if (!mode) {
        free(ops.items);
        return usage_error("[-c|-t|-x] [-z] [-v] -f ARCHIVE [FILE...]");
    }
    char *archive_abs = NULL;
    if (chdir_to && archive && strcmp(archive, "-") != 0 &&
        archive[0] != '/') {
        archive_abs = lexical_absolute(archive);
        if (archive_abs)
            archive = archive_abs;
    }
    if (chdir_to && chdir(chdir_to) < 0) {
        err_msg(chdir_to);
        free(ops.items);
        return 1;
    }
    int status = 0;
    if (mode == 'c') {
        if (ops.n == 0) {
            free(ops.items);
            return usage_error("-c -f ARCHIVE FILE...");
        }
        FILE *out = stdout;
        gzFile gz = NULL;
        char *tmpname = NULL;
        if (gzip_flag) {
            /* build plain tar in a temp stream, then gzip it */
            tmpname = xstrdup("/tmp/pawnu-tar-XXXXXX");
            int fd = mkstemp(tmpname);
            if (fd < 0) {
                err_msg("temporary file");
                free(tmpname);
                free(ops.items);
                return 1;
            }
            out = fdopen(fd, "wb");
        } else if (archive && strcmp(archive, "-") != 0) {
            out = fopen(archive, "wb");
            if (!out) {
                err_msg(archive);
                free(ops.items);
                return 1;
            }
        }
        for (int k = 0; k < ops.n; k++)
            if (tar_add(out, ops.items[k], verbose))
                status = 1;
        static const char zeros[1024] = {0};
        fwrite(zeros, 1, 1024, out);
        if (gzip_flag) {
            fclose(out);
            FILE *in = fopen(tmpname, "rb");
            gz = gzopen(archive && strcmp(archive, "-") != 0
                            ? archive : "/dev/stdout", "wb");
            if (!in || !gz) {
                err_msg(archive ? archive : "standard output");
                status = 1;
            } else {
                char buf[32768];
                size_t got;
                while ((got = fread(buf, 1, sizeof buf, in)) > 0)
                    gzwrite(gz, buf, (unsigned)got);
                fclose(in);
                gzclose(gz);
            }
            unlink(tmpname);
            free(tmpname);
        } else if (out != stdout) {
            fclose(out);
        } else {
            fflush(out);
        }
        free(ops.items);
        return status;
    }
    /* list or extract */
    FILE *in = stdin;
    gzFile gz = NULL;
    char *tmpname = NULL;
    if (gzip_flag) {
        gz = gzopen(archive && strcmp(archive, "-") != 0 ? archive
                                                         : "/dev/stdin",
                    "rb");
        if (!gz) {
            err_msg(archive ? archive : "standard input");
            free(ops.items);
            return 1;
        }
        tmpname = xstrdup("/tmp/pawnu-tar-XXXXXX");
        int fd = mkstemp(tmpname);
        FILE *tmp = fdopen(fd, "wb");
        char buf[32768];
        int got;
        while ((got = gzread(gz, buf, sizeof buf)) > 0)
            fwrite(buf, 1, (size_t)got, tmp);
        fclose(tmp);
        gzclose(gz);
        in = fopen(tmpname, "rb");
    } else if (archive && strcmp(archive, "-") != 0) {
        in = fopen(archive, "rb");
        if (!in) {
            err_msg(archive);
            free(ops.items);
            return 1;
        }
    }
    unsigned char block[512];
    while (fread(block, 1, 512, in) == 512) {
        bool all_zero = true;
        for (int k = 0; k < 512; k++)
            if (block[k]) all_zero = false;
        if (all_zero)
            break;
        char name[512];
        char prefix[156];
        memcpy(name, block, 100);
        name[100] = '\0';
        memcpy(prefix, block + 345, 155);
        prefix[155] = '\0';
        char full[PATH_MAX];
        if (prefix[0])
            snprintf(full, sizeof full, "%s/%s", prefix, name);
        else
            snprintf(full, sizeof full, "%s", name);
        unsigned long long size = tar_number((char *)block + 124, 12);
        unsigned mode_bits = (unsigned)tar_number((char *)block + 100, 8);
        time_t mtime = (time_t)tar_number((char *)block + 136, 12);
        char type = (char)block[156];
        char linkname[101];
        memcpy(linkname, block + 157, 100);
        linkname[100] = '\0';
        bool wanted = ops.n == 0;
        for (int k = 0; k < ops.n; k++)
            if (strcmp(ops.items[k], full) == 0)
                wanted = true;
        if (mode == 't') {
            if (wanted) {
                if (verbose) {
                    char ms[11];
                    mode_t mm = mode_bits;
                    if (type == '5') mm |= S_IFDIR;
                    else if (type == '2') mm |= S_IFLNK;
                    else mm |= S_IFREG;
                    mode_string(mm, ms);
                    struct tm tmv;
                    localtime_r(&mtime, &tmv);
                    char tb[32];
                    strftime(tb, sizeof tb, "%Y-%m-%d %H:%M", &tmv);
                    printf("%s %llu/%llu %10llu %s %s", ms,
                           tar_number((char *)block + 108, 8),
                           tar_number((char *)block + 116, 8),
                           size, tb, full);
                    if (type == '2')
                        printf(" -> %s", linkname);
                    putchar('\n');
                } else {
                    puts(full);
                }
            }
            fseeko(in, (off_t)((size + 511) / 512 * 512), SEEK_CUR);
            continue;
        }
        /* extract */
        if (!tar_name_safe(full)) {
            fprintf(stderr, "pawnu: tar: refusing unsafe path: %s\n", full);
            status = 1;
            fseeko(in, (off_t)((size + 511) / 512 * 512), SEEK_CUR);
            continue;
        }
        if (!wanted) {
            fseeko(in, (off_t)((size + 511) / 512 * 512), SEEK_CUR);
            continue;
        }
        if (verbose)
            puts(full);
        if (type == '5') {
            make_parent_dirs(full);
            mkdir(full, 0777);
            chmod(full, mode_bits & 07777);
        } else if (type == '2') {
            make_parent_dirs(full);
            unlink(full);
            if (symlink(linkname, full) < 0) {
                err_msg(full);
                status = 1;
            }
        } else if (type == '1') {
            make_parent_dirs(full);
            unlink(full);
            if (link(linkname, full) < 0) {
                err_msg(full);
                status = 1;
            }
        } else if (type == '0' || type == '\0') {
            make_parent_dirs(full);
            FILE *out = fopen(full, "wb");
            if (!out) {
                err_msg(full);
                status = 1;
                fseeko(in, (off_t)((size + 511) / 512 * 512), SEEK_CUR);
                continue;
            }
            unsigned long long remaining = size;
            char buf[32768];
            while (remaining > 0) {
                size_t want = remaining > sizeof buf ? sizeof buf
                                                     : (size_t)remaining;
                size_t got = fread(buf, 1, want, in);
                if (got == 0)
                    break;
                fwrite(buf, 1, got, out);
                remaining -= got;
            }
            fclose(out);
            chmod(full, mode_bits & 07777);
            struct utimbuf times = {mtime, mtime};
            utime(full, &times);
            size_t pad = (512 - (size % 512)) % 512;
            if (pad)
                fseeko(in, (off_t)pad, SEEK_CUR);
            continue;
        } else {
            fprintf(stderr, "pawnu: tar: unsupported entry type '%c' "
                            "for %s\n", type, full);
            status = 1;
        }
        fseeko(in, (off_t)((size + 511) / 512 * 512), SEEK_CUR);
    }
    if (in != stdin)
        fclose(in);
    if (tmpname) {
        unlink(tmpname);
        free(tmpname);
    }
    free(ops.items);
    return status;
}

static int gzip_one(const char *path, bool decompress, bool keep,
                    bool to_stdout, bool force, int level, bool test_only,
                    bool list_only)
{
    bool use_stdin = !path || strcmp(path, "-") == 0;
    if (list_only && !use_stdin) {
        struct stat st;
        if (stat(path, &st) < 0) {
            err_msg(path);
            return 1;
        }
        /* ISIZE is the last 4 bytes, little-endian */
        FILE *f = fopen(path, "rb");
        unsigned char tail[4] = {0};
        if (f && st.st_size >= 4) {
            fseeko(f, -4, SEEK_END);
            if (fread(tail, 1, 4, f) != 4)
                memset(tail, 0, 4);
        }
        if (f)
            fclose(f);
        unsigned long long isize = tail[0] | (unsigned)tail[1] << 8 |
                                   (unsigned)tail[2] << 16 |
                                   (unsigned long long)tail[3] << 24;
        printf("compressed  uncompressed  ratio  name\n");
        printf("%10lld  %12llu  %5.1f%%  %s\n", (long long)st.st_size,
               isize,
               isize ? 100.0 * (1.0 - (double)st.st_size / (double)isize)
                     : 0.0,
               path);
        return 0;
    }
    char outname[PATH_MAX];
    outname[0] = '\0';
    if (!use_stdin && !to_stdout && !test_only) {
        if (decompress) {
            size_t n = strlen(path);
            if (n > 3 && strcmp(path + n - 3, ".gz") == 0) {
                snprintf(outname, sizeof outname, "%.*s", (int)n - 3, path);
            } else if (n > 2 && strcmp(path + n - 2, ".z") == 0) {
                snprintf(outname, sizeof outname, "%.*s", (int)n - 2, path);
            } else {
                fprintf(stderr, "pawnu: gzip: %s: unknown suffix, "
                                "ignored\n", path);
                return 1;
            }
        } else {
            snprintf(outname, sizeof outname, "%s.gz", path);
        }
        struct stat st;
        if (!force && stat(outname, &st) == 0) {
            fprintf(stderr, "pawnu: gzip: %s already exists; "
                            "use -f to overwrite\n", outname);
            return 1;
        }
    }
    struct stat in_st;
    bool have_stat = !use_stdin && stat(path, &in_st) == 0;
    int status = 0;
    if (decompress || test_only) {
        gzFile gz = use_stdin ? gzdopen(STDIN_FILENO, "rb")
                              : gzopen(path, "rb");
        if (!gz) {
            err_msg(use_stdin ? "standard input" : path);
            return 1;
        }
        FILE *out = stdout;
        if (!to_stdout && !test_only && outname[0]) {
            out = fopen(outname, "wb");
            if (!out) {
                err_msg(outname);
                gzclose(gz);
                return 1;
            }
        }
        char buf[32768];
        int got;
        while ((got = gzread(gz, buf, sizeof buf)) > 0) {
            if (!test_only && fwrite(buf, 1, (size_t)got, out) != (size_t)got)
                status = 1;
        }
        int errnum = 0;
        const char *msg = gzerror(gz, &errnum);
        if (errnum != Z_OK && errnum != Z_STREAM_END) {
            fprintf(stderr, "pawnu: gzip: %s: %s\n",
                    use_stdin ? "standard input" : path, msg);
            status = 1;
        }
        gzclose(gz);
        if (out != stdout)
            fclose(out);
    } else {
        FILE *in = use_stdin ? stdin : fopen(path, "rb");
        if (!in) {
            err_msg(path);
            return 1;
        }
        char mode_str[8];
        snprintf(mode_str, sizeof mode_str, "wb%d", level);
        gzFile gz = to_stdout || use_stdin
                        ? gzdopen(STDOUT_FILENO, mode_str)
                        : gzopen(outname, mode_str);
        if (!gz) {
            err_msg(outname[0] ? outname : "standard output");
            if (in != stdin)
                fclose(in);
            return 1;
        }
        char buf[32768];
        size_t got;
        while ((got = fread(buf, 1, sizeof buf, in)) > 0)
            gzwrite(gz, buf, (unsigned)got);
        if (ferror(in))
            status = 1;
        gzclose(gz);
        if (in != stdin)
            fclose(in);
    }
    if (status == 0 && !use_stdin && !to_stdout && !test_only &&
        outname[0]) {
        if (have_stat) {
            chmod(outname, in_st.st_mode & 07777);
            struct utimbuf times = {in_st.st_atime, in_st.st_mtime};
            utime(outname, &times);
        }
        if (!keep)
            unlink(path);
    }
    return status;
}

static int tool_gzip(int argc, char **argv)
{
    bool decompress = strcmp(g_tool, "gunzip") == 0;
    if (help_or_version(argc, argv, "[-d] [-c] [-k] [-f] [-t] [-l] [-1..-9] [FILE...]"))
        return 0;
    bool keep = false, to_stdout = false, force = false;
    bool test_only = false, list_only = false;
    int level = 6;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0)
            no_more = true;
        else if (!no_more && a[0] == '-' && a[1] && strcmp(a, "-") != 0) {
            for (const char *p = a + 1; *p; p++) {
                if (*p == 'd') decompress = true;
                else if (*p == 'k') keep = true;
                else if (*p == 'c') to_stdout = true;
                else if (*p == 'f') force = true;
                else if (*p == 't') test_only = true;
                else if (*p == 'l') list_only = true;
                else if (*p == 'v') { }
                else if (*p >= '1' && *p <= '9') level = *p - '0';
                else {
                    fprintf(stderr, "pawnu: gzip: unknown option: -%c\n",
                            *p);
                    free(ops.items);
                    return 2;
                }
            }
        } else
            ops.items[ops.n++] = a;
    }
    int status = 0;
    if (ops.n == 0) {
        status = gzip_one(NULL, decompress, keep, true, force, level,
                          test_only, list_only);
    } else {
        for (int i = 0; i < ops.n; i++)
            if (gzip_one(ops.items[i], decompress, keep, to_stdout, force,
                         level, test_only, list_only))
                status = 1;
    }
    free(ops.items);
    return status;
}

/* ---------------- process tools ---------------- */

struct proc_info {
    pid_t pid, ppid;
    uid_t uid;
    char state;
    char comm[256];
    char cmdline[512];
    long tty_nr;
    unsigned long long cpu_ticks;
    time_t start_time;
};

static bool read_proc(pid_t pid, struct proc_info *info)
{
    char path[64];
    snprintf(path, sizeof path, "/proc/%d/stat", (int)pid);
    FILE *f = fopen(path, "r");
    if (!f)
        return false;
    char *line = NULL;
    size_t cap = 0;
    ssize_t n = getline(&line, &cap, f);
    fclose(f);
    if (n < 0) {
        free(line);
        return false;
    }
    memset(info, 0, sizeof *info);
    info->pid = pid;
    char *open_paren = strchr(line, '(');
    char *close_paren = strrchr(line, ')');
    if (!open_paren || !close_paren) {
        free(line);
        return false;
    }
    size_t cl = (size_t)(close_paren - open_paren - 1);
    if (cl >= sizeof info->comm)
        cl = sizeof info->comm - 1;
    memcpy(info->comm, open_paren + 1, cl);
    info->comm[cl] = '\0';
    /* fields after comm: state ppid pgrp session tty_nr ... */
    char *rest = close_paren + 2;
    char state = '?';
    long ppid = 0, tty_nr = 0;
    unsigned long long utime = 0, stime = 0, starttime = 0;
    /* tokenise: 1 state 2 ppid 3 pgrp 4 session 5 tty 6 tpgid
       7 flags 8 minflt 9 cminflt 10 majflt 11 cmajflt 12 utime
       13 stime ... 20 starttime (relative to after comm) */
    char *save = NULL;
    int field = 0;
    for (char *tok = strtok_r(rest, " ", &save); tok;
         tok = strtok_r(NULL, " ", &save)) {
        field++;
        if (field == 1) state = tok[0];
        else if (field == 2) ppid = strtol(tok, NULL, 10);
        else if (field == 5) tty_nr = strtol(tok, NULL, 10);
        else if (field == 12) utime = strtoull(tok, NULL, 10);
        else if (field == 13) stime = strtoull(tok, NULL, 10);
        else if (field == 20) starttime = strtoull(tok, NULL, 10);
    }
    free(line);
    info->state = state;
    info->ppid = (pid_t)ppid;
    info->tty_nr = tty_nr;
    info->cpu_ticks = utime + stime;
    long ticks = sysconf(_SC_CLK_TCK);
    double up = 0;
    FILE *uf = fopen("/proc/uptime", "r");
    if (uf) {
        if (fscanf(uf, "%lf", &up) != 1)
            up = 0;
        fclose(uf);
    }
    info->start_time = time(NULL) -
        (time_t)(up - (double)starttime / (double)(ticks > 0 ? ticks : 100));
    struct stat st;
    snprintf(path, sizeof path, "/proc/%d", (int)pid);
    info->uid = stat(path, &st) == 0 ? st.st_uid : (uid_t)-1;
    snprintf(path, sizeof path, "/proc/%d/cmdline", (int)pid);
    f = fopen(path, "rb");
    info->cmdline[0] = '\0';
    if (f) {
        size_t got = fread(info->cmdline, 1, sizeof info->cmdline - 1, f);
        fclose(f);
        info->cmdline[got] = '\0';
        for (size_t k = 0; k < got; k++)
            if (info->cmdline[k] == '\0')
                info->cmdline[k] = ' ';
        size_t cl2 = strlen(info->cmdline);
        while (cl2 && info->cmdline[cl2 - 1] == ' ')
            info->cmdline[--cl2] = '\0';
    }
    if (!info->cmdline[0])
        snprintf(info->cmdline, sizeof info->cmdline, "[%s]", info->comm);
    return true;
}

static int proc_cmp(const void *a, const void *b)
{
    pid_t pa = ((const struct proc_info *)a)->pid;
    pid_t pb = ((const struct proc_info *)b)->pid;
    return pa < pb ? -1 : pa > pb ? 1 : 0;
}

static int tool_ps(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-e] [-a] [-f] [-u USER] [-p PID...]"))
        return 0;
    bool all = false, full = false;
    const char *only_user = NULL;
    pid_t only_pids[64];
    int n_only_pids = 0;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (a[0] == '-' && a[1]) {
            for (const char *p = a + 1; *p; p++) {
                if (*p == 'e' || *p == 'A' || *p == 'a')
                    all = true;
                else if (*p == 'f')
                    full = true;
                else if (*p == 'u') {
                    only_user = p[1] ? p + 1 :
                                (i + 1 < argc ? argv[++i] : NULL);
                    break;
                } else if (*p == 'p') {
                    const char *val = p[1] ? p + 1 :
                                      (i + 1 < argc ? argv[++i] : NULL);
                    if (val && n_only_pids < 64)
                        only_pids[n_only_pids++] =
                            (pid_t)strtol(val, NULL, 10);
                    break;
                } else if (*p == 'x' || *p == 'l') {
                    if (*p == 'x') all = true;
                } else {
                    fprintf(stderr, "pawnu: ps: unknown option: -%c\n", *p);
                    return 2;
                }
            }
        } else if (strcmp(a, "aux") == 0 || strcmp(a, "ax") == 0 ||
                   strcmp(a, "ef") == 0) {
            all = true;
            if (strchr(a, 'f'))
                full = true;
        } else {
            fprintf(stderr, "pawnu: ps: unknown option: %s\n", a);
            return 2;
        }
    }
    uid_t want_uid = (uid_t)-1;
    if (only_user) {
        struct passwd *pw = getpwnam(only_user);
        long v;
        if (pw)
            want_uid = pw->pw_uid;
        else if (parse_long_strict(only_user, &v))
            want_uid = (uid_t)v;
        else {
            fprintf(stderr, "pawnu: ps: unknown user: %s\n", only_user);
            return 2;
        }
    }
    DIR *d = opendir("/proc");
    if (!d) {
        err_plain("/proc unavailable on this system");
        return 1;
    }
    struct proc_info *procs = NULL;
    size_t nprocs = 0, cap = 0;
    struct dirent *e;
    while ((e = readdir(d)) != NULL) {
        if (!isdigit((unsigned char)e->d_name[0]))
            continue;
        pid_t pid = (pid_t)strtol(e->d_name, NULL, 10);
        struct proc_info info;
        if (!read_proc(pid, &info))
            continue;
        bool show;
        if (n_only_pids) {
            show = false;
            for (int k = 0; k < n_only_pids; k++)
                if (only_pids[k] == pid)
                    show = true;
        } else if (only_user) {
            show = info.uid == want_uid;
        } else if (all) {
            show = true;
        } else {
            show = info.uid == geteuid();
        }
        if (!show)
            continue;
        if (nprocs == cap) {
            cap = cap ? cap * 2 : 128;
            procs = xrealloc(procs, cap * sizeof *procs);
        }
        procs[nprocs++] = info;
    }
    closedir(d);
    qsort(procs, nprocs, sizeof *procs, proc_cmp);
    long ticks = sysconf(_SC_CLK_TCK);
    if (ticks < 1)
        ticks = 100;
    if (full)
        printf("%-10s %6s %6s %2s %8s %-9s %8s %s\n", "UID", "PID",
               "PPID", "C", "STIME", "TTY", "TIME", "CMD");
    else
        printf("%6s %-8s %8s %s\n", "PID", "TTY", "TIME", "CMD");
    for (size_t i = 0; i < nprocs; i++) {
        struct proc_info *p = &procs[i];
        char tty[32];
        if (p->tty_nr == 0) {
            strcpy(tty, "?");
        } else {
            int major = (int)((p->tty_nr >> 8) & 0xfff);
            int minor = (int)(p->tty_nr & 0xff);
            if (major == 136)
                snprintf(tty, sizeof tty, "pts/%d", minor);
            else if (major == 4)
                snprintf(tty, sizeof tty, "tty%d", minor);
            else
                snprintf(tty, sizeof tty, "tty%ld", p->tty_nr);
        }
        unsigned long long cpu_sec = p->cpu_ticks / (unsigned long long)ticks;
        char time_buf[32];
        snprintf(time_buf, sizeof time_buf, "%02llu:%02llu:%02llu",
                 cpu_sec / 3600, (cpu_sec / 60) % 60, cpu_sec % 60);
        if (full) {
            char ub[32], stime[16];
            struct tm tmv;
            localtime_r(&p->start_time, &tmv);
            if (time(NULL) - p->start_time > 86400)
                strftime(stime, sizeof stime, "%b%d", &tmv);
            else
                strftime(stime, sizeof stime, "%H:%M", &tmv);
            printf("%-10s %6d %6d %2d %8s %-9s %8s %s\n",
                   user_name(p->uid, ub, sizeof ub), (int)p->pid,
                   (int)p->ppid, 0, stime, tty, time_buf, p->cmdline);
        } else {
            printf("%6d %-8s %8s %s\n", (int)p->pid, tty, time_buf,
                   p->comm);
        }
    }
    free(procs);
    return 0;
}

struct sig_entry {
    const char *name;
    int num;
};

static const struct sig_entry SIGNALS[] = {
    {"HUP", SIGHUP}, {"INT", SIGINT}, {"QUIT", SIGQUIT},
    {"ILL", SIGILL}, {"TRAP", SIGTRAP}, {"ABRT", SIGABRT},
    {"BUS", SIGBUS}, {"FPE", SIGFPE}, {"KILL", SIGKILL},
    {"USR1", SIGUSR1}, {"SEGV", SIGSEGV}, {"USR2", SIGUSR2},
    {"PIPE", SIGPIPE}, {"ALRM", SIGALRM}, {"TERM", SIGTERM},
    {"STKFLT", SIGSTKFLT}, {"CHLD", SIGCHLD}, {"CONT", SIGCONT},
    {"STOP", SIGSTOP}, {"TSTP", SIGTSTP}, {"TTIN", SIGTTIN},
    {"TTOU", SIGTTOU}, {"URG", SIGURG}, {"XCPU", SIGXCPU},
    {"XFSZ", SIGXFSZ}, {"VTALRM", SIGVTALRM}, {"PROF", SIGPROF},
    {"WINCH", SIGWINCH}, {"IO", SIGIO}, {"PWR", SIGPWR},
    {"SYS", SIGSYS},
};

static int parse_signal(const char *s)
{
    if (!s || !*s)
        return -1;
    long v;
    if (parse_long_strict(s, &v))
        return (int)v;
    if (strncmp(s, "SIG", 3) == 0)
        s += 3;
    for (size_t i = 0; i < sizeof SIGNALS / sizeof SIGNALS[0]; i++)
        if (strcasecmp(s, SIGNALS[i].name) == 0)
            return SIGNALS[i].num;
    return -1;
}

static int tool_kill(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-s SIGNAL] [-SIGNAL] [-l] PID..."))
        return 0;
    int sig = SIGTERM;
    bool list = false;
    struct operands ops;
    ops.items = xmalloc(sizeof(char *) * (size_t)(argc + 1));
    ops.n = 0;
    bool no_more = false;
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (!no_more && strcmp(a, "--") == 0) {
            no_more = true;
        } else if (!no_more && strcmp(a, "-l") == 0) {
            list = true;
        } else if (!no_more && strcmp(a, "-s") == 0 && i + 1 < argc) {
            sig = parse_signal(argv[++i]);
            if (sig < 0) {
                fprintf(stderr, "pawnu: kill: unknown signal: %s\n",
                        argv[i]);
                free(ops.items);
                return 2;
            }
        } else if (!no_more && a[0] == '-' && a[1] &&
                   (isdigit((unsigned char)a[1]) ||
                    isalpha((unsigned char)a[1])) &&
                   parse_signal(a + 1) >= 0 && ops.n == 0 &&
                   strcmp(a, "-1") != 0) {
            sig = parse_signal(a + 1);
        } else {
            ops.items[ops.n++] = a;
        }
    }
    if (list) {
        if (ops.n == 0) {
            for (size_t i = 0; i < sizeof SIGNALS / sizeof SIGNALS[0]; i++)
                printf("%2d) SIG%-8s%s", SIGNALS[i].num, SIGNALS[i].name,
                       (i + 1) % 4 == 0 ? "\n" : " ");
            putchar('\n');
            free(ops.items);
            return 0;
        }
        int status = 0;
        for (int i = 0; i < ops.n; i++) {
            long v;
            if (!parse_long_strict(ops.items[i], &v)) {
                status = 1;
                continue;
            }
            int s = v > 128 ? (int)v - 128 : (int)v;
            const char *name = NULL;
            for (size_t k = 0; k < sizeof SIGNALS / sizeof SIGNALS[0]; k++)
                if (SIGNALS[k].num == s)
                    name = SIGNALS[k].name;
            if (name)
                printf("%s\n", name);
            else {
                printf("%d\n", s);
                status = 1;
            }
        }
        free(ops.items);
        return status;
    }
    if (ops.n == 0) {
        free(ops.items);
        return usage_error("[-s SIGNAL] [-SIGNAL] [-l] PID...");
    }
    int status = 0;
    for (int i = 0; i < ops.n; i++) {
        long v;
        if (!parse_long_strict(ops.items[i], &v)) {
            fprintf(stderr, "pawnu: kill: invalid pid: %s\n", ops.items[i]);
            status = 1;
            continue;
        }
        if (kill((pid_t)v, sig) < 0) {
            err_msg(ops.items[i]);
            status = 1;
        }
    }
    free(ops.items);
    return status;
}

static int tool_jobs(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-l] [-p]"))
        return 0;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "-l") != 0 && strcmp(argv[i], "-p") != 0 &&
            strcmp(argv[i], "-r") != 0 && strcmp(argv[i], "-s") != 0)
            return usage_error("[-l] [-p]");
    }
    /* A standalone process cannot see its parent shell's job table;
       the real jobs command is the Paw Shell builtin. Print nothing,
       like a shell with no jobs. */
    return 0;
}

static int tool_nice(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-n ADJUSTMENT] [COMMAND...]"))
        return 0;
    long adj = 10;
    int i = 1;
    bool have_adj = false;
    while (i < argc) {
        const char *a = argv[i];
        if (strcmp(a, "-n") == 0 && i + 1 < argc) {
            if (!parse_long_strict(argv[i + 1], &adj))
                return usage_error("[-n ADJUSTMENT] [COMMAND...]");
            have_adj = true;
            i += 2;
        } else if (strncmp(a, "-n", 2) == 0 && a[2]) {
            if (!parse_long_strict(a + 2, &adj))
                return usage_error("[-n ADJUSTMENT] [COMMAND...]");
            have_adj = true;
            i++;
        } else if (a[0] == '-' && isdigit((unsigned char)a[1])) {
            adj = strtol(a + 1, NULL, 10);
            have_adj = true;
            i++;
        } else if (strcmp(a, "--") == 0) {
            i++;
            break;
        } else {
            break;
        }
    }
    if (i >= argc) {
        if (have_adj)
            return usage_error("[-n ADJUSTMENT] [COMMAND...]");
        errno = 0;
        int cur = getpriority(PRIO_PROCESS, 0);
        if (cur == -1 && errno) {
            err_msg("getpriority");
            return 1;
        }
        printf("%d\n", cur);
        return 0;
    }
    errno = 0;
    int cur = getpriority(PRIO_PROCESS, 0);
    if (setpriority(PRIO_PROCESS, 0, cur + (int)adj) < 0)
        fprintf(stderr, "pawnu: nice: setpriority: %s\n", strerror(errno));
    execvp(argv[i], argv + i);
    err_msg(argv[i]);
    return errno == ENOENT ? 127 : 126;
}

static int tool_nohup(int argc, char **argv)
{
    if (help_or_version(argc, argv, "COMMAND..."))
        return 0;
    if (argc < 2)
        return usage_error("COMMAND...");
    signal(SIGHUP, SIG_IGN);
    if (isatty(STDIN_FILENO)) {
        int fd = open("/dev/null", O_RDONLY);
        if (fd >= 0) {
            dup2(fd, STDIN_FILENO);
            close(fd);
        }
    }
    if (isatty(STDOUT_FILENO)) {
        int fd = open("nohup.out", O_WRONLY | O_CREAT | O_APPEND, 0600);
        if (fd < 0) {
            const char *home = getenv("HOME");
            char path[PATH_MAX];
            snprintf(path, sizeof path, "%s/nohup.out",
                     home ? home : ".");
            fd = open(path, O_WRONLY | O_CREAT | O_APPEND, 0600);
            if (fd >= 0)
                fprintf(stderr, "nohup: ignoring input and appending "
                                "output to '%s'\n", path);
        } else {
            fprintf(stderr, "nohup: ignoring input and appending output "
                            "to 'nohup.out'\n");
        }
        if (fd >= 0) {
            dup2(fd, STDOUT_FILENO);
            if (isatty(STDERR_FILENO))
                dup2(fd, STDERR_FILENO);
            close(fd);
        }
    }
    execvp(argv[1], argv + 1);
    err_msg(argv[1]);
    return errno == ENOENT ? 127 : 126;
}

static int tool_timeout(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-s SIGNAL] [-k DURATION] DURATION COMMAND..."))
        return 0;
    int sig = SIGTERM;
    double kill_after = -1;
    int i = 1;
    while (i < argc) {
        const char *a = argv[i];
        if (strcmp(a, "-s") == 0 && i + 1 < argc) {
            sig = parse_signal(argv[i + 1]);
            if (sig < 0) {
                fprintf(stderr, "pawnu: timeout: unknown signal: %s\n",
                        argv[i + 1]);
                return 2;
            }
            i += 2;
        } else if (strcmp(a, "-k") == 0 && i + 1 < argc) {
            if (!parse_duration(argv[i + 1], &kill_after))
                return usage_error("[-s SIGNAL] [-k DURATION] DURATION COMMAND...");
            i += 2;
        } else if (strcmp(a, "--") == 0) {
            i++;
            break;
        } else {
            break;
        }
    }
    if (i + 1 >= argc)
        return usage_error("[-s SIGNAL] [-k DURATION] DURATION COMMAND...");
    double duration;
    if (!parse_duration(argv[i], &duration)) {
        fprintf(stderr, "pawnu: timeout: invalid duration: %s\n", argv[i]);
        return 2;
    }
    i++;
    pid_t pid = fork();
    if (pid < 0) {
        err_msg("fork");
        return 1;
    }
    if (pid == 0) {
        execvp(argv[i], argv + i);
        fprintf(stderr, "pawnu: timeout: %s: %s\n", argv[i],
                strerror(errno));
        _exit(errno == ENOENT ? 127 : 126);
    }
    struct timespec deadline;
    clock_gettime(CLOCK_MONOTONIC, &deadline);
    deadline.tv_sec += (time_t)duration;
    deadline.tv_nsec += (long)((duration - (double)(time_t)duration) * 1e9);
    if (deadline.tv_nsec >= 1000000000L) {
        deadline.tv_sec++;
        deadline.tv_nsec -= 1000000000L;
    }
    bool timed_out = false, killed = false;
    int status = 0;
    for (;;) {
        pid_t done = waitpid(pid, &status, WNOHANG);
        if (done == pid)
            break;
        struct timespec now;
        clock_gettime(CLOCK_MONOTONIC, &now);
        double remain = (double)(deadline.tv_sec - now.tv_sec) +
                        (double)(deadline.tv_nsec - now.tv_nsec) / 1e9;
        if (remain <= 0 && !timed_out) {
            timed_out = true;
            kill(pid, sig);
            if (kill_after >= 0) {
                deadline = now;
                deadline.tv_sec += (time_t)kill_after;
                deadline.tv_nsec +=
                    (long)((kill_after - (double)(time_t)kill_after) * 1e9);
                if (deadline.tv_nsec >= 1000000000L) {
                    deadline.tv_sec++;
                    deadline.tv_nsec -= 1000000000L;
                }
            } else {
                /* wait for the child to die from the signal */
                while (waitpid(pid, &status, 0) < 0 && errno == EINTR)
                    ;
                break;
            }
        } else if (remain <= 0 && timed_out && !killed) {
            killed = true;
            kill(pid, SIGKILL);
            while (waitpid(pid, &status, 0) < 0 && errno == EINTR)
                ;
            break;
        }
        struct timespec pause_ts = {0, 10000000}; /* 10 ms */
        nanosleep(&pause_ts, NULL);
    }
    if (timed_out)
        return sig == SIGKILL ? 137 : 124;
    if (WIFEXITED(status))
        return WEXITSTATUS(status);
    if (WIFSIGNALED(status))
        return 128 + WTERMSIG(status);
    return 1;
}

static volatile sig_atomic_t watch_stop = 0;

static void watch_on_signal(int sig)
{
    (void)sig;
    watch_stop = 1;
}

static int tool_watch(int argc, char **argv)
{
    if (help_or_version(argc, argv, "[-n SECONDS] [-t] [-d] COMMAND..."))
        return 0;
    double interval = 2.0;
    bool no_title = false;
    int i = 1;
    while (i < argc) {
        const char *a = argv[i];
        if (strcmp(a, "-n") == 0 && i + 1 < argc) {
            interval = strtod(argv[i + 1], NULL);
            i += 2;
        } else if (strncmp(a, "-n", 2) == 0 && a[2]) {
            interval = strtod(a + 2, NULL);
            i++;
        } else if (strcmp(a, "-t") == 0) {
            no_title = true;
            i++;
        } else if (strcmp(a, "-d") == 0 || strcmp(a, "-b") == 0 ||
                   strcmp(a, "-e") == 0 || strcmp(a, "-g") == 0) {
            i++; /* accepted, highlighting not implemented */
        } else if (strcmp(a, "--") == 0) {
            i++;
            break;
        } else {
            break;
        }
    }
    if (i >= argc || interval <= 0)
        return usage_error("[-n SECONDS] [-t] [-d] COMMAND...");
    /* Join the command for sh -c, like watch does. */
    size_t cap = 256, len = 0;
    char *cmd = xmalloc(cap);
    cmd[0] = '\0';
    for (int k = i; k < argc; k++) {
        size_t need = strlen(argv[k]) + 2;
        if (len + need > cap) {
            while (len + need > cap)
                cap *= 2;
            cmd = xrealloc(cmd, cap);
        }
        if (k > i)
            cmd[len++] = ' ';
        strcpy(cmd + len, argv[k]);
        len += strlen(argv[k]);
    }
    signal(SIGINT, watch_on_signal);
    signal(SIGTERM, watch_on_signal);
    int status = 0;
    while (!watch_stop) {
        fputs("\033[H\033[2J", stdout);
        if (!no_title) {
            char host[256] = "";
            gethostname(host, sizeof host);
            time_t now = time(NULL);
            struct tm tmv;
            localtime_r(&now, &tmv);
            char tb[64];
            strftime(tb, sizeof tb, "%a %b %e %H:%M:%S %Y", &tmv);
            printf("Every %.1fs: %s  %s: %s\n\n", interval, cmd, host, tb);
        }
        fflush(stdout);
        pid_t pid = fork();
        if (pid == 0) {
            execlp("sh", "sh", "-c", cmd, (char *)NULL);
            _exit(127);
        }
        int st = 0;
        while (waitpid(pid, &st, 0) < 0 && errno == EINTR && !watch_stop)
            ;
        if (WIFEXITED(st))
            status = WEXITSTATUS(st);
        fflush(stdout);
        double slept = 0;
        while (slept < interval && !watch_stop) {
            struct timespec ts = {0, 50000000};
            nanosleep(&ts, NULL);
            slept += 0.05;
        }
    }
    free(cmd);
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
    {"basename", tool_basename}, {"dirname", tool_dirname},
    {"realpath", tool_realpath}, {"readlink", tool_readlink},
    {"ln", tool_ln},       {"chmod", tool_chmod},
    {"chown", tool_chown}, {"stat", tool_stat},
    {"file", tool_file},   {"du", tool_du},
    {"df", tool_df},       {"free", tool_free},
    {"uname", tool_uname}, {"hostname", tool_hostname},
    {"whoami", tool_whoami}, {"id", tool_id},
    {"env", tool_env},     {"printenv", tool_printenv},
    {"date", tool_date},   {"sleep", tool_sleep},
    {"seq", tool_seq},     {"yes", tool_yes},
    {"true", tool_true},   {"false", tool_false},
    {"test", tool_test},   {"[", tool_test},
    {"printf", tool_printf}, {"tee", tool_tee},
    {"xargs", tool_xargs}, {"diff", tool_diff},
    {"cmp", tool_cmp},     {"comm", tool_comm},
    {"join", tool_join},   {"paste", tool_paste},
    {"expand", tool_expand}, {"unexpand", tool_unexpand},
    {"fold", tool_fold},   {"fmt", tool_fmt},
    {"nl", tool_nl},       {"od", tool_od},
    {"hexdump", tool_hexdump}, {"md5sum", tool_md5sum},
    {"sha256sum", tool_sha256sum}, {"base64", tool_base64},
    {"tar", tool_tar},     {"gzip", tool_gzip},
    {"gunzip", tool_gzip}, {"ps", tool_ps},
    {"kill", tool_kill},   {"jobs", tool_jobs},
    {"nice", tool_nice},   {"nohup", tool_nohup},
    {"timeout", tool_timeout}, {"watch", tool_watch},
    {"clear", tool_clear}, {"reset", tool_reset},
    {"tput", tool_tput},   {"stty", tool_stty},
    {"tty", tool_tty},     {"groups", tool_groups},
    {"users", tool_users}, {"logname", tool_logname},
    {"arch", tool_arch},   {"nproc", tool_nproc},
    {"uptime", tool_uptime},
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
