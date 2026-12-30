*** Settings ***
Documentation     The Mac and iPhone apps, on a database made for the test. Each picture is read, so a page must
...               really show what it should. Needs a Mac with Xcode 26.
Resource          steps/garden.resource
Library           steps/screen.py
Library           steps/dots.py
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

Settings opens on a Mac, with its pages in a sidebar
    [Tags]    case:garden/apps/settings
    The Mac App Shows    team    mac-settings-team    Server    Diagnostics    About    Not signed in
    The Mac App Shows    settings/diagnostics    mac-settings-diagnostics    1 thing is missing    workbench    A licence    Ask the shopkeeper    Not Checked Yet    Blog
    The Mac App Shows    settings/about    mac-settings-about    Version    Built by hand    New Since

Settings opens on an iPhone, and each row of its list opens that page
    [Tags]    case:garden/apps/settings
    Open iPhone At    settings
    iPhone Should Say    iphone-settings    Settings    Server    Diagnostics    About
    A Row Opens    settings    0    iphone-settings-team    Not signed in
    A Row Opens    settings    1    iphone-settings-diagnostics    1 thing is missing    A licence    Not Checked Yet
    A Row Opens    settings    2    iphone-settings-about    Version    Built by hand    New Since

Applications on an iPhone still open from their own list
    [Tags]    case:garden/apps/settings    case:garden/apps/screens
    A Row Opens    apps    1    iphone-app    Shop    Diagnostics: workbench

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
    Length Should Be    ${dots}    2
    # One of the two tickets has a pull request. They are as old as each other, so either can be first.
    ${with}=    Evaluate    [d.endswith(', opens the pull request') for d in $dots].index(True)
    ${without}=    Evaluate    1 - $with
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

Log File Should Say
    [Arguments]    ${file}    ${words}
    ${said}=    Get File    ${file}
    Should Contain    ${said}    ${words}

A Row Opens
    [Arguments]    ${list}    ${row}    ${name}    @{words}
    ${pid}=    Open iPhone At    ${list}
    Choose iPhone Row    ${pid}    ${row}
    iPhone Should Say    ${name}    @{words}
