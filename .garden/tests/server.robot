*** Settings ***
Documentation     A server on any machine, and agents and apps that reach it: .garden/plans/kyu94-cloud-mcp.md.
Resource          steps/garden.resource
Library           steps/session.py
Suite Setup       Build Garden

*** Test Cases ***
Agents reach the server over HTTPS, and refuse one that nobody vouches for
    [Documentation]    With a real Postgres, and curl to agree that it is HTTPS.
    [Tags]    case:garden/server/https
    Build The Server
    Check    secure.sh    agents

The iPhone app reaches the server over HTTPS
    [Tags]    case:garden/server/phone
    Needs A Mac
    Build The Server
    In The Checkout    sh    ${STEPS}/apps.sh
    Check    secure.sh    phone    target/phone/Garden.app    com.joebad.garden    target/shots
    Log    <img src="${ROOT}/target/shots/garden-phone-https.png" width="300">    html=yes

An agent on Windows plans work with garden mcp
    [Documentation]    GitHub's Windows machine builds `garden` and runs this: .github/workflows/windows.yml.
    [Tags]    case:garden/server/windows    windows
    ${system}=    Evaluate    platform.system()    modules=platform
    Skip If    $system != 'Windows'    needs Windows; GitHub's checks run it there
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

*** Keywords ***
Build The Server
    IF    $BUILD != 'yes'    RETURN
    In The Checkout    blood    build    sync.service.main    -o    target/bin/sync-service
