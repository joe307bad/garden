*** Settings ***
Documentation     Screenshots and recordings that people and agents put on a ticket. Files are given to the apps as the system's panels,
...               the pointer and the clipboard would, so nobody's screen or keyboard is taken. Needs a Mac with Xcode 26.
Resource          steps/garden.resource
Library           steps/screen.py
Library           steps/attach.py
Suite Setup       Build The Apps
Test Teardown     Nothing Is Attached Any More

*** Test Cases ***
On a Mac, files that are chosen, dropped or pasted are on the ticket
    [Documentation]    What a ticket can't have is refused with why, and what works.
    [Tags]    case:garden/attachments/mac    AC-1    AC-4
    Files Come From A Panel The Pointer And The Clipboard

On an iPhone, files come from Photos or from Files
    [Tags]    case:garden/attachments/phone    AC-2
    An iPhone Offers Photos And Files

On a Mac, files chosen together are on the ticket in the order in which they were chosen
    [Documentation]    Also those from before, whose times have other numbers of digits.
    [Tags]    case:garden/attachments/mac    AC-1    AC-2
    Files Chosen Together Stay In Order    mac

On an iPhone, files chosen together in Files are on the ticket in the order in which they were chosen
    [Documentation]    Also those from before, whose times have other numbers of digits.
    [Tags]    case:garden/attachments/phone    AC-1    AC-2
    Files Chosen Together Stay In Order    phone

On a Mac, a picture opens large, a recording plays, and a note can be changed
    [Tags]    case:garden/attachments/shown    AC-5    AC-6    AC-14
    Every Attachment Opens And Keeps A Note    mac

On an iPhone, a picture opens large, a recording plays, and a note can be changed
    [Tags]    case:garden/attachments/shown    AC-5    AC-6    AC-14
    Every Attachment Opens And Keeps A Note    phone

An agent attaches files, and gets pictures, notes and stills of a recording
    [Tags]    case:garden/attachments/agents    AC-3    AC-4    AC-7    AC-8
    An Agent Attaches And Sees

An attachment waits for the network, shows how far it is, and goes from everywhere when it is removed
    [Tags]    case:garden/attachments/team    AC-9    AC-10    AC-11    AC-12
    They Reach The Team When They Can

On a Mac, an attachment that isn't sent is named before changing the server, signing out or another team deletes it
    [Documentation]    One that is attached after somebody agreed is asked about again.
    [Tags]    case:garden/attachments/unsent    AC-1    AC-2    AC-3    AC-4
    Nothing That Was Not Sent Goes Unasked    mac

On an iPhone, an attachment that isn't sent is named before changing the server, signing out or another team deletes it
    [Tags]    case:garden/attachments/unsent    AC-1    AC-2    AC-3    AC-4
    Nothing That Was Not Sent Goes Unasked    phone

*** Keywords ***
Build The Apps
    Needs A Mac
    Stay Behind
    Build Garden
    IF    $APPS_BUILT != 'True'    In The Checkout    sh    ${STEPS}/apps.sh
    Attachments Are Tried On    mac    ${ROOT}/target/open/Garden.app
    Attachments Are Tried On    phone    ${ROOT}/target/phone/Garden.app
