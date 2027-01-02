*** Settings ***
Documentation     Garden as an agent meets it: the real `garden mcp`, in an empty project with a database of its own.
...               Each test is tagged case:garden/SCENARIO/CASE for the use case in .garden/garden.toml it proves.
Resource          steps/garden.resource
Library           steps/teamwork.py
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

A new ticket never takes the place of another one that is called alike
    [Tags]    case:garden/agents/alike    AC-1    AC-2    AC-3    AC-4
    ${said}=    Check    check.sh    alike
    Picture Of    A new ticket never takes the place of another one that is called alike    agents-alike    What the agent is told    ${said}

Several agents work at once without losing anything
    [Tags]    case:garden/agents/together
    Check    check.sh    together

Agents write while others read, and nobody is turned away
    [Tags]    case:garden/agents/busy
    Check    check.sh    busy

While tests run, everybody sees which step they are at
    [Tags]    case:garden/agents/live
    Check    check.sh    live

An agent says which gate of which ticket it is working on, and everybody sees it
    [Tags]    case:garden/agents/working    AC-1    AC-5    AC-6    AC-7    AC-8    AC-9
    Check    check.sh    working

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

An agent in another project's folder changes none of an application's tests, and is told where to work
    [Documentation]    The application was synced from a repository, and names no project. What GitHub says of a pull request counts from any folder.
    [Tags]    case:garden/agents/elsewhere    AC-1    AC-2    AC-3    AC-4    AC-5
    ${said}=    Check    check.sh    elsewhere
    Picture Of    An agent in another project's folder changes none of an application's tests, and is told where to work    gates-elsewhere    What the agent was told, and what everybody sees    ${said}

Robot files in any language are read whole, and their results are recorded
    [Documentation]    Names, tags, steps and a file's own name in Arabic, French and Japanese. The agent's session goes on.
    [Tags]    case:garden/evidence/languages    AC-1    AC-2
    ${said}=    Check    check.sh    languages
    Picture Of    Robot files in any language are read whole, and their results are recorded    evidence-languages    What everybody sees    ${said}

A Robot run is recorded at its commit, with its pictures, and a failure says why
    [Tags]    case:garden/evidence/record
    Check    check.sh    evidence

Anything can be renamed, and tests tagged with an old id still count
    [Tags]    case:garden/evidence/rename
    Check    check.sh    rename

Gates count only results from the newest commit
    [Tags]    case:garden/gates/newest
    Check    check.sh    gates

A ticket keeps its gates while other branches run the same tests, or don't have them
    [Tags]    case:garden/gates/branches
    ${said}=    Check    check.sh    branches
    Picture Of    A ticket keeps its gates while other branches run the same tests, or don't have them    gates-branches    What everybody sees    ${said}

A ticket stays green while a session from before an update hands in results
    [Tags]    case:garden/gates/kept    AC-1
    ${said}=    Check    check.sh    kept
    Picture Of    A ticket stays green while a session from before an update hands in results    gates-kept    What everybody sees    ${said}

A session older than the installed Garden says so, and what to do
    [Tags]    case:garden/gates/reconnect    AC-2
    ${said}=    Check    check.sh    reconnect
    Picture Of    A session older than the installed Garden says so, and what to do    gates-reconnect    What agents and people are told    ${said}

A run that is thrown away is noted, with when and by which Garden
    [Tags]    case:garden/gates/deleted    AC-3
    ${said}=    Check    check.sh    deleted
    Picture Of    A run that is thrown away is noted, with when and by which Garden    gates-deleted    What everybody sees    ${said}

Once a pull request is merged, its tests can pass on the main branch
    [Tags]    case:garden/gates/merged    AC-4
    ${said}=    Check    check.sh    merged
    Picture Of    Once a pull request is merged, its tests can pass on the main branch    gates-merged    What everybody sees    ${said}

A ticket says when main has moved since its tests passed, until main is merged and they pass again
    [Tags]    case:garden/gates/moved    AC-1    AC-2    AC-3    AC-4
    ${said}=    Check    check.sh    moved
    Picture Of    A ticket says when main has moved since its tests passed    gates-moved    What agents and people are told    ${said}

A benchmark is a gate with a number and a limit
    [Tags]    case:garden/gates/number
    Check    check.sh    number

An agent is told how a ticket is done, and what to do next
    [Tags]    case:garden/guided/next    AC-1    AC-2
    ${said}=    Check    check.sh    next
    Picture Of    An agent is told how a ticket is done, and what to do next    guided-next    What the agent is told    ${said}

A turn for a ticket runs only the tests that are left, where its commit is
    [Tags]    case:garden/guided/left    AC-3
    ${said}=    Check    check.sh    left
    Picture Of    A turn for a ticket runs only the tests that are left    guided-left    What the agent is told    ${said}

No result is filed under a commit that isn't there, or that isn't what ran
    [Tags]    case:garden/guided/commit    AC-4
    ${said}=    Check    check.sh    commit
    Picture Of    No result is filed under a commit that isn't there    guided-commit    What the agent is told    ${said}

A run in several parts is handed in as one
    [Tags]    case:garden/guided/folder    AC-5
    ${said}=    Check    check.sh    folder
    Picture Of    A run in several parts is handed in as one    guided-folder    What the agent is told    ${said}

One version of an application runs at a time, and a turn ends with its agent
    [Tags]    case:garden/queue/turns
    ${said}=    Check    check.sh    queue
    Picture Of    One version of an application runs at a time, and a turn ends with its agent    queue-turns    What everybody sees    ${said}

Agents hear when to give a turn up, and who waits for it
    [Tags]    case:garden/queue/told
    ${said}=    Check    check.sh    told
    Picture Of    Agents hear when to give a turn up, and who waits for it    queue-told    What each agent was told    ${said}

A turn that nobody uses passes to the next agent, and its holder hears it
    [Tags]    case:garden/queue/unused
    ${said}=    Check    check.sh    unused
    Picture Of    A turn that nobody uses passes to the next agent, and its holder hears it    queue-unused    What each agent was told    ${said}

An agent that stops asking holds nobody up, and keeps its place
    [Tags]    case:garden/queue/silent
    ${said}=    Check    check.sh    silent
    Picture Of    An agent that stops asking holds nobody up, and keeps its place    queue-silent    What each agent was told    ${said}
