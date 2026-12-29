*** Settings ***
Documentation     Machines of three systems, one server on the internet. GitHub's Linux machine runs the server and these
...               tests, its Linux and Windows machines and somebody's own Mac take part: .github/workflows/systems.yml.
Resource          steps/garden.resource
Library           steps/systems.py
Suite Setup       Everybody Takes Part

*** Variables ***
# Where the server is: the file that `steps/systems.py host` writes.
${ADDRESS}        ${EMPTY}

*** Test Cases ***
Agents on Linux, Windows and a Mac work with the same server
    [Tags]    case:garden/server/systems
    Three Systems Work With One Server

Agents on Linux and Windows each hand in a result with a screenshot
    [Tags]    case:garden/server/results
    Linux And Windows Handed In Pictures

The same setup works over the internet
    [Tags]    case:garden/server/networks
    The Server Is On The Internet

*** Keywords ***
Everybody Takes Part
    Skip If    $ADDRESS == ''    needs three machines: .github/workflows/systems.yml
    Wait For All Three Systems    ${ADDRESS}
