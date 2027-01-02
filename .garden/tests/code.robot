*** Settings ***
Documentation     What can be seen in Garden's code, without an app or a window.
Resource          steps/garden.resource
Library           steps/teamwork.py

*** Test Cases ***
A sidebar has three levels, and the main views are tabs on an iPhone
    [Documentation]    The unit tests of every screen, which draw it for a Mac and for an iPhone.
    [Tags]    case:garden/apps/levels    case:garden/apps/tabs
    ${out}=    In The Checkout    blood    test    garden/app
    Should Contain    ${out}    failed=0

The dot of a gate about the pull request opens it, however the gate stands
    [Documentation]    A unit test of Track: gates that passed, failed or weren't checked yet, an application's own and a
    ...                ticket's own, with and without a pull request.
    [Tags]    case:garden/apps/pull-request    AC-3    AC-4    AC-5    AC-6    AC-7
    ${out}=    In The Checkout    blood    test    garden/app
    Should Contain    ${out}    failed=0
    Should Contain    ${out}    refused=0

Every part's unit tests link and pass, also those of the iPhone app
    [Documentation]    One needed UIKit, which a Mac can't link, and was refused without a word.
    [Tags]    case:garden/tests/unit    AC-1
    ${said}=    Check    unit.sh
    Picture Of    Every part's unit tests link and pass    tests-unit    What was checked    ${said}

No Swift, Objective-C or C is involved
    [Tags]    case:garden/apps/only-blood
    ${out}=    In The Checkout    find    garden    -name    *.swift    -o    -name    *.m    -o    -name    *.mm    -o    -name    *.c    -o    -name    *.h
    Should Be Empty    ${out}

A full run has every test once, and none of those of 2026-12-30 is gone
    [Documentation]    Robot itself says which tests there are; tools/test.py says which it runs.
    [Tags]    case:garden/tests/side-by-side    AC-1
    ${said}=    In The Checkout    python3    ${STEPS}/lanes.py    plan
    Picture Of    A full run has every test once    tests-plan    What was checked    ${said}

A group that didn't finish or is missing counts as failed
    [Tags]    case:garden/tests/side-by-side    AC-3
    ${said}=    In The Checkout    python3    ${STEPS}/lanes.py    missing
    Picture Of    A group that didn't finish or is missing counts as failed    tests-missing    What was checked    ${said}

Tests that run at the same time have their own ports, folders and containers
    [Tags]    case:garden/tests/side-by-side    AC-4
    ${said}=    In The Checkout    python3    ${STEPS}/lanes.py    ports
    Picture Of    Tests that run at the same time have their own ports, folders and containers    tests-ports    What was checked    ${said}

How long a full run took before and takes now is written down
    [Tags]    case:garden/tests/side-by-side    AC-5
    ${said}=    Get File    ${ROOT}/.garden/tests/README.md
    Should Contain    ${said}    34 minutes
    Should Contain    ${said}    How long a full run takes
    Should Match Regexp    ${said}    side by side \\| \\d+ \\| \\d+ minutes

Only what the tests that are left need is built and started
    [Documentation]    With what start_run leaves for a ticket. Nothing is built or started here: it says what would be.
    [Tags]    case:garden/tests/only-left    AC-6
    ${said}=    In The Checkout    python3    ${STEPS}/lanes.py    left
    Picture Of    Only what the tests that are left need is built and started    tests-left    What was checked    ${said}

A run's screenshots become one comment, a part for each test
    [Documentation]    The comment as it would be sent. A run with a failure, or without a picture, is refused.
    [Tags]    case:garden/tests/pictures    AC-7
    ${said}=    In The Checkout    python3    ${STEPS}/lanes.py    pictures
    Picture Of    A run's screenshots become one comment    tests-pictures    What was checked    ${said}
