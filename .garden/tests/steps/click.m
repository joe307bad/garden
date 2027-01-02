// Clicks one of the main views in a Mac window's toolbar, for tests. Loaded into the copy of the app that
// tests open, it waits for SIGUSR1, then puts a click on view $CLICK_VIEW, counted from 0, in the app's own
// queue. AppKit hears a real click, while the pointer and the screen stay as they are for whoever works here.
// With $GIVE it gives the window what is on the clipboard called $PLASMA_CLIPBOARD instead: `drop` as if it was dragged
// there and let go, `paste` as the menu's Paste does.
#import <AppKit/AppKit.h>

static NSSegmentedControl *switchIn(NSView *v, NSView *page) {
    if (v == page) return nil; // a page can have segmented controls of its own
    if ([v isKindOfClass:NSSegmentedControl.class]) return (NSSegmentedControl *)v;
    for (NSView *s in v.subviews) { NSSegmentedControl *c = switchIn(s, page); if (c) return c; }
    return nil;
}

// What AppKit tells a window about something dragged over it, as far as it is asked here.
@interface Dragged : NSObject
@property NSPasteboard *draggingPasteboard;
@end
@implementation Dragged
@end

static void give(const char *how) {
    if (!strcmp(how, "paste")) {
        fprintf(stderr, "give: paste %d\n", [NSApp sendAction:@selector(paste:) to:nil from:NSApp.mainMenu ?: NSApp]);
        return;
    }
    Dragged *d = [Dragged new];
    d.draggingPasteboard = [NSPasteboard pasteboardWithName:@(getenv("PLASMA_CLIPBOARD") ?: "")];
    for (NSWindow *w in NSApp.windows) {
        if (!w.toolbar) continue;
        id<NSDraggingInfo> it = (id<NSDraggingInfo>)d;
        // A window hands these on to its delegate.
        id<NSDraggingDestination> to = (id<NSDraggingDestination>)([w respondsToSelector:@selector(performDragOperation:)] ? (id)w : (id)w.delegate);
        BOOL takes = [to respondsToSelector:@selector(draggingEntered:)] && [to draggingEntered:it] != NSDragOperationNone;
        fprintf(stderr, "give: drop %d\n", takes && [to performDragOperation:it]);
        return;
    }
}

static void click(void) {
    if (getenv("GIVE")) { give(getenv("GIVE")); return; }
    int place = atoi(getenv("CLICK_VIEW") ?: "0");
    for (NSWindow *w in NSApp.windows) {
        NSSegmentedControl *c = w.toolbar ? switchIn(w.contentView.superview, w.contentView) : nil;
        if (place >= c.segmentCount) continue;
        NSPoint at = [c convertPoint:NSMakePoint(NSWidth(c.bounds) * (place + 0.5) / c.segmentCount, NSMidY(c.bounds)) toView:nil];
        for (NSEventType t = NSEventTypeLeftMouseDown; t <= NSEventTypeLeftMouseUp; t++)
            [NSApp postEvent:[NSEvent mouseEventWithType:t location:at modifierFlags:0 timestamp:NSProcessInfo.processInfo.systemUptime
                                             windowNumber:w.windowNumber context:nil eventNumber:0 clickCount:1 pressure:t == NSEventTypeLeftMouseDown] atStart:NO];
        fprintf(stderr, "click: view %d of %ld\n", place, (long)c.segmentCount);
        return;
    }
    fprintf(stderr, "click: no such view\n");
}

__attribute__((constructor)) static void begin(void) {
    static dispatch_source_t told;
    signal(SIGUSR1, SIG_IGN);
    told = dispatch_source_create(DISPATCH_SOURCE_TYPE_SIGNAL, SIGUSR1, 0, dispatch_get_main_queue());
    dispatch_source_set_event_handler(told, ^{ click(); });
    dispatch_resume(told);
}
