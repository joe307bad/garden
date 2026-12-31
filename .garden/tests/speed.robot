*** Settings ***
Documentation     How quick the apps are for a busy team, 200 tickets and 2,000 results, and what stays in its place while
...               news arrives. The apps press their own buttons: nothing here takes the pointer or the screen.
...               Needs a Mac with Xcode 26 that isn't busy with other work.
Resource          steps/garden.resource
Library           steps/speed.py
Suite Setup       Build The Apps
Suite Teardown    Put Devices Away

*** Test Cases ***
Every page of the Mac app shows within a tenth of a second
    [Tags]    case:garden/speed/mac
    Every Page Is Quick    mac    quiet    rounds=20

Every page of the iPhone app shows within a tenth of a second
    [Tags]    case:garden/speed/phone
    Every Page Is Quick    phone    quiet    rounds=20

On a Mac, Back to the end of 200 tickets shows within a tenth of a second
    [Tags]    case:garden/apps/scroll-mac    AC-7
    Back To The End Is Quick    mac    rounds=40

On an iPhone, Back to the end of 200 tickets shows within a tenth of a second
    [Tags]    case:garden/apps/scroll-phone    AC-7
    Back To The End Is Quick    phone    rounds=40

The Mac app is as quick with a server that takes 5 seconds to answer
    [Tags]    case:garden/speed/network
    Every Page Is Quick    mac    slow    rounds=20

The Mac app is as quick without a network
    [Tags]    case:garden/speed/network
    Every Page Is Quick    mac    none    rounds=20

The iPhone app is as quick with a server that takes 5 seconds to answer
    [Tags]    case:garden/speed/network
    Every Page Is Quick    phone    slow    rounds=20

The iPhone app is as quick without a network
    [Tags]    case:garden/speed/network
    Every Page Is Quick    phone    none    rounds=20

A page on a Mac opens before its pictures, and each appears when it arrives
    [Tags]    case:garden/speed/pictures
    Pictures Appear As They Arrive    mac

A page on an iPhone opens before its pictures, and each appears when it arrives
    [Tags]    case:garden/speed/pictures
    Pictures Appear As They Arrive    phone

A row, a dot and a fold on a Mac can be pressed as soon as they show
    [Tags]    case:garden/speed/mac
    Rows And Dots Lead Somewhere

News shows on a Mac within 10 seconds, and nobody loses their place
    [Tags]    case:garden/speed/place
    News Shows And Nobody Loses Their Place    mac

News shows on an iPhone within 10 seconds, and nobody loses their place
    [Tags]    case:garden/speed/place
    News Shows And Nobody Loses Their Place    phone

What is being written on a Mac stays while news arrives
    [Tags]    case:garden/speed/place
    News Leaves What Is Being Written Alone    mac

What is being written on an iPhone stays while news arrives
    [Tags]    case:garden/speed/place
    News Leaves What Is Being Written Alone    phone

*** Keywords ***
Build The Apps
    Needs A Mac
    Stay Behind
    Build Garden
    IF    $BUILD == 'yes'    In The Checkout    sh    ${STEPS}/apps.sh
    Garden Is On    mac    ${ROOT}/target/open/Garden.app
    Garden Is On    phone    ${ROOT}/target/phone/Garden.app
