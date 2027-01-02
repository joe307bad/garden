*** Settings ***
Documentation     Where an agent works, and what a running test is for: real turns and real runs of Robot whose tests wait until
...               they are let go on. The Mac app is on the agent's Mac, and the iPhone hears of it through a server.
...               No agent ever calls `start_work`.
Resource          steps/garden.resource
Library           steps/screen.py
Library           steps/rows.py
Library           steps/dots.py
Library           steps/origins.py
Library           steps/atwork.py
Suite Setup       Prepare
Suite Teardown    Put Away
Test Teardown     Leave Everything

*** Variables ***
${WORK}           ${ROOT}/target/working
${OPEN}           ${ROOT}/target/open/Garden.app
${PHONE}          ${ROOT}/target/phone/Garden.app
${ID}             com.joebad.garden
${APPS_BUILT}     no
${PAYS}           shop/sell/pay\#results

*** Test Cases ***
On a Mac, a dot turns for every ticket that needs the use case running now
    [Documentation]    Two runs at once in one turn, which is for no ticket. The ticket that is through every gate stays still.
    [Tags]    case:garden/work/turns    AC-1
    Open The Mac App At    track
    Dots Turn For    mac
    An Agent Takes A Turn
    Robot Runs    The till opens
    Dots Turn For    mac    Lock the drawer
    A Dot Should Turn    ${MAC}    working-mac-one    15
    Robot Runs    A card is taken
    Dots Turn For    mac    Lock the drawer    Pay by card    Sell everything
    Let Go On    The till opens
    Dots Turn For    mac    Pay by card    Sell everything
    Mac Window Should Say    ${MAC}    working-mac-track    Pay by card    Sell everything

On an iPhone, a dot turns for every ticket that needs the use case running now
    [Tags]    case:garden/work/turns    AC-1
    Look Into The iPhone At    track
    Dots Turn For    iphone
    An Agent Takes A Turn
    Robot Runs    The till opens
    Dots Turn For    iphone    Lock the drawer
    A Dot Should Turn    iphone    working-iphone-one    15
    Robot Runs    A card is taken
    Dots Turn For    iphone    Lock the drawer    Pay by card    Sell everything
    Let Go On    The till opens
    Dots Turn For    iphone    Pay by card    Sell everything
    iPhone Should Say    working-iphone-track    Pay by card    Sell everything

A ticket whose turn an agent holds shows it in both apps, also between two tests
    [Documentation]    Before the first run, between two, and until the turn ends.
    [Tags]    case:garden/work/held    AC-2
    Open The Mac App At    track
    Look Into The iPhone At    track
    An Agent Takes A Turn    show-the-shelf
    Dots Turn For    mac    Show the shelf
    Dots Turn For    iphone    Show the shelf
    Robot Runs    The shelf is listed
    Dots Turn For    mac    Lock the drawer    Sell everything    Show the shelf
    Let Go On    The shelf is listed
    Every Run Has Ended
    Dots Turn For    mac    Show the shelf
    # Longer than a Garden takes to say again that it is there.
    Dots Go On Turning For    mac    25    Show the shelf
    Dots Turn For    iphone    Show the shelf
    The Agent Ends Its Turn
    Dots Turn For    mac    within=10
    Dots Turn For    iphone    within=10

On a Mac, a running use case names the tickets and gates it counts for, and leads to each
    [Tags]    case:garden/work/counts    AC-3
    An Agent Takes A Turn
    Robot Runs    A card is taken
    Open The Mac App At    ${PAYS}
    Mac Window Should Say    ${MAC}    working-mac-counts    Counts Towards    Pay by card    Sell everything    Scenario passed    gates not green yet    without=Show the shelf
    Press On Mac    Pay by card
    Mac Window Should Say    ${MAC}    working-mac-to-ticket    Pay by card    Tested Now    It works

On an iPhone, a running use case names the tickets and gates it counts for, and leads to each
    [Tags]    case:garden/work/counts    AC-3
    An Agent Takes A Turn
    Robot Runs    A card is taken
    Look Into The iPhone At    ${PAYS}
    iPhone Says Somewhere    Counts Towards    Scenario passed    gates not green yet
    Press On iPhone    Sell everything
    iPhone Should Say    working-iphone-to-ticket    Sell everything

A ticket's page says how many of its tests in the runs have passed, are running and are to come
    [Documentation]    Of two runs at once, in both apps.
    [Tags]    case:garden/work/share    AC-4
    An Agent Takes A Turn
    Robot Runs    A card is taken    A receipt is printed    A refund is given
    Robot Runs    The shelf is listed    The till opens
    Open The Mac App At    track/sell-everything
    Mac Window Should Say    ${MAC}    working-mac-share-first    0 passed, 2 running, 2 to come
    Let Go On    A card is taken
    Mac Window Should Say    ${MAC}    working-mac-share    1 passed, 2 running, 1 to come
    Look Into The iPhone At    track/sell-everything
    iPhone Says Somewhere    1 passed, 2 running, 1 to come
    Let Go On    The shelf is listed    A receipt is printed
    iPhone Says Somewhere    3 passed, 1 running, 0 to come
    iPhone Should Say    working-iphone-share    Sell everything

A run for no ticket says so, and shows which tickets it can turn green
    [Documentation]    Not the one that is green already, nor one that none of its tests is for.
    [Tags]    case:garden/work/unbound    AC-5
    An Agent Takes A Turn
    Robot Runs    A card is taken    The till opens
    Open The Mac App At    ${PAYS}
    Show On Mac    This Run
    Mac Window Should Say    ${MAC}    working-mac-unbound    This run is for no ticket    Tickets This Run Can Turn Green    Lock the drawer    Pay by card    without=Open the till
    Look Into The iPhone At    ${PAYS}
    iPhone Says Somewhere    This run is for no ticket.    Tickets This Run Can Turn Green    Lock the drawer
    Everybody Goes Home
    An Agent Takes A Turn    pay-by-card
    Robot Runs    A card is taken
    Show On Mac    This Run
    Mac Window Should Say    ${MAC}    working-mac-bound    This Run    Pay by card    without=This run is for no ticket

The pulsing icon opens what is running, with its agent, machine, branch and commit
    [Tags]    case:garden/work/icon    AC-6
    An Agent Takes A Turn
    Robot Runs    A card is taken
    Open The Mac App At    track
    Dots Turn For    mac    Pay by card    Sell everything
    Click Mac Tool    Shop Tests Running
    Mac Window Should Say    ${MAC}    working-mac-icon    Running now    Claude    joes-mac    main    ${COMMIT}
    Look Into The iPhone At    track
    Press On iPhone    Shop Tests Running
    iPhone Says Somewhere    Claude    joes-mac    main    ${COMMIT}
    iPhone Should Say    working-iphone-icon    Somebody pays

Everything stands still within ten seconds of the end of a run, or of its agent
    [Documentation]    A run that ends, one that is killed, and an agent whose whole session is killed, so that none can say so.
    [Tags]    case:garden/work/over    AC-7
    Open The Mac App At    track
    Look Into The iPhone At    track
    FOR    ${how}    IN    ends    run    agent
        An Agent Takes A Turn    ${{'pay-by-card' if $how == 'agent' else ''}}
        Robot Runs    A card is taken
        Dots Turn For    mac    Pay by card    Sell everything
        Dots Turn For    iphone    Pay by card    Sell everything
        IF    $how == 'ends'
            Let Go On    A card is taken
            Every Run Has Ended
            ${since}=    Evaluate    time.time()
        ELSE
            ${since}=    Something Is Killed    ${how}
        END
        Dots Turn For    mac    within=10
        Dots Turn For    iphone    within=10
        All Was Still By    ${since}    10
        Nothing Should Turn    ${MAC}    5
        Nothing Should Turn    iphone    5
        Everybody Goes Home
    END
    Mac Window Should Say    ${MAC}    working-mac-still    Pay by card

*** Keywords ***
Prepare
    Needs A Mac
    Stay Behind
    Build Garden
    IF    $APPS_BUILT != 'True'    In The Checkout    sh    ${STEPS}/apps.sh
    ${commit}=    Make A Shop That Waits    ${WORK}
    Set Suite Variable    ${COMMIT}    ${commit}
    ${own}=    Share It With An iPhone
    Start iPhone    ${PHONE}    ${ID}    ${own}

Open The Mac App At
    [Arguments]    ${place}
    ${app}=    Start Process    ${OPEN}/Contents/MacOS/Garden    --show    ${place}    env:GARDEN_DB=${WORK}/garden.db
    Set Test Variable    ${MAC}    ${app.pid}
    Mac Window Should Say    ${app.pid}    working-opened    Apps
    Reach Into App    ${app.pid}

Leave Everything
    Everybody Goes Home
    Stop Looking In
    ${mac}=    Get Variable Value    ${MAC}    ${0}
    IF    ${mac}    Close Mac App    ${mac}

Put Away
    Stop Looking In
    Delete iPhone
    Stop Sharing
