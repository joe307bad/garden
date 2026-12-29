*** Settings ***
Documentation     What the Robot tests of Vessel, Sync and Marrow share: a place in Docker with the
...               product in it, and running a command there. Nothing opens on the screen.
Library           Process

*** Variables ***
${ROOT}           ${CURDIR}/..
# `no` where linux.sh has built target/linux already, as in GitHub's checks.
${BUILD}          yes

*** Keywords ***
Open The Place
    [Arguments]    ${product}
    ${docker}=    Run Process    docker    info    stderr=STDOUT    timeout=20s
    Skip If    ${docker.rc} != 0    needs Docker, which isn't running here
    Set Suite Variable    ${PLACE}    .garden/${product}/place.sh
    IF    $BUILD == 'yes'    Must Work    .garden/linux.sh    ${product}
    ${out}=    Must Work    ${PLACE}    open
    Skip If    ': skipped' in $out    ${out}

Close The Place
    Run Process    sh    ${PLACE}    close    cwd=${ROOT}

Must Work
    [Arguments]    @{script}
    ${r}=    Run Process    sh    @{script}    cwd=${ROOT}    stderr=STDOUT    timeout=1800s
    Log    ${r.stdout}
    Should Be Equal As Integers    ${r.rc}    0    ${r.stdout}[-1500:]    values=False
    RETURN    ${r.stdout}

Run
    [Documentation]    Runs a shell command in the place. It must end with `code`, and print `says` somewhere.
    [Arguments]    ${command}    ${says}=${EMPTY}    ${code}=0
    ${r}=    Run Process    sh    ${PLACE}    run    ${command}    cwd=${ROOT}    timeout=900s
    Log    ${r.stdout}\n${r.stderr}
    # Docker's own trouble also ends with 1, which some tests expect of the command.
    Should Not Contain    ${r.stderr}    Error response from daemon
    Should Be Equal As Integers    ${r.rc}    ${code}    it ended with ${r.rc}, not ${code}: ${r.stderr}[-500:]    values=False
    Should Contain    ${r.stdout}    ${says}
