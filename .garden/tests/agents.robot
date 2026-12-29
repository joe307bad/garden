*** Settings ***
Documentation     Garden as an agent meets it: the real `garden mcp`, in an empty project with a database of its own.
...               Each test is tagged case:garden/SCENARIO/CASE for the use case in .garden/garden.toml it proves.
Resource          steps/garden.resource
Suite Setup       Build Garden

*** Test Cases ***
An agent plans an application and a ticket, and people see it
    [Tags]    case:garden/agents/plan
    Check    check.sh    plan

A plan edited as a file, or in Garden, is the same in both
    [Tags]    case:garden/agents/files
    Check    check.sh    files

A bad call is explained, and changes nothing
    [Tags]    case:garden/agents/refuse
    Check    check.sh    refuse

Several agents work at once without losing anything
    [Tags]    case:garden/agents/together
    Check    check.sh    together

Agents write while others read, and nobody is turned away
    [Tags]    case:garden/agents/busy
    Check    check.sh    busy

While tests run, everybody sees which step they are at
    [Tags]    case:garden/agents/live
    Check    check.sh    live

The Mac app replaces itself with a newer release, and with nothing else
    [Tags]    case:garden/agents/update
    Check    check.sh    update

A window is recorded while the screen is locked
    [Tags]    case:garden/agents/locked
    Check    check.sh    locked

Each run keeps the listener of the Garden that started it, whichever other versions are open
    [Documentation]    Two versions start a run each, and a third writes the old file. On a Mac the picture is
    ...                of the first run's window, recorded as if the screen were locked: nothing shows on it.
    [Tags]    case:garden/agents/versions
    ${picture}=    Set Variable    listener-versions.png
    Remove File    ${OUTPUT DIR}/${picture}
    Set Environment Variable    GARDEN_TEST_PICTURE    ${OUTPUT DIR}/${picture}
    Check    check.sh    versions
    ${made}=    Run Keyword And Return Status    File Should Exist    ${OUTPUT DIR}/${picture}
    IF    ${made}    Log    <img src="${picture}" width="600">    html=yes

What an application needs is installed, and what can't be is said before a run starts
    [Tags]    case:garden/agents/needs
    Check    check.sh    needs

An agent in the wrong folder, or on an older branch, wipes no results
    [Tags]    case:garden/agents/wrong
    Check    check.sh    wrong

A Robot run is recorded at its commit, with its pictures, and a failure says why
    [Tags]    case:garden/evidence/record
    Check    check.sh    evidence

Anything can be renamed, and tests tagged with an old id still count
    [Tags]    case:garden/evidence/rename
    Check    check.sh    rename

Gates count only results from the newest commit
    [Tags]    case:garden/gates/newest
    Check    check.sh    gates

A benchmark is a gate with a number and a limit
    [Tags]    case:garden/gates/number
    Check    check.sh    number

One version of an application runs at a time, and a turn ends with its agent
    [Tags]    case:garden/queue/turns
    Check    check.sh    queue
