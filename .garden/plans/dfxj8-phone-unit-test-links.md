# The iPhone app's unit test links again

The test about how a job crosses between threads was refused: linking it for the Mac asked for UIKit. It was so at #47 already, and at #45 its result came from the cache. What it tests needs no UIKit, so `How` is in garden/team now, and its test with it.

Nobody noticed, as the other commands only look at the core and the app. So .garden/tests/steps/unit.sh runs the unit tests of every part, and a refused one fails.
