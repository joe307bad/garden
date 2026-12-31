// How much of a thread's stack Garden's iPhone app uses, for tests. Loaded into the app on a simulator, it marks
// the free stack before each job beside a page and each press, and looks afterwards how far down the marks are
// gone. An iPhone gives a thread beside the page 544 KB and the main one 1 MB; past that the app ends at once.
// Lines go to tmp/stack.txt in the app's own folder: `beside|main KIND BYTES`.
#import <UIKit/UIKit.h>
#import <objc/runtime.h>
#import <pthread.h>

static const unsigned long MARK = 0xa5c35a3ca5c35a3cUL;
static const size_t FAR = 3 << 20; // a simulator's main thread has 8 MB
static IMP worked, pressed;

static unsigned long *low(size_t *top) {
    pthread_t me = pthread_self();
    size_t end = (size_t)pthread_get_stackaddr_np(me), size = pthread_get_stacksize_np(me), here = (size_t)__builtin_frame_address(0);
    size_t from = end - size;
    if (here - from > FAR) from = here - FAR;
    *top = end;
    return (unsigned long *)((from + 15) & ~15UL);
}
__attribute__((noinline)) static void mark(void) {
    size_t top; volatile unsigned long *p = low(&top), *end = (unsigned long *)((size_t)__builtin_frame_address(0) - 1024);
    while (p < end) *p++ = MARK;
}
__attribute__((noinline)) static size_t used(void) {
    size_t top; volatile unsigned long *p = low(&top);
    while (*p == MARK) p++;
    return top - (size_t)p;
}
static void say(const char *where, id what, size_t bytes) {
    id m = [what isKindOfClass:NSArray.class] ? [what firstObject] : what;
    unsigned long kind = [m isKindOfClass:NSNumber.class] ? [m unsignedLongLongValue] >> 32 : 0;
    FILE *f = fopen([NSTemporaryDirectory() stringByAppendingPathComponent:@"stack.txt"].fileSystemRepresentation, "a");
    if (f) { fprintf(f, "%s %lu %zu\n", where, kind, bytes); fclose(f); }
}
static void beside(id me, SEL name, id job) { mark(); ((void (*)(id, SEL, id))worked)(me, name, job); say("beside", job, used()); }
static void press(id me, SEL name, id control) { mark(); ((void (*)(id, SEL, id))pressed)(me, name, control); say("main", control, used()); }

static IMP instead(SEL name, IMP with) {
    unsigned n = 0; IMP was = NULL; Class *all = objc_copyClassList(&n);
    for (unsigned i = 0; i < n && !was; i++) {
        unsigned k = 0; Method *own = class_copyMethodList(all[i], &k);
        for (unsigned j = 0; j < k; j++) if (method_getName(own[j]) == name) was = method_setImplementation(own[j], with);
        free(own);
    }
    free(all);
    return was;
}
__attribute__((constructor)) static void begin(void) {
    [NSNotificationCenter.defaultCenter addObserverForName:UIApplicationDidFinishLaunchingNotification object:nil queue:nil usingBlock:^(NSNotification *n) {
        worked = instead(sel_registerName("plasmaBeside:"), (IMP)beside);
        pressed = instead(sel_registerName("plasmaPress:"), (IMP)press);
        say(worked && pressed ? "watches" : "misses", nil, 0);
    }];
}
