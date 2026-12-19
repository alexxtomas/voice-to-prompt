// Keep the macOS app as the microphone and Accessibility permission owner.
// Use the pinned environment for Python and for the engine child.
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#ifdef BUNDLED
#include <CoreFoundation/CoreFoundation.h>
#include <limits.h>
#endif

int main(int argc, char **argv) {
    // Neither process may write bytecode into a signed bundle.
    setenv("PYTHONDONTWRITEBYTECODE", "1", 1);
#ifdef BUNDLED
    char path[PATH_MAX];
    CFURLRef resources = CFBundleCopyResourcesDirectoryURL(CFBundleGetMainBundle());
    if (!resources || !CFURLGetFileSystemRepresentation(resources, true, (UInt8 *)path, sizeof(path))) {
        fprintf(stderr, "Cannot locate the Voice to Prompt resources.\n");
        return 1;
    }
    CFRelease(resources);
#else
    const char *path = PROJECT;
#endif
    if (chdir(path) != 0) {
        perror("Cannot open the Voice to Prompt project");
        return 1;
    }
    void *library = dlopen(PYTHON_LIBRARY, RTLD_NOW | RTLD_GLOBAL);
    if (!library) {
        fprintf(stderr, "%s\n", dlerror());
        return 1;
    }
    int (*python_main)(int, char **) = dlsym(library, "Py_BytesMain");
    if (!python_main) {
        fprintf(stderr, "%s\n", dlerror());
        return 1;
    }
    int check = argc == 2 && strcmp(argv[1], "--check-focus") == 0;
    char *args[] = {PYTHON, "-m", "voice_to_prompt", check ? argv[1] : NULL, NULL};
    return python_main(3 + check, args);
}
