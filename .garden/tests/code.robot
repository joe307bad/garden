*** Settings ***
Documentation     What can be seen in Garden's code, without an app or a window.
Resource          steps/garden.resource

*** Test Cases ***
A sidebar has three levels, and the main views are tabs on an iPhone
    [Documentation]    The unit tests of every screen, which draw it for a Mac and for an iPhone.
    [Tags]    case:garden/apps/levels    case:garden/apps/tabs
    ${out}=    In The Checkout    blood    test    garden/app
    Should Contain    ${out}    failed=0

No Swift, Objective-C or C is involved
    [Tags]    case:garden/apps/only-blood
    ${out}=    In The Checkout    find    garden    -name    *.swift    -o    -name    *.m    -o    -name    *.mm    -o    -name    *.c    -o    -name    *.h
    Should Be Empty    ${out}
