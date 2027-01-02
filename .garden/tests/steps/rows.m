// Goes into the iPhone app in a simulator and says where everything on its screen is, presses at a point as a finger
// would, and slides a line to the side. It takes an order from the file `ask` in $ROWS_FOLDER, and leaves `answer-N`.
#import <UIKit/UIKit.h>

static UIWindow *window(void) {
  for (UIScene *s in UIApplication.sharedApplication.connectedScenes)
    if ([s isKindOfClass:UIWindowScene.class]) for (UIWindow *w in ((UIWindowScene *)s).windows) if (!w.hidden && w.rootViewController) return w;
  return nil;
}
static void each(UIView *v, void (^f)(UIView *)) {
  if (v.hidden || v.alpha < 0.05) return;
  f(v);
  for (UIView *s in v.subviews) each(s, f);
}
static UIButton *called(NSString *name) {
  __block UIButton *found = nil;
  each(window(), ^(UIView *v) {
    if (!found && [v isKindOfClass:UIButton.class] && [v.accessibilityLabel hasPrefix:name]) found = (UIButton *)v;
  });
  return found;
}
static UIScrollView *line(UIView *v) {
  while (v && ![v isKindOfClass:UIScrollView.class]) v = v.superview;
  return (UIScrollView *)v;
}
static NSString *tree(void) {
  NSMutableArray *out = NSMutableArray.array;
  each(window(), ^(UIView *v) {
    CGRect r = [v convertRect:v.bounds toView:nil];
    NSString *kind = nil, *text = @"", *more = @"";
    if ([v isKindOfClass:UILabel.class]) {
      UILabel *l = (UILabel *)v;
      CGFloat whole = [l.text boundingRectWithSize:CGSizeMake(r.size.width, 1e5) options:NSStringDrawingUsesLineFragmentOrigin attributes:@{NSFontAttributeName : l.font} context:nil].size.height;
      kind = @"text"; text = l.text ?: @"";
      more = [NSString stringWithFormat:@"%ld %@", lround(r.size.height / l.font.lineHeight), whole > r.size.height + 2 ? @"cut" : @"whole"];
    } else if ([v isKindOfClass:UIButton.class]) { kind = @"button"; text = v.accessibilityLabel ?: @"";
    } else if ([v isKindOfClass:UIImageView.class]) {
      // What a dot is filled with, as one with a cross or a square one, is the dot itself and no picture beside it.
      UIView *in = v.superview;
      if (!(in.layer.cornerRadius > 0 && in.bounds.size.width < 16)) kind = @"image";
    } else if (v.layer.cornerRadius > 0 && fabs(r.size.width - 2 * v.layer.cornerRadius) < 0.5 && r.size.width < 16) { kind = @"dot"; }
    if (kind) [out addObject:[NSString stringWithFormat:@"%@\t%@\t%.2f %.2f %.2f %.2f\t%@", kind, [text stringByReplacingOccurrencesOfString:@"\n" withString:@" "], r.origin.x, r.origin.y, r.size.width, r.size.height, more]];
  });
  return [out componentsJoinedByString:@"\n"];
}
static NSString *does(NSString *order) {
  NSArray<NSString *> *p = [order componentsSeparatedByString:@"\t"];
  if ([p[0] isEqual:@"tree"]) return tree();
  if ([p[0] isEqual:@"tree-width"]) return [NSString stringWithFormat:@"%.1f", window().bounds.size.width];
  if ([p[0] isEqual:@"press"]) {
    UIView *v = [window() hitTest:CGPointMake(p[1].doubleValue, p[2].doubleValue) withEvent:nil];
    while (v && ![v isKindOfClass:UIControl.class]) v = v.superview;
    if (!v) return @"nothing";
    NSString *said = v.accessibilityLabel ?: @"";
    [(UIControl *)v sendActionsForControlEvents:UIControlEventTouchUpInside];
    return said;
  }
  if ([p[0] isEqual:@"scroll"]) {
    // The page itself: what is tall enough to be it, and can move up.
    __block UIScrollView *page = nil;
    each(window(), ^(UIView *v) { if ([v isKindOfClass:UIScrollView.class] && v.bounds.size.height > 400 && !page) page = (UIScrollView *)v; });
    CGFloat end = page.contentSize.height + page.adjustedContentInset.bottom - page.bounds.size.height, top = -page.adjustedContentInset.top;
    page.contentOffset = CGPointMake(page.contentOffset.x, MAX(top, MIN(top + p[1].doubleValue, end)));
    return [NSString stringWithFormat:@"%.0f", page.contentOffset.y - top];
  }
  UIButton *b = called(p[1]);
  UIScrollView *s = line(b);
  if (!b || !s) return @"no such button";
  if ([p[0] isEqual:@"slide"]) s.contentOffset = CGPointMake(MIN(p[2].doubleValue, s.contentSize.width - s.bounds.size.width), 0);
  CGRect r = [b convertRect:b.bounds toView:s];
  return [NSString stringWithFormat:@"%.2f %.2f %.2f %.2f %.2f", s.contentOffset.x, s.contentSize.width, s.bounds.size.width, r.origin.x - s.contentOffset.x, r.size.width];
}
__attribute__((constructor)) static void begin(void) {
  NSString *folder = @(getenv("ROWS_FOLDER") ?: "");
  if (!folder.length) return;
  __block int n = 0;
  dispatch_async(dispatch_get_main_queue(), ^{
    [NSTimer scheduledTimerWithTimeInterval:0.05 repeats:YES block:^(NSTimer *t) {
      NSString *at = [folder stringByAppendingPathComponent:@"ask"];
      NSString *order = [NSString stringWithContentsOfFile:at encoding:NSUTF8StringEncoding error:nil];
      if (!order || !window()) return;
      [NSFileManager.defaultManager removeItemAtPath:at error:nil];
      [does(order) writeToFile:[folder stringByAppendingPathComponent:[NSString stringWithFormat:@"answer-%d", ++n]] atomically:YES encoding:NSUTF8StringEncoding error:nil];
    }];
  });
}
