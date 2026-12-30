*** Settings ***
Documentation     A server on any machine, and agents and apps that reach it: .garden/plans/kyu94-cloud-mcp.md.
Resource          steps/garden.resource
Library           steps/session.py
Library           steps/screen.py
Library           steps/teamwork.py
Library           steps/clean_machine.py
Suite Setup       Build Garden
Suite Teardown    Run Keywords    End Clean Machines    AND    End Teamwork    AND    Delete Iphone
Test Teardown     End The Test

*** Variables ***
${APPS_BUILT}     ${False}
${LINUX_BUILT}    ${False}

*** Test Cases ***
Agents reach the server over HTTPS, and refuse one that nobody vouches for
    [Documentation]    With a real Postgres, and curl to agree that it is HTTPS.
    [Tags]    case:garden/server/https
    Build The Server
    ${said}=    Check    secure.sh    agents
    Picture Of    Agents reach the server over HTTPS, and refuse one that nobody vouches for    https    What each of them was told    ${said}

The iPhone app reaches the server over HTTPS
    [Tags]    case:garden/server/phone
    Needs A Mac
    Build The Server
    In The Checkout    sh    ${STEPS}/apps.sh
    Check    secure.sh    phone    target/phone/Garden.app    com.joebad.garden    target/shots
    Log    <img src="${ROOT}/target/shots/garden-phone-https.png" width="300">    html=yes

An agent on Windows plans work with garden mcp
    [Documentation]    Not proven at this version: it needs a Windows machine. See .garden/plans/dzeki-windows-and-internet.md.
    [Tags]    case:garden/elsewhere/windows    windows
    ${system}=    Evaluate    platform.system()    modules=platform
    Skip If    $system != 'Windows'    needs a Windows machine
    ${work}=    Normalize Path    ${OUTPUT DIR}/shop
    Create Directory    ${work}
    Set Environment Variable    GARDEN_DB    ${work}${/}garden.db
    ${said}=    Ask Garden    ${work}    save_app {"id":"shop","name":"Shop"}
    ...    save_scenario {"app":"shop","id":"buy","name":"Buy","cases":[{"id":"pay","name":"Pay"}]}
    ...    save_ticket {"id":"go","name":"It sells","app":"shop","criteria":["People can pay"],"cases":["shop/buy/pay"]}
    Log    ${said}
    # Another session, and people at a terminal, find what the first one kept.
    ${said}=    Ask Garden    ${work}    show {"path":"shop"}    show_ticket {"ticket":"go"}
    Log    ${said}
    Should Contain    ${said}    Buy (shop/buy)
    Should Contain    ${said}    AC-1: People can pay
    ${r}=    Run Process    garden    status    stderr=STDOUT    timeout=30s
    Log    ${r.stdout}
    Should Contain    ${r.stdout}    Shop (shop): 1 use cases
    ${found}=    Run Process    garden    ticket    go    stderr=STDOUT    timeout=30s
    ${system}=    Evaluate    platform.platform()    modules=platform
    Picture Of    An agent on Windows plans work with garden mcp    windows    The machine    ${system}
    ...    garden status, after an agent saved an application, a use case and a ticket    ${r.stdout}    garden ticket go    ${found.stdout}

The apps connect with an address and a sign-in, and no key
    [Documentation]    The Mac app is asked to trust a certificate that the server made itself.
    [Tags]    case:garden/server/sign-in
    Needs The Apps
    The Mac App Signs In With An Address
    The Iphone App Signs In With An Address    ${ROOT}/target/phone/Garden.app    com.joebad.garden

A new cloud machine gives a link, and goes on once somebody has signed in with it
    [Tags]    case:garden/server/link
    Needs Java
    A Cloud Machine Gives A Link

A sign-in goes on when the server answers badly for a moment
    [Tags]    case:garden/server/link
    Needs Java
    A Sign In Survives Answers That Fail

A first sign-in gives a person a team of their own, which others can't see into
    [Tags]    case:garden/server/first
    Needs Java
    A First Sign In Is A Team Of Ones Own

Changing the server asks first, then leaves nothing of the old one
    [Tags]    case:garden/server/change
    Needs The Apps
    Changing The Server Asks First

What an agent does shows in both apps within 10 seconds
    [Tags]    case:garden/server/news
    Needs The Apps
    An Agents Work Shows In Both Apps    ${ROOT}/target/phone/Garden.app    com.joebad.garden

A machine that was signed out is refused, and the others keep working
    [Tags]    case:garden/server/signed-out
    Needs The Apps
    A Machine That Was Signed Out Is Refused

With the server down, work goes on and is sent later
    [Tags]    case:garden/server/away
    Needs Java
    Work Goes On While The Server Is Away

One script on a clean machine with Docker starts Garden and Keycloak, ready to sign in
    [Tags]    case:garden/server/script
    Needs A Clean Machine
    The Script Starts Everything

Running the script again updates the server and keeps its data
    [Documentation]    Also a backup, everything removed, and the backup put back.
    [Tags]    case:garden/server/again
    Needs A Clean Machine
    Running It Again Keeps Everything

The site's instructions are enough to host Garden
    [Documentation]    Runs each command of site/docs/garden/host.mdx on a clean machine.
    [Tags]    case:garden/server/guide
    Needs A Clean Machine
    The Guide Is Enough

One downloaded file runs the server on a clean Linux machine
    [Tags]    case:garden/server/file
    Needs Java
    Needs A Clean Machine
    One File Is A Server

The server starts again by itself, with nothing lost
    [Documentation]    After its process is killed, and after the machine restarts.
    [Tags]    case:garden/server/restart
    Needs Java
    Needs A Clean Machine
    It Starts Again By Itself

The same setup works over a private network
    [Tags]    case:garden/server/networks
    Needs A Clean Machine
    The Same Setup On A Private Network

One downloaded file runs the server on Windows, which starts it again by itself
    [Documentation]    Not proven at this version: it needs a Windows machine. See .garden/plans/dzeki-windows-and-internet.md.
    [Tags]    case:garden/elsewhere/windows-file    case:garden/elsewhere/windows-restart    windows
    ${system}=    Evaluate    platform.system()    modules=platform
    Skip If    $system != 'Windows'    needs a Windows machine
    One File Is A Server On Windows

*** Keywords ***
Needs A Clean Machine
    [Documentation]    Built once: the file that a Linux machine would download.
    Needs Docker
    IF    $LINUX_BUILT    RETURN
    IF    $BUILD == 'yes'    In The Checkout    sh    garden/linux.sh
    Set Suite Variable    $LINUX_BUILT    ${True}

Needs Java
    [Documentation]    Keycloak runs on it.
    ${system}=    Evaluate    platform.system()    modules=platform
    IF    $system == 'Darwin'
        ${r}=    Run Process    /usr/libexec/java_home    -v    21+
    ELSE
        ${r}=    Run Process    java    -version
    END
    Skip If    ${r.rc} != 0    needs Java 21, for Keycloak

Needs The Apps
    [Documentation]    Builds them once. The Mac app stays behind everything else, and no key is pressed.
    Needs A Mac
    Needs Java
    Stay Behind
    IF    $APPS_BUILT    RETURN
    In The Checkout    sh    ${STEPS}/apps.sh
    Set Suite Variable    $APPS_BUILT    ${True}

Build The Server
    IF    $BUILD != 'yes'    RETURN
    In The Checkout    blood    build    sync.service.main    -o    target/bin/sync-service
