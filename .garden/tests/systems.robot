*** Settings ***
Documentation     A Mac and a Linux machine that work with one server at the same time. This Mac runs the server and one agent,
...               and a container is the Linux machine. They talk over a network that exists on this Mac alone: the server
...               listens to nothing else, and nothing here is reached from outside.
Resource          steps/garden.resource
Library           steps/systems.py
Suite Setup       Both Take Part
Suite Teardown    End Systems

*** Test Cases ***
Agents on Linux and a Mac work with the same server
    [Tags]    case:garden/server/systems
    Both Work With One Server

An agent on Linux and one on a Mac each hand in a result with a screenshot
    [Tags]    case:garden/server/results
    Both Handed In Pictures

Agents on Linux and a Mac attach pictures to a ticket, which only their team can see
    [Tags]    case:garden/attachments/agents    case:garden/attachments/team    AC-3    AC-13
    Both Attached Pictures For Their Team Alone

*** Keywords ***
Both Take Part
    Needs A Mac
    ${r}=    Run Process    docker    info    stderr=STDOUT    timeout=20s
    Skip If    ${r.rc} != 0    needs Docker, which isn't running here
    ${r}=    Run Process    /usr/libexec/java_home    -v    21+
    Skip If    ${r.rc} != 0    needs Java 21, for Keycloak
    Build Garden
    IF    $BUILD == 'yes'    In The Checkout    sh    garden/linux.sh
    A Mac And A Linux Machine Take Part
