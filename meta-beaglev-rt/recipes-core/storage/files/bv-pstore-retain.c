// SPDX-License-Identifier: MIT
#define _GNU_SOURCE

#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <ftw.h>
#include <linux/openat2.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/statvfs.h>
#include <sys/syscall.h>
#include <unistd.h>

enum { FILE_LIMIT = 64, BYTE_LIMIT = 16 * 1024 * 1024 };
enum { FILE_RESERVE = 16, BYTE_RESERVE = 4 * 1024 * 1024 };

struct record {
    char *path;
    struct stat stat;
};

static struct record *records;
static size_t length, capacity;
static uintmax_t total;

static int collect_record(const char *path, const struct stat *st, int type, struct FTW *walk)
{
    (void)walk;
    if (type == FTW_DNR || type == FTW_NS) {
        errno = EACCES;
        return -1;
    }
    if (type != FTW_F || !S_ISREG(st->st_mode))
        return 0;
    if (length == capacity) {
        size_t next = capacity ? capacity * 2 : FILE_LIMIT;
        struct record *allocated = realloc(records, next * sizeof(*records));
        if (!allocated)
            return -1;
        records = allocated;
        capacity = next;
    }
    char *relative = strdup(path + sizeof("./") - 1);
    if (!relative)
        return -1;
    records[length++] = (struct record){relative, *st};
    total += (uintmax_t)st->st_size;
    return 0;
}

static int older_first(const void *left, const void *right)
{
    const struct record *a = left, *b = right;
    if (a->stat.st_mtim.tv_sec != b->stat.st_mtim.tv_sec)
        return a->stat.st_mtim.tv_sec < b->stat.st_mtim.tv_sec ? -1 : 1;
    if (a->stat.st_mtim.tv_nsec != b->stat.st_mtim.tv_nsec)
        return a->stat.st_mtim.tv_nsec < b->stat.st_mtim.tv_nsec ? -1 : 1;
    return strcmp(a->path, b->path);
}

static int remove_record(int archive, const struct record *record)
{
    int directory = dup(archive);
    if (directory < 0)
        return -1;
    char *name = record->path;
    for (char *slash; (slash = strchr(name, '/')) != NULL; name = slash + 1) {
        *slash = '\0';
        int child = openat(directory, name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
        *slash = '/';
        int saved = errno;
        close(directory);
        if (child < 0) {
            errno = saved;
            return errno == ENOENT ? 0 : -1;
        }
        directory = child;
    }
    struct stat st;
    int result = fstatat(directory, name, &st, AT_SYMLINK_NOFOLLOW);
    if (result == 0) {
        if (!S_ISREG(st.st_mode) || st.st_dev != record->stat.st_dev || st.st_ino != record->stat.st_ino) {
            errno = EAGAIN;
            result = -1;
        } else {
            result = unlinkat(directory, name, 0);
        }
    }
    int saved = errno;
    close(directory);
    errno = saved;
    return result < 0 && errno != ENOENT ? -1 : 0;
}

static int pending_records(const char *path)
{
    DIR *source = opendir(path);
    if (!source)
        return errno == ENOENT ? 0 : -1;
    int result = 0;
    for (;;) {
        errno = 0;
        struct dirent *entry = readdir(source);
        if (!entry) {
            result = errno ? -1 : 0;
            break;
        }
        struct stat st;
        if (fstatat(dirfd(source), entry->d_name, &st, AT_SYMLINK_NOFOLLOW) < 0) {
            if (errno == ENOENT)
                continue;
            result = -1;
            break;
        }
        if (S_ISREG(st.st_mode)) {
            result = 1;
            break;
        }
    }
    int saved = errno;
    closedir(source);
    errno = saved;
    return result;
}

static int remove_empty_dirs(int fd, dev_t device)
{
    DIR *directory = fdopendir(fd);
    if (!directory) {
        int error = errno;
        close(fd);
        errno = error;
        return -1;
    }
    int result = -1;
    for (;;) {
        errno = 0;
        struct dirent *entry = readdir(directory);
        if (!entry) {
            result = errno ? -1 : 0;
            break;
        }
        const char *name = entry->d_name;
        if (!strcmp(name, ".") || !strcmp(name, ".."))
            continue;
        struct stat st;
        if (fstatat(fd, name, &st, AT_SYMLINK_NOFOLLOW) < 0) {
            if (errno == ENOENT)
                continue;
            break;
        }
        if (!S_ISDIR(st.st_mode) || st.st_dev != device)
            continue;
        const struct open_how how = {
            .flags = O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC,
            .resolve = RESOLVE_NO_XDEV | RESOLVE_BENEATH,
        };
        int child = syscall(SYS_openat2, fd, name, &how, sizeof(how));
        if (child < 0) {
            if (errno == ENOENT || errno == ENOTDIR || errno == ELOOP || errno == EXDEV)
                continue;
            break;
        }
        struct stat opened;
        if (fstat(child, &opened) < 0 || opened.st_dev != st.st_dev || opened.st_ino != st.st_ino) {
            close(child);
            errno = EAGAIN;
            break;
        }
        if (remove_empty_dirs(child, device) < 0)
            break;
        if (unlinkat(fd, name, AT_REMOVEDIR) < 0 &&
            errno != ENOTEMPTY && errno != EEXIST && errno != ENOENT && errno != ENOTDIR && errno != EBUSY)
            break;
    }
    int saved = errno;
    closedir(directory);
    errno = saved;
    return result;
}

static int prune_archive(int archive, int prepare)
{
    if (fchdir(archive) < 0 || nftw(".", collect_record, 16, FTW_PHYS | FTW_MOUNT) != 0)
        return -1;
    if (length > 1)
        qsort(records, length, sizeof(*records), older_first);

    const size_t files = prepare ? FILE_LIMIT - FILE_RESERVE : FILE_LIMIT;
    const uintmax_t bytes = prepare ? BYTE_LIMIT - BYTE_RESERVE : BYTE_LIMIT;
    for (size_t i = 0; i < length; i++) {
        int low_space = 0;
        if (prepare) {
            struct statvfs space;
            if (fstatvfs(archive, &space) < 0)
                return -1;
            if (space.f_frsize)
                low_space = space.f_bavail < (BYTE_RESERVE - 1) / space.f_frsize + 1;
        }
        if (!low_space && length - i <= files && total <= bytes)
            break;
        if (remove_record(archive, &records[i]) < 0)
            return -1;
        total -= (uintmax_t)records[i].stat.st_size;
    }
    struct stat st;
    if (fstat(archive, &st) < 0)
        return -1;
    int fd = dup(archive);
    return fd < 0 ? -1 : remove_empty_dirs(fd, st.st_dev);
}

int main(int argc, char **argv)
{
    int prepare = argc == 4 && strcmp(argv[1], "--prepare") == 0;
    if (argc != 2 && !prepare) {
        fputs("Usage: bv-pstore-retain [--prepare SOURCE] ARCHIVE\n", stderr);
        return 2;
    }
    if (prepare) {
        int pending = pending_records(argv[2]);
        if (pending < 0) {
            perror(argv[2]);
            return 1;
        }
        if (!pending)
            return 0;
    }
    const char *path = argv[argc - 1];
    int archive = open(path, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (archive < 0) {
        perror(path);
        return 1;
    }
    int result = prune_archive(archive, prepare);
    if (result < 0)
        perror(path);
    for (size_t i = 0; i < length; i++)
        free(records[i].path);
    free(records);
    close(archive);
    return result < 0;
}
