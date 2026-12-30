*** Settings ***
Documentation     The Mac and iPhone apps, on a database made for the test. Each picture is read, so a page must
...               really show what it should. Needs a Mac with Xcode 26.
Resource          steps/garden.resource
Library           steps/screen.py
Library           steps/agent.py
Suite Setup       Build The Apps
Suite Teardown    Delete iPhone

*** Variables ***
${DB}             ${ROOT}/target/robot-test.db
# As people get it, and a copy that tests can look into: see steps/apps.sh.
${SEALED}         ${ROOT}/target/Garden.app
${OPEN}           ${ROOT}/target/open/Garden.app
${PHONE}          ${ROOT}/target/phone/Garden.app
${ID}             com.joebad.garden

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
