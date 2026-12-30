*** Settings ***
Documentation     What Garden's Robot tests share: building it, and running one of the scripts in this folder.
Library           Process
Library           OperatingSystem

*** Variables ***
${ROOT}           ${CURDIR}/../../..
${STEPS}          ${CURDIR}
# `no` where `garden` was built already and is on PATH, as in GitHub's Linux checks.
${BUILD}          yes

*** Keywords ***
Build Garden
    [Documentation]    Builds `garden` as it is in this checkout, and puts it first on PATH.
    IF    $BUILD != 'yes'    RETURN
    Create Directory    ${ROOT}/target/bin
    In The Checkout    blood    build    garden.cli.main    -o    target/bin/garden
    ${bin}=    Normalize Path    ${ROOT}/target/bin
    Set Environment Variable    PATH    ${bin}:%{PATH}

In The Checkout
    [Arguments]    @{command}    ${timeout}=900s
    ${r}=    Run Process    @{command}    cwd=${ROOT}    stderr=STDOUT    timeout=${timeout}
    Log    ${r.stdout}
    Should Be Equal As Integers    ${r.rc}    0    ${r.stdout}[-1500:]    values=False
    RETURN    ${r.stdout}

Check
    [Documentation]    Runs a script of this folder, which ends with "NAME: ok", or says that it was skipped and why.
    [Arguments]    ${script}    @{arguments}
    ${out}=    In The Checkout    sh    ${STEPS}/${script}    @{arguments}
    Skip If    ': skipped' in $out    ${out}
    Should Contain    ${out}    : ok
    RETURN    ${out}

Stay Behind
    [Documentation]    Mac windows open behind all others, and never take the keyboard: somebody may be working here.
    Set Environment Variable    PLASMA_BEHIND    1

Needs Linux
    [Documentation]    The hub is a Linux server on its machine's own network. A Mac's Docker, or an emulated
    ...                processor, can't stand in for that. GitHub's checks run these tests on every push.
    ${system}=    Run Process    uname    -sm
    Skip If    $system.stdout.strip() != 'Linux x86_64'    needs Linux on x86-64; GitHub's checks run it on every push
    ${r}=    Run Process    docker    info    stderr=STDOUT    timeout=20s
    Skip If    ${r.rc} != 0    needs Docker, which isn't running here

Needs A Mac
    ${system}=    Run Process    uname
    Skip If    $system.stdout.strip() != 'Darwin'    needs a Mac
