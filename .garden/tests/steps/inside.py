"""Stays in an app with Xcode's debugger, whose module only Xcode's own Python has: steps/lines.py starts this.
usage: xcrun python3 inside.py PID   (a line of JSON in, {"code", "answer", "look"}; a line of JSON out)"""
import json, subprocess, sys, time

sys.path.insert(0, subprocess.run(['xcrun', 'lldb', '-P'], check=True, capture_output=True, text=True).stdout.strip())
import lldb  # noqa: E402

every = lldb.SBDebugger.Create()
every.SetAsync(True)
wrong = lldb.SBError()
app = every.CreateTarget('').AttachToProcessWithID(every.GetListener(), int(sys.argv[1]), wrong)


def until(state):
    """The state changes as its events are read."""
    event, end = lldb.SBEvent(), time.time() + 30
    while app.GetState() != state:
        if time.time() > end:
            raise SystemExit('the app is ' + lldb.SBDebugger.StateAsCString(app.GetState()))
        every.GetListener().WaitForEvent(1, event)


def go():
    app.Continue()
    until(lldb.eStateRunning)


def ask(code, answer, look=''):
    """With `look`, first waits for what that code finds to be there. Both happen while the app stands still once."""
    for left in range(9, -1, -1):
        r = once(code, answer, look)
        if r is not None:
            return r
        time.sleep(0.5)
    return {'wrong': 'the app shows no such control: ' + look[-260:]}


def once(code, answer, look):
    # Only while the app waits for something to do: in the middle of drawing, half of its controls are gone.
    for _ in range(60):
        app.Stop()
        until(lldb.eStateStopped)
        if 'mach_msg' in (app.GetThreadAtIndex(0).GetFrameAtIndex(0).GetFunctionName() or ''):
            break
        go()
        time.sleep(0.25)
    else:
        return {'wrong': 'the app never came to rest'}
    how = lldb.SBExpressionOptions()
    how.SetLanguage(lldb.eLanguageTypeObjC_plus_plus)
    how.SetPrefix('struct Two { double x, y; }; struct Four { double x, y, width, height; };')
    how.SetTimeoutInMicroSeconds(20000000)
    # A signal left from stopping the app would interrupt what is asked; this harmless call takes it instead.
    for _ in range(5):
        if not app.GetThreadAtIndex(0).GetFrameAtIndex(0).EvaluateExpression('(int)usleep(100000)', how).GetError().Fail():
            break
    frame = app.GetThreadAtIndex(0).GetFrameAtIndex(0)
    if look:
        v = frame.EvaluateExpression(look + '(id)((unsigned long)[theFound count] ? @"there" : @"missing")', how)
        if v.GetObjectDescription() == 'missing':
            go()
            return None
    v = app.GetThreadAtIndex(0).GetFrameAtIndex(0).EvaluateExpression(code + answer, how)
    said, bad = v.GetObjectDescription(), v.GetError()
    go()
    return {'said': said} if said and not bad.Fail() else {'wrong': ' '.join(l[:300] for l in str(bad).splitlines() if 'error' in l) or 'no answer'}


if wrong.Fail():
    raise SystemExit('the debugger can\'t reach the app: %s' % wrong)
until(lldb.eStateStopped)
go()
print(json.dumps({'said': 'ready'}), flush=True)
for line in sys.stdin:
    print(json.dumps(ask(**json.loads(line))), flush=True)
app.Detach()
