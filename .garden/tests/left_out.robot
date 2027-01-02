*** Settings ***
Documentation     What Garden does, and what people see, when an agent leaves a step out: the findings of
...               .garden/plans/asq74-agent-memory-audit.md, each tried with the real `garden mcp` in an empty project.
...               They say how it is, not how it should be. When Garden gets better at one, change its test and the report.
Resource          steps/garden.resource
Library           steps/teamwork.py
Suite Setup       Build Garden

*** Test Cases ***
Results that no run wrote turn a gate green
    [Tags]    case:garden/left-out/green    AC-2    AC-3    AC-5
    Shown    hand-written

Results without a turn count for whatever is checked out
    [Tags]    case:garden/left-out/green    AC-2    AC-3    AC-5
    Shown    no-turn

Results of changed files count for the commit without them
    [Tags]    case:garden/left-out/green    AC-2    AC-3    AC-5
    Shown    uncommitted

A newer commit is noticed only when somebody asks for the gates
    [Tags]    case:garden/left-out/green    AC-2    AC-3
    Shown    no-check

Any address counts as the screenshots in the pull request
    [Tags]    case:garden/left-out/green    AC-2    AC-3    AC-5
    Shown    any-link

An old comment with screenshots counts for newer pictures
    [Tags]    case:garden/left-out/green    AC-2    AC-3    AC-5
    Shown    old-pictures

A criterion without a test keeps no gate closed
    [Tags]    case:garden/left-out/green    AC-2    AC-3
    Shown    untested-criterion

A failing test that is deleted is forgotten
    [Tags]    case:garden/left-out/green    AC-2    AC-3
    Shown    deleted-test

A criterion that is taken out leaves no trace on the ticket
    [Tags]    case:garden/left-out/green    AC-2    AC-3
    Shown    criteria-gone

A number is believed, and stays when there is a newer commit
    [Tags]    case:garden/left-out/green    AC-2    AC-3    AC-5
    Shown    any-number

A pull request that is not there is believed
    [Tags]    case:garden/left-out/green    AC-2    AC-3    AC-5
    Shown    wrong-pr

A run that nobody hands in shows nowhere
    [Tags]    case:garden/left-out/lost    AC-2    AC-3
    Shown    no-run

A turn that is kept passes on after ten minutes
    [Tags]    case:garden/left-out/lost    AC-2    AC-3
    Shown    no-end-run

Two applications are tested at once on one machine
    [Tags]    case:garden/left-out/lost    AC-2    AC-3
    Shown    two-apps

Robot without the listener runs unseen
    [Tags]    case:garden/left-out/lost    AC-2    AC-3
    Shown    listener-left-out

Robot with the listener runs nothing once the turn has ended
    [Tags]    case:garden/left-out/lost    AC-2    AC-3
    Shown    turn-gone

Work that nobody announced shows only once tests run
    [Tags]    case:garden/left-out/hidden    AC-2    AC-3
    Shown    no-start-work

A step that is done stays in progress without end_work
    [Tags]    case:garden/left-out/hidden    AC-2    AC-3
    Shown    no-end-work

An agent that starts on a step is not told who is there
    [Tags]    case:garden/left-out/hidden    AC-2    AC-3
    Shown    two-agents

A merged ticket stays in the list until a person marks it
    [Tags]    case:garden/left-out/hidden    AC-2    AC-3
    Shown    no-merge-mark

A plan written while no Garden runs is found by the next call
    [Tags]    case:garden/left-out/hidden    AC-2    AC-3
    Shown    plan-file

The report says of each step what Garden does, where in the code, who can tell and what to do
    [Tags]    case:garden/left-out/report    AC-1    AC-2    AC-4    AC-6
    ${out}=    In The Checkout    python3    ${STEPS}/report.py
    Should Contain    ${out}    report: ok
    Picture Of    ${TEST NAME}    left-out-report    The steps, the most harmful first    ${out}

*** Keywords ***
Shown
    [Documentation]    Runs a scene, and makes a picture of what agents and people were shown.
    [Arguments]    ${scene}
    ${said}=    Check    skipped.sh    ${scene}
    Picture Of    ${TEST NAME}    left-out-${scene}    What was shown    ${said}
