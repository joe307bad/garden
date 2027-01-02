*** Settings ***
Documentation     Merged tickets together as a release: .garden/plans/aggz5-releases-page.md. A small shop merges tickets into
...               its main branch, its release is tested in real runs, and people make it and read it in both apps.
Resource          steps/garden.resource
Library           steps/screen.py
Library           steps/releasing.py
Suite Setup       Prepare
Suite Teardown    Put Devices Away

*** Variables ***
${WORK}           ${ROOT}/target/releases
${OPEN}           ${ROOT}/target/open/Garden.app
${PHONE_APP}      ${ROOT}/target/phone/Garden.app

*** Test Cases ***
On a Mac, the newest release comes first, with whether it is ready
    [Tags]    case:garden/releases/page    AC-1
    Two Releases
    Page Shows    mac    releases    release-mac-list    1.1.0    1.0.0    Out since    Not ready

On an iPhone, the newest release comes first, with whether it is ready
    [Tags]    case:garden/releases/page    AC-1
    Two Releases
    Page Shows    phone    releases    release-phone-list    1.1.0    1.0.0    Out since    Not ready

An agent makes a release of the merged tickets that are in none
    [Tags]    case:garden/releases/make    AC-2
    Begin With    merged
    All Releases Say    2 merged tickets are in no release yet
    An Agent Makes A Release    1.0.0    Card    Receipt    not: Refund    Nothing is published
    Another Ticket Is Merged    Gift
    An Agent Makes A Release    1.1.0    Gift    not: Card    not: Receipt
    An Agent Makes A Release    1.2.0    already    tickets=Card    refused=yes
    # One that was a mistake can go, and its tickets are free again.
    An Agent Removes A Release    1.1.0
    An Agent Makes A Release    1.2.0    Gift

In the Mac app, a person makes a release, and takes tickets out and in
    [Tags]    case:garden/releases/make    AC-2
    A Person Does All Of It    mac

In the iPhone app, a person makes a release, and takes tickets out and in
    [Tags]    case:garden/releases/make    AC-2
    A Person Does All Of It    phone

A ticket that isn't merged keeps a release from being ready, by name
    [Tags]    case:garden/releases/unmerged    AC-3
    Begin With    merged
    An Agent Makes A Release    1.0.0    tickets=Card,Refund
    The Release Says    1.0.0    not ready    refund    isn't merged
    Page Shows    mac    releases/shop/1.0.0    release-mac-unmerged    Not ready    isn't merged

A release is tested only at a commit of the main branch that has every ticket
    [Tags]    case:garden/releases/commit    AC-4
    Begin With    merged
    ${before}=    Main Is At
    Another Ticket Is Merged    Late
    An Agent Makes A Release    1.0.0    Late
    No Turn For    1.0.0    Late    which isn't in there    No turn was taken    commit=${before}
    No Turn For    1.0.0    isn't in the main branch    commit=refund
    # What was refused changes nothing.
    The Release Says    1.0.0    no commit was tested yet
    ${now}=    Main Is At
    ${told}    ${ran}=    The Release Is Tested    1.0.0
    Should Contain    ${told}    ${now}
    Page Shows    mac    releases/shop/1.0.0    release-mac-commit    2 of 2 tests passed    Merge Late    Only results at this commit count

All regression tests and benchmarks run in one turn, and the page follows them
    [Tags]    case:garden/releases/suite    AC-5
    Begin With    merged
    An Agent Makes A Release    1.0.0
    ${told}    ${ran}=    The Release Is Tested    1.0.0
    Should Be Equal    ${ran}    ${{['Somebody pays', 'Somebody gets a receipt', 'Paying is quick']}}
    Begin With    merged
    An Agent Makes A Release    1.0.0
    Page Shows A Run    mac    1.0.0
    Begin With    merged
    An Agent Makes A Release    1.0.0
    Page Shows A Run    phone    1.0.0

Results at another commit don't count, and what passed isn't run again
    [Tags]    case:garden/releases/counts    AC-6
    Begin With    merged
    The Shop Is Measured    joes-mac    80    benchmarks=with
    A Commit    Something else
    An Agent Makes A Release    1.0.0
    ${told}    ${ran}=    The Release Is Tested    1.0.0    pays=no
    Length Should Be    ${ran}    3
    ${told}    ${ran}=    The Release Is Tested    1.0.0
    Should Be Equal    ${ran}    ${{['Somebody pays']}}
    The Release Says    1.0.0    2 of 2 tests passed    1.0.0: ready
    Page Shows    mac    releases/shop/1.0.0    release-mac-counts    Ready    2 of 2 tests passed    Only results at this commit count
    # With another commit, nothing that ran before counts, and the page says that they have to run again.
    A Commit    One more thing
    A Turn Ends Without Tests    1.0.0
    The Release Says    1.0.0    not ready    2 tests haven't run at
    Page Shows    mac    releases/shop/1.0.0    release-mac-moved    Not ready    2 tests haven't run at    One more thing    0 of 2 tests passed

What failed is listed, and each benchmark with its range and the number before it
    [Tags]    case:garden/releases/report    AC-7
    Two Releases
    Require It In    Gift
    The Release Is Tested    1.1.0    pays=no    took=130
    The Release Says    1.1.0    failed: \u201cSomebody pays\u201d    the till is stuck    130 ms    out of range    at most 100 ms    in release 1.0.0: 80 ms
    Page Shows    mac    releases/shop/1.1.0    release-mac-failed    Somebody pays    the till is stuck    130 ms, out of range    80 ms in release 1.0.0
    Page Shows    phone    releases/shop/1.1.0    release-phone-failed    Not ready    Somebody pays

A release is ready once everything passed and what it requires is in range
    [Tags]    case:garden/releases/ready    AC-8
    Begin With    merged
    Require It In    Card
    An Agent Makes A Release    1.0.0    not ready
    The Release Is Out    1.0.0    isn't ready    refused=yes
    The Release Is Tested    1.0.0    took=130
    The Release Says    1.0.0    not ready    is required    out of range
    A Commit    Quicker
    The Release Is Tested    1.0.0    took=90
    The Release Says    1.0.0    1.0.0: ready
    Page Shows    mac    releases/shop/1.0.0    release-mac-ready    Ready    90 ms, in range

A release that is out shows when and where, and no longer changes
    [Tags]    case:garden/releases/out    AC-9
    Begin With    merged
    An Agent Makes A Release    1.0.0
    The Release Is Tested    1.0.0
    ${r}=    A Person Changes It    mac    1.0.0    out    typed=https://example.com/shop    page=/out
    Should Be True    $r['out'] and $r['links'] == ['https://example.com/shop']
    The Release Says    1.0.0    out since    https://example.com/shop
    An Agent Makes A Release    1.0.0    no longer changes    tickets=Card    refused=yes
    No Turn For    1.0.0    is out already
    The Shop Is Measured    joes-mac    500    benchmarks=with
    The Release Says    1.0.0    2 of 2 tests passed    80 ms    not: 500 ms
    Page Shows    phone    releases/shop/1.0.0    release-phone-out    Out since    example.com/shop

A ticket's page says which release it is in
    [Tags]    case:garden/releases/ticket    AC-10
    Begin With    merged
    An Agent Makes A Release    1.0.0
    Page Shows    mac    track/TICKET    release-mac-ticket    Release    Shop 1.0.0
    Page Shows    phone    track/TICKET    release-phone-ticket    Shop 1.0.0

*** Keywords ***
Prepare
    Build Garden
    Needs A Mac
    Stay Behind
    IF    not $APPS_BUILT    In The Checkout    sh    ${STEPS}/apps.sh
    Make A Shop With Merged Tickets    ${WORK}

Two Releases
    Begin With    merged
    An Agent Makes A Release    1.0.0
    The Release Is Tested    1.0.0
    The Release Is Out    1.0.0    is out
    Another Ticket Is Merged    Gift
    An Agent Makes A Release    1.1.0

A Person Does All Of It
    [Arguments]    ${kind}
    Begin With    merged
    A Person Makes A Release    ${kind}    1.0.0
    ${r}=    A Person Changes It    ${kind}    1.0.0    without    Receipt
    Length Should Be    ${r}[tickets]    1
    ${r}=    A Person Changes It    ${kind}    1.0.0    with    Receipt
    Length Should Be    ${r}[tickets]    2
    ${r}=    A Person Changes It    ${kind}    1.0.0    about    typed=Paying is quicker    page=/about
    Should Be Equal    ${r}[about]    Paying is quicker
