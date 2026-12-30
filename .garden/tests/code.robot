*** Settings ***
Documentation     What can be seen in Garden's code, without an app or a window.
Resource          steps/garden.resource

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

No Swift, Objective-C or C is involved
    [Tags]    case:garden/apps/only-blood
    ${out}=    In The Checkout    find    garden    -name    *.swift    -o    -name    *.m    -o    -name    *.mm    -o    -name    *.c    -o    -name    *.h
    Should Be Empty    ${out}
