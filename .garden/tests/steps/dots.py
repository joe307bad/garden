"""Robot keywords for the dots of a ticket's line on Track. No pointer is moved and no key pressed, as somebody may be
working here: Xcode's debugger presses the app's own controls as AppKit or UIKit would, and reads what they say."""
import json, os, signal, subprocess, time

from robot.api.deco import keyword, library

HERE = os.path.dirname(os.path.abspath(__file__))
NEW = 'id %s = (id)[(Class)objc_getClass("NSMutableArray") array]; '
FIND = (NEW % 'theQueue' + NEW % 'theFound' + '(void)[theQueue addObject:%s]; '
        'while ((unsigned long)[theQueue count]) { id v = (id)[theQueue objectAtIndex:0]; (void)[theQueue removeObjectAtIndex:0]; if (%s) (void)[theFound addObject:v]; (void)[theQueue addObjectsFromArray:(id)[v subviews]]; } ')
MAC = '(id)[(id)[(id)[(id)[(Class)objc_getClass("NSApplication") sharedApplication] windows] objectAtIndex:0] contentView]'
PHONE = '(id)[(id)[(id)[(Class)objc_getClass("UIApplication") sharedApplication] windows] firstObject]'
SAYS = '(bool)[v isKindOfClass:(Class)objc_getClass("%s")] && (bool)[(id)[v accessibilityLabel] hasPrefix:@"%s"]'
# AppKit wakes the app after a click; the debugger has to do that itself.
WAKE = ('(void)[(id)[(Class)objc_getClass("NSApplication") sharedApplication] postEvent:(id)[(Class)objc_getClass("NSEvent") otherEventWithType:(unsigned long)15 '
        'location:(struct Two){0,0} modifierFlags:(unsigned long)0 timestamp:(double)0 windowNumber:(long)0 context:(id)0 subtype:(short)0 data1:(long)0 data2:(long)0] atStart:(bool)0]; ')
LABELS = NEW % 'w' + 'for (unsigned long i = 0; i < (unsigned long)[theFound count]; i++) { id s = (id)[(id)[theFound objectAtIndex:i] accessibilityLabel]; if (s) (void)[w addObject:s]; } '
JOINED = '(id)[w componentsJoinedByString:@"|"]'


@library(scope='SUITE')
class dots:
    def __init__(self):
        self.p = None

    def _answer(self):
        line = self.p.stdout.readline()
        if not line:
            raise AssertionError('the debugger ended: ' + self.p.stderr.read()[-800:])
        said = json.loads(line)
        if 'wrong' in said:
            raise AssertionError(said['wrong'])
        return said['said']

    def _tell(self, code, answer='(id)@"done"'):
        self.p.stdin.write(json.dumps({'code': code, 'answer': answer}) + '\n')
        self.p.stdin.flush()
        said = self._answer()
        time.sleep(1)  # the app acts on it, and what moves comes to rest
        return said

    @keyword
    def reach_into_app(self, pid):
        """Puts the debugger in an app. Getting in takes long; asking doesn't."""
        self.leave_app()
        self.p = subprocess.Popen(['xcrun', 'python3', os.path.join(HERE, 'inside.py'), str(pid)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self._answer()

    @keyword
    def leave_app(self):
        if self.p:
            self.p.stdin.close()
            try:
                self.p.wait(15)
            except subprocess.TimeoutExpired:
                self.p.kill()
            self.p = None

    @keyword
    def close_mac_app(self, pid):
        """Python takes an app that the debugger was in for ended while it still runs, and wouldn't end it."""
        self.leave_app()
        try:
            os.kill(int(pid), signal.SIGKILL)
        except ProcessLookupError:
            pass

    @keyword
    def mac_dots(self, gate):
        """What VoiceOver says for a gate's dot, on each line from the top."""
        return self._tell(FIND % (MAC, SAYS % ('NSButton', gate)) + LABELS, JOINED).split('|')

    @keyword
    def click_mac_dot(self, gate, line):
        """The dot of a gate, on a line counted from 0."""
        self._tell(FIND % (MAC, SAYS % ('NSButton', gate)) + '(void)[(id)[theFound objectAtIndex:%d] performClick:(id)0]; ' % int(line) + WAKE)

    @keyword
    def click_mac_tool(self, label):
        """A button of the toolbar. Its view is the system's own, so the toolbar is asked for it, not the window's content.
        It is sent what a click sends: AppKit can't play a click on a toolbar from a debugger."""
        names = self._tell(NEW % 'w' + 'id all = (id)[(id)[(id)[' + MAC + ' window] toolbar] items]; '
                           'for (unsigned long i = 0; i < (unsigned long)[all count]; i++) (void)[w addObject:(id)[(id)[all objectAtIndex:i] label]]; ', JOINED).split('|')
        if label not in names:
            raise AssertionError('the toolbar has no %s, only %s' % (label, names))
        self._tell('id one = (id)[(id)[(id)[(id)[' + MAC + ' window] toolbar] items] objectAtIndex:%d]; id v = (id)[one view]; if (!v) v = one; '
                   '(void)[(id)[v target] performSelector:(SEL)[v action] withObject:v]; ' % names.index(label) + WAKE)

    @keyword
    def show_on_mac(self, text):
        """Scrolls the page until the line with this text is at the top, or as near to it as the page goes."""
        says = '(bool)[v isKindOfClass:(Class)objc_getClass("NSTextField")] && (bool)[(id)[v stringValue] hasPrefix:@"%s"]' % text
        self._tell(FIND % (MAC, says) + 'id it = (id)[theFound firstObject]; id of = (id)[(id)[it enclosingScrollView] documentView]; '
                   'struct Two at = (struct Two)[it convertPoint:(struct Two){0, 0} toView:of]; (void)[of scrollPoint:(struct Two){0, at.y - 30}]; ' + WAKE, '(id)[it stringValue]')

    @keyword
    def iphone_buttons(self, ticket):
        """What VoiceOver says for each button of a ticket's line: the line itself, and dots of their own."""
        return self._tell(FIND % (PHONE, SAYS % ('UIButton', ticket)) + LABELS, JOINED).split('|')

    @keyword
    def tap_iphone_line(self, ticket, from_the_end):
        """Taps a ticket's line this many points before its end, in the middle of its height: whatever UIKit finds under
        a finger there is pressed. Gives what VoiceOver says for that."""
        code = (FIND % (PHONE, SAYS % ('UIButton', ticket)) + 'id theLine = (id)[theFound objectAtIndex:0]; id theWindow = ' + PHONE + '; '
                'struct Four r = (struct Four)[theLine bounds]; struct Two at = {r.width - %f, r.height / 2}; at = (struct Two)[theLine convertPoint:at toView:theWindow]; '
                'id theHit = (id)[theWindow hitTest:at withEvent:(id)0]; '
                'while (theHit && !(bool)[theHit isKindOfClass:(Class)objc_getClass("UIControl")]) theHit = (id)[theHit superview]; '
                '(void)[theHit sendActionsForControlEvents:(unsigned long)64]; ') % float(from_the_end)
        return self._tell(code, '(id)[theHit accessibilityLabel]')
