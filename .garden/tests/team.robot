*** Settings ***
Documentation     Garden in a team, with a real hub. All but the last two need Docker and target/{bin/marrow,sync-service,marrow-init}
...               built for Linux; without Docker they are skipped.
Resource          steps/garden.resource
Suite Setup       Build Garden

*** Variables ***
# `vm` runs the hub in a virtual machine, not a container: robot --variable HUB:vm
${HUB}            container

*** Test Cases ***
A team's Gardens share what they know, and a stranger sees nothing
    [Tags]    case:garden/team/share
    Needs Docker
    Check    hub.sh    share

People sign in, and each sees only their own team
    [Tags]    case:garden/team/login
    Needs Docker
    Check    login.sh    ${HUB}

Nothing is lost while the hub is away or restarts
    [Tags]    case:garden/team/offline
    Needs Docker
    Check    hub.sh    offline

One file boots the hub on Marrow, and it loses nothing
    [Tags]    case:garden/team/marrow
    Needs Docker
    Check    marrow.sh    ${HUB}

The hub comes back after its machine restarts
    [Tags]    case:garden/team/early
    Needs Docker
    Check    hub.sh    early

A renamed application's code still builds
    [Tags]    case:garden/team/source
    In The Checkout    sh    tools/rename.sh    --check

The real apps join a team, sign in, and show what others add
    [Documentation]    The Mac app stays behind everything else, and no key is pressed. Needs Postgres and Java.
    [Tags]    case:garden/apps/phone    case:garden/team/login
    Needs A Mac
    Stay Behind
    In The Checkout    blood    build    sync.service.main    -o    target/bin/sync-service
    In The Checkout    sh    ${STEPS}/apps.sh
    Check    devices.sh    target/open/Garden.app    target/phone/Garden.app    com.joebad.garden    target/shots
