*** Settings ***
Documentation     Where things are on the iPhone app's screen: tickets whose dots stand in columns, parts on one line, and
...               nothing that jumps when something is pressed. Measured in the app itself, in a simulator.
Resource          steps/garden.resource
Library           steps/screen.py
Library           steps/rows.py
Suite Setup       Prepare
Suite Teardown    Put Away
Test Teardown     Stop Looking In

*** Variables ***
${DB}             ${ROOT}/target/rows/garden.db
${PHONE}          ${ROOT}/target/phone/Garden.app
${ID}             com.joebad.garden
${APPS_BUILT}     no
# From garden/app/screens.blood: a use case with its first part.
${PAY}            shop/buy/pay

*** Test Cases ***
A ticket in Track has its title over two lines at most, and its ID and dots on the line below
    [Documentation]    A longer title ends with an ellipsis. Nothing stands beside it.
    [Tags]    case:garden/iphone/rows    AC-1    AC-2
    FOR    ${text}    IN    extra-small    large    extra-extra-extra-large
        Look Into The iPhone At    track    ${text}
        Every Title Takes Two Lines At Most
        Below Each Title Are Its ID And Its Dots
        iPhone Should Say    rows-${text}    Track    It sells
    END

The dots of all tickets stand in the same columns
    [Documentation]    Also those of a ticket whose last dot opens its pull request, which is pressed by itself.
    [Tags]    case:garden/iphone/rows    AC-3
    FOR    ${text}    IN    extra-small    large    extra-extra-extra-large    accessibility-extra-extra-extra-large
        Look Into The iPhone At    track    ${text}
        The Dots Stand In Columns
    END
    iPhone Should Say    rows-largest    Track

A finger on the last dot opens the pull request, and anywhere else on the line the ticket
    [Tags]    case:garden/iphone/rows    AC-4
    FOR    ${where}    IN    title    id    first dot
        Anywhere Else The Ticket Opens    track    ${where}
    END
    Look Into The iPhone At    track
    A Finger Near The Dot Opens The Pull Request

Folding an app's tickets turns its arrow and moves nothing else on that line
    [Tags]    case:garden/iphone/fold    AC-5
    FOR    ${text}    IN    extra-small    large    accessibility-extra-extra-extra-large
        Look Into The iPhone At    track    ${text}
        Folding Moves Only The Arrow    Shop
        iPhone Should Say    fold-${text}    Shop
    END

The parts of a use case are one line of links, with the open one in sight
    [Documentation]    Opened at the last part, the line is slid to it.
    [Tags]    case:garden/iphone/parts    AC-6    AC-7
    Look Into The iPhone At    ${PAY}
    The Parts Are One Line Of Links    Details    Scenario    Tickets    Dependencies    Setup Tasks    Verification Tasks    Results
    The Part That Shows Is    Details
    iPhone Should Say    parts-details    Details    Scenario    Tickets
    Choose    Parts: Tickets
    The Part That Shows Is    Tickets
    Look Into The iPhone At    ${PAY}#results
    The Part That Shows Is    Results
    iPhone Should Say    parts-results    Results
    Choose    Parts: Verification Tasks
    The Part That Shows Is    Verification Tasks

Choosing a sort or a filter leaves its line where it was slid to, and every button in its place
    [Tags]    case:garden/iphone/slides    AC-8
    Look Into The iPhone At    track
    Nothing Stands Apart    Sort by    Tickets: Added
    Slide To    Tickets: Name    190
    iPhone Should Say    slides-before    Name    Progress
    Choosing Moves Nothing    Tickets: Name    Tickets: Name    Tickets: Progress    Tickets: Added
    iPhone Should Say    slides-after    Name    Progress
    Slide To    Tickets: Merged    30
    Choosing Moves Nothing    Tickets: Not All Green    Tickets: Not All Green

*** Keywords ***
Prepare
    Needs A Mac
    Stay Behind
    Build Garden
    IF    $APPS_BUILT != 'True'    In The Checkout    sh    ${STEPS}/apps.sh
    Create Directory    ${ROOT}/target/rows
    In The Checkout    sh    ${STEPS}/demo.sh    ${DB}
    Make Tickets For Rows    ${DB}
    Start iPhone    ${PHONE}    ${ID}    ${DB}

Put Away
    Stop Looking In
    Delete iPhone
