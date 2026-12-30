*** Settings ***
Documentation     Garden in a team, with a real hub. All but the last two need Linux with Docker, and target/{bin/marrow,sync-service,marrow-init};
...               elsewhere they are skipped.
Resource          steps/garden.resource
Suite Setup       Build Garden

*** Variables ***
# `vm` runs the hub in a virtual machine, not a container: robot --variable HUB:vm
${HUB}            container

*** Test Cases ***
A team's Gardens share what they know, and a stranger sees nothing
    [Tags]    case:garden/team/share
    Needs Linux
    Check    hub.sh    share

People sign in, and each sees only their own team
    [Tags]    case:garden/team/login
    Needs Linux
    Check    login.sh    ${HUB}

Nothing is lost while the hub is away or restarts
    [Tags]    case:garden/team/offline
    Needs Linux
    Check    hub.sh    offline

One file boots the hub on Marrow, and it loses nothing
    [Tags]    case:garden/team/marrow
    Needs Linux
    Check    marrow.sh    ${HUB}

The hub comes back after its machine restarts
    [Tags]    case:garden/team/early
    Needs Linux
    Check    hub.sh    early

A renamed application's code still builds
    [Tags]    case:garden/team/source
    In The Checkout    sh    tools/rename.sh    --check

An agent's step shows in the open apps of its team within ten seconds, and goes away as soon
    [Documentation]    A Mac app and an iPhone app are open at Track, and an agent on another device speaks to its own
    ...                Garden. Needs Postgres and Java.
    [Tags]    case:garden/agents/working    AC-4    AC-6
    Needs A Mac
    Stay Behind
    In The Checkout    blood    build    sync.service.main    -o    target/bin/sync-service
    In The Checkout    sh    ${STEPS}/apps.sh
    Check    devices.sh    target/open/Garden.app    target/phone/Garden.app    com.joebad.garden    target/shots    working
    File Should Exist    ${ROOT}/target/shots/team-phone.log

A ticket marked as merged in one app leaves the list in the others within ten seconds
    [Documentation]    From the Mac to the iPhone and back, and later when the hub was away. Needs Postgres and Java.
    [Tags]    case:garden/team/merged
    Needs A Mac
    Stay Behind
    In The Checkout    blood    build    sync.service.main    -o    target/bin/sync-service
    In The Checkout    sh    ${STEPS}/apps.sh
    Check    devices.sh    target/open/Garden.app    target/phone/Garden.app    com.joebad.garden    target/shots    merged
    File Should Exist    ${ROOT}/target/shots/team-phone.log

The real apps join a team, sign in, and show what others add
    [Documentation]    The Mac app stays behind everything else, and no key is pressed. Needs Postgres and Java.
    [Tags]    case:garden/apps/phone    case:garden/team/login
    VAR    ${out}    ${EMPTY}
    Needs A Mac
    Stay Behind
    In The Checkout    blood    build    sync.service.main    -o    target/bin/sync-service
    In The Checkout    sh    ${STEPS}/apps.sh
    # A simulator can't write to /private/tmp, where agents keep their files; the iPhone app's log is there all the same.
    ${out}=    Evaluate    tempfile.mkdtemp(dir='/private/tmp')    modules=tempfile
    Check    devices.sh    target/open/Garden.app    target/phone/Garden.app    com.joebad.garden    ${out}
    File Should Exist    ${out}/team-phone.log
    Copy Files    ${out}/*.png    ${ROOT}/target/shots
    [Teardown]    Run Keyword If    $out    Remove Directory    ${out}    recursive=yes
