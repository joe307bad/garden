*** Settings ***
Documentation     Writing in a ticket: the Markdown editor, which is a port of EasyMDE, and the ticket's page. In the Mac
...               and the iPhone app, on a database made for the test. Needs a Mac with Xcode 26.
Resource          steps/garden.resource
Library           steps/screen.py
Library           steps/writing.py
Suite Setup       Build The Apps
Suite Teardown    Put Away
Test Teardown     Stop Writing

*** Variables ***
${DB}             ${ROOT}/target/writing/garden.db
${OPEN}           ${ROOT}/target/open/Garden.app
${PHONE}          ${ROOT}/target/phone/Garden.app
${ID}             com.joebad.garden
# `yes` when apps.robot built them a moment ago.
${APPS_BUILT}     no

*** Test Cases ***
The ticket's page says first what it is and where it stands
    [Tags]    case:garden/editor/page    AC-15    AC-18
    FOR    ${look}    IN    light    dark
        Look    ${look}
        ${pid}=    Write    Mac
        Mac Window Should Say    ${pid}    page-mac-${look}    It sells at the till    waiting in line    Shop    gates passed    Pull Request 12    Copy ID    Plan    Selling at the till
        Write    iPhone
        iPhone Should Say    page-iphone-${look}    It sells at the till    waiting in line    Shop    Pull Request 12    Copy ID
    END

The editor looks as EasyMDE does
    [Tags]    case:garden/editor/look    AC-1    AC-2    AC-9    AC-18
    FOR    ${look}    IN    light    dark
        Look    ${look}
        ${pid}=    Write    Mac    Edit Plan    end    type \\nMore.    select 0 0
        Mac Window Should Say    ${pid}    editor-mac-${look}    Selling at the till    **quickly**    Autosaved:    lines:    words:    Save Plan
        Write    iPhone    Edit Plan    select 5 5    type y
        iPhone Should Say    editor-iphone-${look}    **quickly**    Autosaved:    lines:    words:
        Forget Drafts    Mac
        Forget Drafts    iPhone
    END

Every tool does its work, and pressed again takes it back
    [Tags]    case:garden/editor/tools    AC-3    AC-4
    Every Tool Should Do And Undo Its Work    Mac
    Every Tool Should Do And Undo Its Work    iPhone

A table and a line are put in, and code around several lines
    [Tags]    case:garden/editor/tools    AC-4
    FOR    ${device}    IN    Mac    iPhone
        Editing    ${device}    one\\ntwo    select 0 7;;press Code    \`\`\`\\none\\ntwo\\n\`\`\`
        Write    ${device}    Edit Plan    select 0 99    type Prices    press Table    press Undo
        The Draft Should Be    ${device}    Prices
    END

EasyMDE's keys work on a Mac, and changes are taken back one at a time
    [Tags]    case:garden/editor/keys    AC-5
    Every Key Should Do Its Work
    Editing    Mac    say it    select 4 6;;key cmd+b;;key cmd+i    say ***it***
    Editing    Mac    say it    select 4 6;;key cmd+b;;key cmd+i;;key cmd+z    say **it**
    Editing    Mac    say it    select 4 6;;key cmd+b;;key cmd+i;;key cmd+z;;key cmd+z;;end;;type !    say it!
    Editing    Mac    say it    select 4 6;;key cmd+b;;key cmd+i;;key cmd+z;;key cmd+z;;key cmd+shift+z    say **it**

Lists go on with Return, end on an empty item, and Tab moves an item
    [Tags]    case:garden/editor/lists    AC-6
    FOR    ${device}    IN    Mac    iPhone
        Editing    ${device}    - one    end;;type \\ntwo    - one\\n- two
        Editing    ${device}    1. one    end;;type \\ntwo\\nthree    1. one\\n2. two\\n3. three
        Editing    ${device}    - [x] one    end;;type \\ntwo    - [x] one\\n- [ ] two
        Editing    ${device}    - one    end;;type \\ntwo\\n\\nafter    - one\\n- two\\n\\nafter
        Editing    ${device}    - one\\n- two    end;;press Indent    - one\\n${SPACE}${SPACE}- two
        Editing    ${device}    - one\\n${SPACE}${SPACE}- two    end;;press Outdent    - one\\n- two
    END
    Editing    Mac    - one\\n- two    end;;key tab    - one\\n${SPACE}${SPACE}- two
    Editing    Mac    - one\\n- two    end;;key tab;;key shift+tab;;type !    - one\\n- two!

A preview shows what the saved page will, beside the text or in its place
    [Tags]    case:garden/editor/preview    AC-7
    Make The Ticket
    ${pid}=    Write    Mac    Edit Plan    press Preview
    Mac Window Should Say    ${pid}    preview-mac    not:**quickly**    Selling at the till    People pay quickly    Card    2 s
    ${pid}=    Write    Mac    Edit Plan    press Side by Side    select 0 0    type Now\\n\\n
    Mac Window Should Say    ${pid}    side-mac    **quickly**    People pay quickly
    Write    iPhone    Edit Plan    press Preview
    iPhone Should Say    preview-iphone    not:**quickly**    Selling at the till    People pay quickly
    Write    iPhone    Edit Plan    press Side by Side
    iPhone Should Say    side-iphone    not:**quickly**    People pay quickly
    # Back from it, the text and the cursor are where they were.
    FOR    ${device}    IN    Mac    iPhone
        Editing    ${device}    one two    select 3 3;;press Preview;;press Preview;;type ,    one, two
    END

It fills the window or the screen, and leaves again
    [Tags]    case:garden/editor/full    AC-8
    Make The Ticket
    ${pid}=    Write    Mac    Edit Plan    press Full Screen
    Mac Window Should Say    ${pid}    full-mac    not:waiting in line    **quickly**    words:
    ${pid}=    Write    Mac    Edit Plan    press Full Screen    key esc    type Now
    Mac Window Should Say    ${pid}    full-mac-left    It sells at the till    Save Plan    Autosaved:
    Write    iPhone    Edit Plan    press Full Screen
    iPhone Should Say    full-iphone    not:waiting in line    **quickly**    words:
    Write    iPhone    Edit Plan    press Full Screen    press Full Screen    type Now
    iPhone Should Say    full-iphone-left    It sells at the till    Save Plan    Autosaved:

What is typed survives leaving the page and the end of the app
    [Tags]    case:garden/editor/kept    AC-13    AC-10
    FOR    ${device}    IN    Mac    iPhone
        Writing Begins    ${device}    start    end;;type \ of a long storry    start of a long storry
        # The app was ended without a word. The page says what waits, and the editor opens with it.
        ${pid}=    Write    ${device}
        Should Show    ${device}    ${pid}    kept-${device}    saved yet    Continue Writing    Discard Changes
        ${pid}=    Write    ${device}    Edit Plan
        Should Show    ${device}    ${pid}    kept-open-${device}    start of a long storry
        The Plan Should Be    ${device}    start
        Write    ${device}    Edit Plan    end    type .    Close
        The Draft Should Be    ${device}    start of a long storry.
        ${pid}=    Write    ${device}    Discard Plan
        There Should Be No Draft    ${device}
        The Plan Should Be    ${device}    start
    END

A sign-in to another server that ends as somebody writes deletes nothing unasked
    [Documentation]    The sign-in is held back until the editor is open and something is typed in it. Then the person is
    ...                asked once more, and is told what goes.
    [Tags]    case:garden/editor/kept    case:garden/server/change
    FOR    ${device}    IN    Mac    iPhone
        On A Database Of Its Own    ${device}
        Somebody Agrees To Change The Server    ${device}
        The Sign In Ends Once Somebody Writes    ${device}    Only here
        Nothing Was Deleted    ${device}    Only here
        ${pid}=    Look At The Server    ${device}
        Should Show    ${device}    ${pid}    asked-again-${device}    Change Server?    lost for good: It sells at the till
        Somebody Agrees Again    ${device}
    END
    [Teardown]    Back To The First Database

Saving keeps every letter, touched or not
    [Tags]    case:garden/editor/exact    AC-12
    FOR    ${device}    IN    Mac    iPhone
        ${text}=    Set Variable    \# Odd${SPACE}${SPACE}\\n\\n\\n*${SPACE}${SPACE}one\\n\\ttab \\u00e9 \\U0001F600 "quotes" -- ...\\n+ two${SPACE}${SPACE}\\n\\n
        ${text}=    Evaluate    $text.encode('latin-1').decode('unicode_escape')
        Forget Drafts    ${device}
        An Agent Saves The Plan    ${device}    ${text}
        Write    ${device}    Edit Plan    Save Plan
        There Should Be No Draft    ${device}
        The Plan Should Be    ${device}    ${text}
        ${pid}=    Write    ${device}    Edit Plan    select 0 0    type "Now"    Save Plan
        The Plan Should Be    ${device}    "Now"${text}
        Should Show    ${device}    ${pid}    exact-${device}    Odd    quotes    Edit Plan    not:Save Plan
    END

When two write at once, both versions are kept until somebody chooses
    [Tags]    case:garden/editor/both    AC-14
    FOR    ${device}    IN    Mac    iPhone
        Writing Begins    ${device}    first    end;;type \ mine    first mine
        An Agent Saves The Plan    ${device}    The other one, by an agent
        ${pid}=    Write    ${device}    Edit Plan    Save Plan
        Should Show    ${device}    ${pid}    both-${device}    Somebody else changed this    The other one, by an agent    Use This Instead    Keep Mine
        The Plan Should Be    ${device}    first mine
        Write    ${device}    Use This Instead
        The Plan Should Be    ${device}    The other one, by an agent
        There Should Be No Draft    ${device}
    END

Links and the pull request open in the browser
    [Tags]    case:garden/editor/links    AC-17
    Make The Ticket
    ${pid}=    Write    Mac
    Mac Window Should Say    ${pid}    links-mac    Markdown guide    Pull Request 12
    Links Open In The Browser    ${pid}    https://example.org/shop/pull/12
    ${pid}=    Write    Mac
    Mac Window Should Say    ${pid}    links-mac    Markdown guide    Pull Request 12
    Links Open In The Browser    ${pid}    https://www.markdownguide.org/basic-syntax/

The ID, and the ID with the title, are copied with one click
    [Tags]    case:garden/editor/copy    AC-16
    FOR    ${device}    IN    Mac    iPhone
        Write    ${device}    Copy ID
        Copied Should Be    ${device}    go
        ${pid}=    Write    ${device}    Copy ID and Title
        # It says so for three seconds.
        It Should Say For A Moment    ${device}    ${pid}    copied-${device}    Copied
        Copied Should Be    ${device}    go It sells at the till, even when many people are waiting in line
    END

The page shows all that Markdown can say
    [Tags]    case:garden/editor/shown    AC-11    AC-19
    Make The Ticket
    ${pid}=    Write    Mac
    Mac Window Should Say    ${pid}    shown-mac    coins    The drawer is counted    Card    9 s
    Write    iPhone
    iPhone Should Say    shown-iphone    coins    The drawer is counted
    # The rest of it, which a window has no room for.
    ${rest}=    Evaluate    '>' + open($ROOT + '/target/writing/plan.md').read().split('>', 1)[1]
    FOR    ${device}    IN    Mac    iPhone
        An Agent Saves The Plan    ${device}    ${rest}
        ${pid}=    Write    ${device}
        Should Show    ${device}    ${pid}    shown-rest-${device}    Nobody waits longer    till open    -drawer 1    Counter
    END

Every button has a name, and nothing is cut at any text size
    [Tags]    case:garden/editor/names    AC-18
    Make The Ticket
    Every iPhone Screen Should Follow The Guidelines    at_least=15    place=track/go

*** Keywords ***
Build The Apps
    Needs A Mac
    Stay Behind
    Build Garden
    IF    $APPS_BUILT != 'True'    In The Checkout    sh    ${STEPS}/apps.sh
    Create Directory    ${ROOT}/target/writing
    In The Checkout    sh    ${STEPS}/writing.sh    ${DB}
    Start iPhone    ${PHONE}    ${ID}    ${DB}

Put Away
    Stop Writing
    Look    as it is
    Delete iPhone

Make The Ticket
    [Documentation]    The first text again, whatever the tests before wrote.
    ${text}=    Get File    ${ROOT}/target/writing/plan.md
    FOR    ${device}    IN    Mac    iPhone
        Forget Drafts    ${device}
        An Agent Saves The Plan    ${device}    ${text}
    END

On A Database Of Its Own
    [Arguments]    ${device}
    Stop Writing
    Copy File    ${ROOT}/target/writing/garden.db    ${ROOT}/target/writing/moves.db
    IF    $device == 'Mac'    Set Test Variable    ${DB}    ${ROOT}/target/writing/moves.db    ELSE    iPhone Uses    ${ROOT}/target/writing/moves.db
    Forget Drafts    ${device}

Back To The First Database
    Stop Writing
    Set Test Variable    ${DB}    ${ROOT}/target/writing/garden.db
    iPhone Uses    ${DB}
    Forget Drafts    iPhone
    Remove Files    ${ROOT}/target/writing/moves.db*

Editing
    [Documentation]    A plan that says `text` becomes `after` with these steps.
    [Arguments]    ${device}    ${text}    ${steps}    ${after}
    Forget Drafts    ${device}
    An Agent Saves The Plan    ${device}    ${text}
    Steps Should End With    ${device}    ${after}    ${steps}

Writing Begins
    [Documentation]    The same, where the test goes on with that draft.
    [Arguments]    ${device}    ${text}    ${steps}    ${after}
    Forget Drafts    ${device}
    An Agent Saves The Plan    ${device}    ${text}
    Write    ${device}    Edit Plan    ${steps}
    The Draft Should Be    ${device}    ${after}

Should Show
    [Arguments]    ${device}    ${pid}    ${name}    @{words}
    IF    $device == 'Mac'    Mac Window Should Say    ${pid}    ${name}    @{words}    ELSE    iPhone Should Say    ${name}    @{words}
