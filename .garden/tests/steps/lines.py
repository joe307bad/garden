"""Robot keywords for what can be done with a ticket from its line on Track: a Mac's menu for the right button, and an
iPhone's line that slides to the left. No pointer is moved and no key pressed, as somebody may be working here: Xcode's
debugger tells the app's own controls what AppKit or UIKit would, and reads what they then are."""
import json, os, signal, sqlite3, subprocess, sys, time

from robot.api.deco import keyword, library
from robot.libraries.BuiltIn import BuiltIn

HERE = os.path.dirname(os.path.abspath(__file__))
LIST = 'id %s = (id)[(Class)objc_getClass("NSMutableArray") array]; '
FOUND = '/* found */ '
FIND = (LIST % 'theQueue' + LIST % 'theFound' + 'for (unsigned long i = 0; i < (unsigned long)[%s count]; i++) { id w = (id)[%s objectAtIndex:i]; if (%s) (void)[theQueue addObject:%s]; } '
        'while ((unsigned long)[theQueue count]) { id v = (id)[theQueue objectAtIndex:0]; (void)[theQueue removeObjectAtIndex:0]; if (%s) (void)[theFound addObject:v]; (void)[theQueue addObjectsFromArray:(id)[v subviews]]; } ' + FOUND)
MAC = '(id)[(id)[(Class)objc_getClass("NSApplication") sharedApplication] windows]'
PHONE = '(id)[(id)[(Class)objc_getClass("UIApplication") sharedApplication] windows]'
# AppKit wakes the app after somebody chose from a menu or clicked; the debugger has to do that itself.
WAKE = ('(void)[(id)[(Class)objc_getClass("NSApplication") sharedApplication] postEvent:(id)[(Class)objc_getClass("NSEvent") otherEventWithType:(unsigned long)15 '
        'location:(struct Two){0,0} modifierFlags:(unsigned long)0 timestamp:(double)0 windowNumber:(long)0 context:(id)0 subtype:(short)0 data1:(long)0 data2:(long)0] atStart:(bool)0]; ')
DONE = '(id)@"done"'


def find(phone, which):
    """Code that puts the views `which` is true for in theFound, from every window: a tooltip can be the first."""
    windows = PHONE if phone else MAC
    return FIND % (windows, windows, 'true' if phone else '(id)[w contentView]', 'w' if phone else '(id)[w contentView]', which)


def is_a(kind):
    return '(bool)[v isKindOfClass:(Class)objc_getClass("%s")]' % kind


def called(name):
    return '(bool)[(id)[v accessibilityLabel] hasPrefix:@"%s"]' % name


def merged(db, name):
    c = sqlite3.connect(db, timeout=5)
    try:
        r = c.execute("select json_extract(ticket, '$.merged') from tickets where json_extract(ticket, '$.name') = ?", (name,)).fetchone()
        return bool(r and r[0])
    finally:
        c.close()


def end(pid):
    """Ends an app that the debugger was in. Python takes such an app for ended while it still runs, and wouldn't."""
    try:
        os.kill(int(pid), signal.SIGKILL)
    except ProcessLookupError:
        pass


class Inside:
    """One app with the debugger in it. Getting in takes long; asking doesn't."""

    def __init__(self, pid, phone):
        self.phone = phone
        self.p = subprocess.Popen(['xcrun', 'python3', os.path.join(HERE, 'inside.py'), str(pid)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self._answer()

    def _answer(self):
        line = self.p.stdout.readline()
        if not line:
            raise AssertionError('the debugger ended: ' + self.p.stderr.read()[-800:])
        r = json.loads(line)
        if 'wrong' in r:
            raise AssertionError(r['wrong'])
        return r['said']

    def tell(self, code, answer=DONE):
        """Runs code in the app. What it looks for with `find` can take a moment to be there."""
        look = code[:code.index(FOUND) + len(FOUND)] if FOUND in code else ''
        said = self._ask(code, answer, look)
        time.sleep(1)  # the app acts on it, and what moves comes to rest
        return said

    def _ask(self, code, answer, look):
        self.p.stdin.write(json.dumps({'code': code, 'answer': answer, 'look': look}) + '\n')
        self.p.stdin.flush()
        return self._answer()

    def leave(self):
        self.p.stdin.close()
        try:
            self.p.wait(15)
        except subprocess.TimeoutExpired:
            self.p.kill()

    # --- a Mac's line, by its title

    def title(self, ticket):
        return find(False, '(id)[v menu] && %s && (bool)[(id)[v title] isEqual:@"%s"]' % (is_a('NSButton'), ticket)) + 'id theLine = (id)[theFound objectAtIndex:0]; '

    def menu(self, ticket):
        code = self.title(ticket) + LIST % 'w' + ('id theItem = (id)[(id)[theLine menu] itemAtIndex:0]; (void)[w addObject:(id)[theItem title]]; '
                                                 '(void)[w addObject:((long)[theItem state] ? @"on" : @"off")]; if ((long)[(id)[theLine menu] numberOfItems] != 1) (void)[w addObject:@"and more"]; ')
        return self.tell(code, '(id)[w componentsJoinedByString:@" "]')

    def choose(self, ticket):
        self.tell(self.title(ticket) + '(void)[(id)[theLine menu] performActionForItemAtIndex:(long)0]; ' + WAKE)

    def voice(self, ticket):
        self.tell(self.title(ticket) + 'id theAct = (id)[(id)[theLine accessibilityCustomActions] objectAtIndex:0]; (void)[(id)[theAct target] performSelector:(SEL)[theAct selector]]; ' + WAKE)

    # --- an iPhone's line, by the start of what VoiceOver says for it

    def line(self, ticket):
        return find(True, is_a('UIButton') + ' && (id)[v accessibilityCustomActions] && ' + called(ticket)) + (
            'id theLine = (id)[theFound objectAtIndex:0]; id theRow = (id)[theLine superview]; id theSlide = (id)[theRow superview]; id theAct = (id)[(id)[theRow arrangedSubviews] objectAtIndex:1]; '
            'double theMost = ((struct Two)[theSlide contentSize]).x - ((struct Four)[theSlide bounds]).width; ')

    def drag(self, ticket, share):
        self.tell(self.line(ticket) + '(void)[(id)[theSlide delegate] scrollViewWillBeginDragging:theSlide]; (void)[theSlide setContentOffset:(struct Two){theMost * %s, 0}]; '
                  '(void)[(id)[theSlide delegate] scrollViewDidEndDragging:theSlide willDecelerate:(bool)0]; ' % float(share))

    def aside(self, ticket):
        return self.tell(self.line(ticket) + 'double theAt = ((struct Two)[theSlide contentOffset]).x; ', '(id)(theAt == 0 ? @"closed" : theAt >= theMost - 1 && theMost >= 44 ? @"open" : @"part way")')

    def tap(self, ticket, what):
        self.tell(self.line(ticket) + '(void)[%s sendActionsForControlEvents:(unsigned long)64]; ' % what)

    def press(self, title):
        """A word of Track's line of filters, which VoiceOver calls `Tickets: TITLE, on` or `off`."""
        if self.phone:
            self.tell(find(True, is_a('UIButton') + ' && ' + called('Tickets: %s,' % title)) + '(void)[(id)[theFound objectAtIndex:0] sendActionsForControlEvents:(unsigned long)64]; ')
        else:
            self.tell(find(False, is_a('NSButton') + ' && ' + called('Tickets: %s,' % title)) + '(void)[(id)[theFound objectAtIndex:0] performClick:(id)0]; ' + WAKE)


@library(scope='SUITE')
class lines:
    def __init__(self):
        self.app = None

    @keyword
    def look_into_mac_app(self, pid):
        self.stop_looking()
        self.app = Inside(pid, False)

    @keyword
    def look_into_iphone_app(self, pid):
        self.stop_looking()
        self.app = Inside(pid, True)

    @keyword
    def stop_looking(self):
        if self.app:
            self.app.leave()
            self.app = None

    @keyword
    def end_mac_app(self, pid):
        self.stop_looking()
        end(pid)

    @keyword
    def iphone_database(self):
        return os.path.join(BuiltIn().get_library_instance('screen').home, 'Library', 'Application Support', 'garden.db')

    @keyword
    def the_menu_should_be(self, ticket, expected):
        BuiltIn().should_be_equal(self.app.menu(ticket), expected)

    @keyword
    def choose_from_the_menu(self, ticket):
        self.app.choose(ticket)

    @keyword
    def voiceover_chooses(self, ticket):
        self.app.voice(ticket)

    @keyword
    def drag_to_the_left(self, ticket, share):
        """A finger lets the line go at this share of the way."""
        self.app.drag(ticket, share)

    @keyword
    def the_line_should_be(self, ticket, expected):
        BuiltIn().should_be_equal(self.app.aside(ticket), expected)

    @keyword
    def tap_the_line(self, ticket):
        self.app.tap(ticket, 'theLine')

    @keyword
    def press_what_it_uncovered(self, ticket):
        self.app.tap(ticket, 'theAct')

    @keyword
    def press(self, title):
        self.app.press(title)

    @keyword
    def the_ticket_should_be_marked(self, db, ticket, wanted=True):
        for _ in range(20):
            if merged(db, ticket) == wanted:
                return
            time.sleep(0.25)
        raise AssertionError('%s is%s marked as merged' % (ticket, ' not' if wanted else ''))

    @keyword
    def the_ticket_should_not_be_marked(self, db, ticket):
        self.the_ticket_should_be_marked(db, ticket, False)


if __name__ == '__main__':
    # lines.py mac|iphone PID TICKET: does what is in its line's menu, or uncovered beside it. For devices.sh.
    kind, pid, ticket = sys.argv[1:]
    app = Inside(pid, kind == 'iphone')
    try:
        if kind == 'mac':
            app.choose(ticket)
        else:
            app.drag(ticket, 1)
            app.tap(ticket, 'theAct')
        print(repr(time.time()))
    finally:
        app.leave()
