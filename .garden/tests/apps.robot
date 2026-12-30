*** Settings ***
Documentation     The Mac and iPhone apps, on a database made for the test. Each picture is read, so a page must
...               really show what it should. Needs a Mac with Xcode 26.
Resource          steps/garden.resource
Library           steps/screen.py
Library           steps/agent.py
Library           steps/lines.py
Suite Setup       Build The Apps
Suite Teardown    Delete iPhone

*** Variables ***
${DB}             ${ROOT}/target/robot-test.db
# As people get it, and a copy that tests can look into: see steps/apps.sh.
${SEALED}         ${ROOT}/target/Garden.app
${OPEN}           ${ROOT}/target/open/Garden.app
${PHONE}          ${ROOT}/target/phone/Garden.app
${ID}             com.joebad.garden
${MERGED}         ${ROOT}/target/merged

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

Settings opens on a Mac, with its pages in a sidebar
    [Tags]    case:garden/apps/settings
    The Mac App Shows    team    mac-settings-team    Team    Diagnostics    About    Not in a team
    The Mac App Shows    settings/diagnostics    mac-settings-diagnostics    1 thing is missing    workbench    A licence    Ask the shopkeeper    Not Checked Yet    Blog
    The Mac App Shows    settings/about    mac-settings-about    Version    Built by hand    New Since

Settings opens on an iPhone, and each row of its list opens that page
    [Tags]    case:garden/apps/settings
    Open iPhone At    settings
    iPhone Should Say    iphone-settings    Settings    Team    Diagnostics    About
    A Row Opens    settings    0    iphone-settings-team    Not in a team
    A Row Opens    settings    1    iphone-settings-diagnostics    1 thing is missing    A licence    Not Checked Yet
    A Row Opens    settings    2    iphone-settings-about    Version    Built by hand    New Since

Applications on an iPhone still open from their own list
    [Tags]    case:garden/apps/settings    case:garden/apps/screens
    A Row Opens    apps    1    iphone-app    Shop    Diagnostics: workbench

Every screen follows the guidelines on an iPhone, at any text size
    [Tags]    case:garden/apps/screens
    Every iPhone Screen Should Follow The Guidelines    at_least=15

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
    Mac Window Should Say    ${app.pid}    mac-merged-2-gone    Delivery    of 1 ticket all green    without=It sells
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
    Start iPhone    ${PHONE}    ${ID}    ${DB}

The Mac App Shows
    [Arguments]    ${place}    ${name}    @{words}
    ${app}=    Start Process    ${OPEN}/Contents/MacOS/Garden    --show    ${place}    env:GARDEN_DB=${DB}
    Mac Window Should Say    ${app.pid}    ${name}    @{words}
    [Teardown]    Terminate Process    ${app}

A Row Opens
    [Arguments]    ${list}    ${row}    ${name}    @{words}
    ${pid}=    Open iPhone At    ${list}
    Choose iPhone Row    ${pid}    ${row}
    iPhone Should Say    ${name}    @{words}
