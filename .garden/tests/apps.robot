*** Settings ***
Documentation     The Mac and iPhone apps, on a database made for the test. Each picture is read, so a page must
...               really show what it should. Needs a Mac with Xcode 26.
Resource          steps/garden.resource
Library           steps/screen.py
Library           steps/dots.py
Library           steps/agent.py
Library           steps/lines.py
Library           steps/teamwork.py
Suite Setup       Build The Apps
Suite Teardown    Delete iPhone

*** Variables ***
${DB}             ${ROOT}/target/robot-test.db
# Its pages are longer than a window: see steps/long.sh.
${LONG}           ${ROOT}/target/robot-long.db
@{ANY}
# What shows where the tests leave Track, and a ticket.
@{TICKETS}        Ticket 14    Ticket 13
@{STEPS_OF_IT}    Step 25 of ticket 2    Step 35 of ticket 2
# As people get it, and a copy that tests can look into: see steps/apps.sh.
${SEALED}         ${ROOT}/target/Garden.app
${OPEN}           ${ROOT}/target/open/Garden.app
${PHONE}          ${ROOT}/target/phone/Garden.app
${ID}             com.joebad.garden
${MERGED}         ${ROOT}/target/merged
# From garden/app/screens.blood: the message that opens a ticket, and Track's place among the views.
${OPENS TICKET}    4
${TRACK}          1

*** Test Cases ***
The Mac app opens as people get it, sealed in its sandbox
    [Tags]    case:garden/apps/mac
    In The Checkout    codesign    --verify    --strict    --deep    ${SEALED}
    ${app}=    Start Process    ${SEALED}/Contents/MacOS/Garden    env:GARDEN_DB=%{HOME}/.garden/robot-sealed.db
    Sleep    3s
    Process Should Be Running    ${app}
    [Teardown]    Run Keywords    Terminate Process    ${app}    AND    Remove Files    %{HOME}/.garden/robot-sealed.db*

The Mac app shows applications and tickets
    [Tags]    case:garden/apps/mac
    The Mac App Shows    track    mac-track    Track    It sells
    The Mac App Shows    shop    mac-app    Shop    Diagnostics: workbench    A till

An outline turns around the dot of a gate that an agent is working on, in the open Mac app
    [Tags]    case:garden/apps/working    AC-2    AC-4
    ${app}=    Start Process    ${OPEN}/Contents/MacOS/Garden    --show    track    env:GARDEN_DB=${DB}
    Mac Window Should Say    ${app.pid}    mac-track-quiet    Track    It sells
    Nothing Should Turn    ${app.pid}
    Agent Works On    ${DB}    go    scenario
    A Dot Should Turn    ${app.pid}    mac-track-working    within=10
    Agent Works On    ${DB}    go    passed
    A Dot Should Turn    ${app.pid}    mac-track-next-gate    within=10    elsewhere=yes
    Agent Stops
    Nothing Should Turn    ${app.pid}    within=10
    [Teardown]    Run Keywords    Agent Leaves    AND    Terminate Process    ${app}

An outline turns around the dot on an iPhone too, and stands still for people who reduce motion
    [Tags]    case:garden/apps/working    AC-3    AC-10
    Open iPhone At    track
    iPhone Should Say    iphone-track-quiet    Track    It sells
    Nothing Should Turn    iphone
    Agent Works On    ${IPHONE DB}    go    passed
    Open iPhone At    track
    A Dot Should Turn    iphone    iphone-track-working    within=10
    Reduce Motion On iPhone    yes
    Open iPhone At    track
    Nothing Should Turn    iphone    within=10
    An Outline Should Stand Still    iphone-track-quiet    iphone-track-still
    [Teardown]    Run Keywords    Reduce Motion On iPhone    no    AND    Agent Leaves

Track, clicked while one of its tickets shows, leads to Track itself
    [Documentation]    On Track a ticket is opened, as a press on it does, then Track is clicked again in the switch.
    [Tags]    case:garden/apps/tabs    AC-1
    ${app}=    Start Process    ${OPEN}/Contents/MacOS/Garden    --show    track    env:GARDEN_DB=${DB}    env:PLASMA_PRESS=${OPENS TICKET}
    ...    env:DYLD_INSERT_LIBRARIES=${ROOT}/target/click.dylib    env:CLICK_VIEW=${TRACK}
    Mac Window Should Say    ${app.pid}    mac-ticket-open    It sells    Write a Plan
    # steps/click.m clicks the view when it is told to.
    Send Signal To Process    SIGUSR1    ${app}
    Mac Window Should Say    ${app.pid}    mac-ticket-to-track    Track    It sells    Not All Green
    [Teardown]    Terminate Process    ${app}

A ticket's page says that main has moved, in both apps
    [Tags]    case:garden/gates/moved    AC-1    AC-4
    ${moved}=    Set Variable    ${ROOT}/target/robot-moved.db
    Copy File    ${DB}    ${moved}
    In The Checkout    sqlite3    ${moved}    update tickets set ticket \= json_set(ticket, '$.main', '1a2b3c4d5e6f', '$.behind', json('true'), '$.checked', '2026-12-31T10:00:00Z') where id like '%go'
    ${app}=    Start Process    ${OPEN}/Contents/MacOS/Garden    --show    track/go    env:GARDEN_DB=${moved}
    Mac Window Should Say    ${app.pid}    mac-main-moved    It sells    Main has moved to 1a2b3c4    merge main and run the tests again
    iPhone Uses    ${moved}
    Open iPhone At    track/go
    iPhone Should Say    iphone-main-moved    It sells    Main has moved to    merge main
    [Teardown]    Run Keywords    Terminate Process    ${app}    AND    iPhone Uses    ${DB}

An iPhone that is lent to a test has nothing of the test before it
    [Tags]    case:garden/tests/side-by-side    AC-2    AC-4
    Create Directory    ${OUTPUT DIR}/shots
    ${said}=    In The Checkout    python3    ${STEPS}/lanes.py    iphone    ${PHONE}    ${OUTPUT DIR}/shots
    Log    <img src="shots/iphone-lent-used.png" width="300px"> <img src="shots/iphone-lent-again.png" width="300px">    html=True
    Picture Of    An iPhone that is lent to a test has nothing of the test before it    tests-iphone    What was checked    ${said}

The gear on a Mac opens Settings, where the team's button was
    [Tags]    case:garden/apps/settings    AC-1    AC-2
    # The gear is a tab as Track is; pressed from there, by its message.
    Mac Scrolls    ${OPEN}    ${DB}    track    mac-settings-gear    ${{['Server', 'Teams', 'Posts', 'Diagnostics', 'About', 'Not signed in']}}    2000 3 4

Settings opens on a Mac, with its pages in a sidebar
    [Tags]    case:garden/apps/settings    AC-1    AC-2    AC-3    AC-4
    The Mac App Shows    team    mac-settings-team    Server    Teams    Posts    Diagnostics    About    Not signed in
    The Mac App Shows    settings/diagnostics    mac-settings-diagnostics    1 thing is missing    workbench    A licence    Ask the shopkeeper    Not Checked Yet    Blog
    The Mac App Shows    settings/about    mac-settings-about    Version    Built by hand    New Since

Settings opens on an iPhone, and each row of its list opens that page
    [Tags]    case:garden/apps/settings    AC-2    AC-3    AC-4
    Open iPhone At    settings
    iPhone Should Say    iphone-settings    Settings    Server    Teams    Posts    Diagnostics    About
    A Row Opens    settings    0    iphone-settings-team    Not signed in
    A Row Opens    settings    1    iphone-settings-teams    Not signed in
    A Row Opens    settings    2    iphone-settings-posts    Sign In to Publish
    A Row Opens    settings    3    iphone-settings-diagnostics    1 thing is missing    A licence    Not Checked Yet
    A Row Opens    settings    4    iphone-settings-about    Version    Built by hand    New Since

Applications on an iPhone still open from their own list
    [Tags]    case:garden/apps/settings    case:garden/apps/screens
    A Row Opens    apps    1    iphone-app    Shop    Diagnostics: workbench

The iPhone app stays open while it reads and writes beside the page
    [Documentation]    A thread beside the page has half a megabyte of stack on an iPhone, and the app ends where that ends.
    [Tags]    case:garden/apps/phone
    # From garden/app/screens.blood: the look at what is new, which it takes by itself.
    iPhone App Should Live On    track    10
    iPhone Should Say    iphone-lives-on    Track    It sells

On an iPhone the title has room above it, in line with the dot and Refresh
    [Documentation]    The whole bar stands 4 points lower than iOS puts it, on main pages and on those they lead to.
    [Tags]    case:garden/apps/screens    AC-1    AC-2    AC-3
    The Title Has Room    track    iphone-room-track    Track    of 3 tickets all green    It sells
    The Title Has Room    queues    iphone-room-queues    Queues    No agent is testing
    The Title Has Room    shop    iphone-room-app    Shop    Not finished

Every screen follows the guidelines on an iPhone, at any text size
    [Tags]    case:garden/apps/screens
    Every iPhone Screen Should Follow The Guidelines    at_least=15

On a Mac, the dot under PR opens the ticket's pull request
    [Documentation]    The debugger stands in for the pointer: see steps/dots.py. A test lets no browser come to the
    ...                front, so what the app would open is read from its log.
    [Tags]    case:garden/apps/pull-request    AC-1    AC-5    AC-6    AC-7
    ${log}=    Set Variable    ${ROOT}/target/mac-pull.log
    ${app}=    Start Process    ${OPEN}/Contents/MacOS/Garden    --show    track    env:GARDEN_DB=${DB}    stderr=${log}
    Mac Window Should Say    ${app.pid}    mac-pull-request    Track    Quick checkout    It sells
    Reach Into App    ${app.pid}
    ${dots}=    Mac Dots    Screenshots in the PR
    Length Should Be    ${dots}    3
    # One of the three tickets has a pull request. They are as old as each other, so any can be first.
    ${opens}=    Evaluate    [d.endswith(', opens the pull request') for d in $dots]
    Should Be Equal As Integers    ${opens.count(True)}    1
    ${with}=    Evaluate    $opens.index(True)
    ${without}=    Evaluate    $opens.index(False)
    Should Not Contain    ${dots}[${without}]    opens the pull request
    Click Mac Dot    Screenshots in the PR    ${with}
    Wait Until Keyword Succeeds    5s    0.5s    Log File Should Say    ${log}    garden: opens https://example.com/pull/7
    # Track stays behind the browser. Without a pull request, and for another gate, the use case opens.
    Mac Window Should Say    ${app.pid}    mac-pull-request-after    Track    Quick checkout    It sells
    Click Mac Dot    Screenshots in the PR    ${without}
    Mac Window Should Say    ${app.pid}    mac-no-pull-request    Pay    Details
    Close Mac App    ${app.pid}
    ${app}=    Start Process    ${OPEN}/Contents/MacOS/Garden    --show    track    env:GARDEN_DB=${DB}    stderr=${log}
    Mac Window Should Say    ${app.pid}    mac-pull-request-again    Track    Quick checkout
    Reach Into App    ${app.pid}
    Click Mac Dot    Scenario passed    ${with}
    Mac Window Should Say    ${app.pid}    mac-other-gate    Pay    Details
    ${said}=    Get File    ${log}
    Should Not Contain    ${said}    garden: opens
    [Teardown]    Close Mac App    ${app.pid}

On an iPhone, the dot under PR opens the ticket's pull request
    [Documentation]    The debugger stands in for the finger: see steps/dots.py. The simulator's own browser opens.
    [Tags]    case:garden/apps/pull-request    AC-2    AC-5    AC-6    AC-7
    ${pid}=    Open iPhone At    track
    iPhone Should Say    iphone-pull-request    Quick checkout    It sells
    Reach Into App    ${pid}
    ${with}=    iPhone Buttons    Quick checkout
    Length Should Be    ${with}    2
    Should Start With    ${with}[1]    Quick checkout, Screenshots in the PR
    Should End With    ${with}[1]    , opens the pull request
    ${without}=    iPhone Buttons    It sells
    Length Should Be    ${without}    1
    # The arrow is 40 points wide at most with its gap, and the dot's 44 points come before it.
    ${hit}=    Tap iPhone Line    Quick checkout    40
    Should Be Equal    ${hit}    ${with}[1]
    iPhone Should Say    iphone-pull-request-browser    example.com
    ${said}=    iPhone Log
    Should Contain    ${said}    garden: opens https://example.com/pull/7
    # Beside the dot, on the other dots, and on a ticket without a pull request, the ticket opens.
    FOR    ${ticket}    ${at}    IN    Quick checkout    90    Quick checkout    250    It sells    40
        Leave App
        ${pid}=    Open iPhone At    track
        Reach Into App    ${pid}
        ${hit}=    Tap iPhone Line    ${ticket}    ${at}
        Should Not End With    ${hit}    opens the pull request
        iPhone Should Say    iphone-ticket-${at}    ${ticket}    gates passed
        ${said}=    iPhone Log
        Should Not Contain    ${said}    garden: opens
    END
    [Teardown]    Leave App

A ticket is marked as merged from its menu on a Mac, and the filter shows it
    [Documentation]    The debugger stands in for the pointer: see steps/lines.py.
    [Tags]    case:garden/apps/merged
    Copy File    ${DB}    ${MERGED}/mac.db
    ${app}=    Start Process    ${OPEN}/Contents/MacOS/Garden    --show    track    env:GARDEN_DB=${MERGED}/mac.db
    Mac Window Should Say    ${app.pid}    mac-merged-1-before    It sells    Delivery    Not All Green    Merged
    Look Into Mac App    ${app.pid}
    The Menu Should Be    It sells    Merged off
    Choose From The Menu    It sells
    The Ticket Should Be Marked    ${MERGED}/mac.db    It sells
    Mac Window Should Say    ${app.pid}    mac-merged-2-gone    Delivery    of 2 tickets all green    without=It sells
    Press    Merged
    Mac Window Should Say    ${app.pid}    mac-merged-3-filter    It sells    of 1 merged ticket    without=Delivery
    The Menu Should Be    It sells    Merged on
    End Mac App    ${app.pid}
    # Both the mark and the filter are kept.
    ${app}=    Start Process    ${OPEN}/Contents/MacOS/Garden    --show    track    env:GARDEN_DB=${MERGED}/mac.db
    Mac Window Should Say    ${app.pid}    mac-merged-4-opened-again    It sells    of 1 merged ticket    without=Delivery
    Look Into Mac App    ${app.pid}
    VoiceOver Chooses    It sells
    The Ticket Should Not Be Marked    ${MERGED}/mac.db    It sells
    Mac Window Should Say    ${app.pid}    mac-merged-5-taken-back    No ticket is marked as merged
    [Teardown]    End Mac App    ${app.pid}

A ticket is marked as merged by dragging it to the left on an iPhone
    [Documentation]    The debugger stands in for the finger: see steps/lines.py.
    [Tags]    case:garden/apps/merged
    ${pid}=    Open iPhone At    track
    ${db}=    iPhone Database
    Look Into iPhone App    ${pid}
    Drag To The Left    It sells    0.3
    The Line Should Be    It sells    closed
    Drag To The Left    It sells    0.8
    The Line Should Be    It sells    open
    iPhone Should Say    iphone-merged-1-dragged    Delivery    Merged
    Tap The Line    Delivery
    The Line Should Be    It sells    closed
    The Ticket Should Not Be Marked    ${db}    It sells
    Drag To The Left    It sells    1
    Press What It Uncovered    It sells
    The Ticket Should Be Marked    ${db}    It sells
    iPhone Should Say    iphone-merged-2-gone    Delivery    without=It sells
    Press    Merged
    iPhone Should Say    iphone-merged-3-filter    It sells    without=Delivery
    Drag To The Left    It sells    1
    iPhone Should Say    iphone-merged-4-check-mark    Merged
    Press What It Uncovered    It sells
    The Ticket Should Not Be Marked    ${db}    It sells
    Press    Merged
    iPhone Should Say    iphone-merged-5-taken-back    It sells    Delivery
    [Teardown]    Stop Looking

On a Mac, Back returns to where a page was left, and Forward too
    [Documentation]    In the presses, 4 opens a ticket, 3 a section, and 20 is Forward.
    [Tags]    case:garden/apps/scroll-mac    AC-1    AC-2
    Make The Long Database
    ${at}=    Mac Scrolls    ${OPEN}    ${LONG}    track    mac-scroll-track-left    ${TICKETS}    2000 scroll 3000
    Should Be Equal    ${at}    ${{[3000]}}
    ${at}=    Mac Scrolls    ${OPEN}    ${LONG}    track    mac-scroll-ticket-left    ${STEPS_OF_IT}    2000 scroll 3000    500 4 1    500 scroll 700
    Should Be Equal    ${at}    ${{[3000, 0, 700]}}
    ${at}=    Mac Scrolls    ${OPEN}    ${LONG}    track    mac-scroll-track-back    ${TICKETS}    2000 scroll 3000    500 4 1    500 scroll 700    500 back 0
    Should Be Equal    ${at}    ${{[3000, 0, 700, 3000]}}
    ${at}=    Mac Scrolls    ${OPEN}    ${LONG}    track    mac-scroll-ticket-forward    ${STEPS_OF_IT}    2000 scroll 3000    500 4 1    500 scroll 700    500 back 0    500 20 0
    Should Be Equal    ${at}    ${{[3000, 0, 700, 3000, 700]}}

On a Mac, a page visited twice has a place for each visit, and a page that is opened starts at its top
    [Tags]    case:garden/apps/scroll-mac    AC-3    AC-6
    Make The Long Database
    ${at}=    Mac Scrolls    ${OPEN}    ${LONG}    track    mac-scroll-twice    ${TICKETS}
    ...    2000 scroll 3000    500 4 1    500 scroll 700    500 3 1    500 scroll 1000    500 4 2    500 back 0    500 back 0    500 back 0
    Should Be Equal    ${at}    ${{[3000, 0, 700, 0, 1000, 0, 1000, 700, 3000]}}
    ${at}=    Mac Scrolls    ${OPEN}    ${LONG}    track    mac-scroll-opened    ${ANY}    2000 scroll 3000    500 4 1    500 3 1
    Should Be Equal    ${at}    ${{[3000, 0, 0]}}

On a Mac, Back shows the end of a page that got shorter meanwhile
    [Tags]    case:garden/apps/scroll-mac    AC-5
    Make The Long Database
    ${at}=    Mac Scrolls    ${OPEN}    ${LONG}    track    mac-scroll-shorter    ${{['Ticket 001']}}    2000 scroll 99999    500 4 1    news    45000 back 0
    Should Be True    ${at}[0] / 2 < ${at}[2] < ${at}[0] - 1000

On an iPhone, Back returns to where a page was left, also when it was drawn again meanwhile
    [Documentation]    In the presses, 4 opens a ticket, 1 an application, and 2 is Refresh, which draws the pages below again.
    [Tags]    case:garden/apps/scroll-phone    AC-4    AC-5    AC-6
    Make The Long Database
    ${at}=    iPhone Scrolls    ${LONG}    track    iphone-scroll-track-left    ${TICKETS}    3000 scroll 3000
    Should Be Equal    ${at}    ${{[3000]}}
    ${at}=    iPhone Scrolls    ${LONG}    track    iphone-scroll-track-back    ${TICKETS}    3000 scroll 3000    1000 4 1    1500 scroll 700    1000 back 0
    Should Be Equal    ${at}    ${{[3000, 0, 700, 3000]}}
    ${at}=    iPhone Scrolls    ${LONG}    track    iphone-scroll-track-again    ${TICKETS}    3000 scroll 3000    1000 4 1    1500 2 0    5000 back 0
    Should Be Equal    ${at}    ${{[3000, 0, 0, 3000]}}
    ${at}=    iPhone Scrolls    ${LONG}    apps    iphone-scroll-apps-left    ${{['App 20']}}    3000 scroll 600
    Should Be Equal    ${at}    ${{[600]}}
    ${at}=    iPhone Scrolls    ${LONG}    apps    iphone-scroll-apps-again    ${{['App 20']}}    3000 scroll 600    1000 1 5    1500 2 0    5000 back 0
    Should Be Equal    ${at}    ${{[600, 0, 0, 600]}}
    [Teardown]    iPhone Uses    ${DB}

On an iPhone, Back shows the end of a page that got shorter meanwhile
    [Tags]    case:garden/apps/scroll-phone    AC-5
    Make The Long Database
    ${at}=    iPhone Scrolls    ${LONG}    track    iphone-scroll-shorter    ${{['Ticket 001']}}    3000 scroll 99999    1000 4 1    news    45000 2 0    5000 back 0
    Should Be True    ${at}[0] / 2 < ${at}[3] < ${at}[0] - 1000
    [Teardown]    iPhone Uses    ${DB}

It builds for a real iPhone
    [Tags]    case:garden/apps/phone-build
    In The Checkout    sh    ${STEPS}/apps.sh    device

*** Keywords ***
Build The Apps
    Needs A Mac
    Stay Behind
    Build Garden
    In The Checkout    sh    ${STEPS}/apps.sh
    In The Checkout    sh    ${STEPS}/demo.sh    ${DB}
    Remove Directory    ${MERGED}    recursive=True
    Create Directory    ${MERGED}
    Remove Files    ${LONG}*
    Start iPhone    ${PHONE}    ${ID}    ${DB}

Make The Long Database
    [Documentation]    Once, for all the tests that scroll.
    ${made}=    Run Keyword And Return Status    File Should Exist    ${LONG}
    IF    not ${made}    In The Checkout    sh    ${STEPS}/long.sh    ${LONG}

The Mac App Shows
    [Arguments]    ${place}    ${name}    @{words}
    ${app}=    Start Process    ${OPEN}/Contents/MacOS/Garden    --show    ${place}    env:GARDEN_DB=${DB}
    Mac Window Should Say    ${app.pid}    ${name}    @{words}
    [Teardown]    Terminate Process    ${app}

Log File Should Say
    [Arguments]    ${file}    ${words}
    ${said}=    Get File    ${file}
    Should Contain    ${said}    ${words}

A Row Opens
    [Arguments]    ${list}    ${row}    ${name}    @{words}
    ${pid}=    Open iPhone At    ${list}
    Choose iPhone Row    ${pid}    ${row}
    iPhone Should Say    ${name}    @{words}

The Title Has Room
    [Arguments]    ${place}    ${name}    @{words}
    ${pid}=    Open iPhone At    ${place}
    iPhone Should Say    ${name}    @{words}
    iPhone Bar Should Stand Lower    ${pid}    4
