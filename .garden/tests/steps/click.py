"""For lldb: clicks a link of the Mac app's window the way AppKit does, stops where macOS would hand its address to
a browser, says which address that is, and ends the app there. Nobody's browser comes to the front for a test.
usage: lldb --batch -p PID -o 'command script import click.py' -o 'click ADDRESS'"""
import lldb

FIND = '''@import AppKit; NSMutableArray *all = [NSMutableArray arrayWithObject:[(NSWindow *)[[NSApp windows] firstObject] contentView]];
NSTextView *hit = nil; NSUInteger at = 0; id to = nil;
for (NSUInteger i = 0; i < [all count]; i++) { NSView *v = (NSView *)all[i]; [all addObjectsFromArray:[v subviews]]; if (![v isKindOfClass:[NSTextView class]]) continue;
  NSTextStorage *s = [(NSTextView *)v textStorage];
  for (NSUInteger c = 0; c < [s length]; c++) { id l = [s attribute:@"NSLink" atIndex:c effectiveRange:NULL]; if (l && [[NSString stringWithFormat:@"%%@", l] isEqualToString:@"%s"]) { hit = (NSTextView *)v; at = c; to = l; } } }
if (hit) [hit clickedOnLink:to atIndex:at]; (BOOL)(hit != nil)'''


def click(debugger, address, result, _):
    target = debugger.GetSelectedTarget()
    process = target.GetProcess()
    target.BreakpointCreateByRegex('NSWorkspace.* openURL')
    how = lldb.SBExpressionOptions()
    how.SetLanguage(lldb.eLanguageTypeObjC_plus_plus)
    how.SetIgnoreBreakpoints(False)
    how.SetUnwindOnError(False)
    thread = process.GetSelectedThread()
    said = thread.GetFrameAtIndex(0).EvaluateExpression(FIND % address.strip(), how)
    where = thread.GetFrameAtIndex(0)
    if 'openURL' in (where.GetFunctionName() or ''):
        plain = lldb.SBExpressionOptions()
        plain.SetLanguage(lldb.eLanguageTypeObjC_plus_plus)
        url = where.EvaluateExpression('(id)$x2', plain).GetObjectDescription()
        result.AppendMessage(f'handed to macOS: {url}')
    else:
        result.AppendMessage(f'nothing was opened: {said.GetValue()} {said.GetError()}')
    process.Kill()


def __lldb_init_module(debugger, _):
    debugger.HandleCommand(f'command script add -o -f {__name__}.click click')
