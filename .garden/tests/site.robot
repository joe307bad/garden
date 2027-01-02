*** Settings ***
Documentation     A static site with a timeline of chosen results and releases: `garden site`, as a person types it, with a shop
...               whose tests really ran. Nothing here leaves this Mac.
Resource          steps/garden.resource
Library           steps/screen.py
Library           steps/teamwork.py
Library           steps/timeline.py
Suite Setup       Prepare
Suite Teardown    Delete iPhone
Test Teardown     Stop Serving

*** Variables ***
${WORK}           ${ROOT}/target/site

*** Test Cases ***
A ticket's results become an entry, with its name, commit, tests, screenshots and videos
    [Tags]    case:garden/site/result    AC-1
    ${said}=    A Result Becomes An Entry    one    ${COMMIT}
    A Failed Test Says So    one
    A Ticket Without Results Is Refused    one
    A Video That Is Missing Can Be Left Out    one-less
    ${at}=    Serve    one
    Picture In Chrome    ${at}/index.html    site-result-timeline    1100    900
    ${entry}=    Newest Of    one    card
    Picture In Chrome    ${at}/entries/${entry}/    site-result    1100    1500

A release is on the same timeline, with its version, notes and downloads
    [Tags]    case:garden/site/release    AC-2
    Publish    two    --ticket    card
    A Release Becomes An Entry    two
    ${at}=    Serve    two
    The Timeline Is    ${at}    The Shop 1.2.0    People can pay by card
    Two Versions Never Share An Address    two
    Picture In Chrome    ${at}/entries/shop-1-2-0/    site-release    1100    700

The newest entry is first, and each has an address of its own
    [Documentation]    A correction of the oldest moves nothing.
    [Tags]    case:garden/site/order    AC-3
    Publish    three    --ticket    card
    Publish    three    --ticket    shelf
    Publish    three    --release    2.0    --app    shop    --about    The second one.
    Publish    three    --ticket    card    --about    Corrected later.
    ${at}=    Serve    three
    The Timeline Is    ${at}    The Shop 2.0    See what is on the shelf    People can pay by card
    Picture In Chrome    ${at}/    site-timeline    1100    1300

The site is files alone, and works on a phone and on a computer
    [Documentation]    Chrome measures every page from a small phone's width to a wide window's. Safari on an iPhone shows it,
    ...                with a video's first moment, which has its time written in it.
    [Tags]    case:garden/site/static    AC-4
    Needs A Mac
    Publish    four    --name    The shop, as it grows    --ticket    shelf
    Publish    four    --release    3.0    --app    shop    --about    A release with-a-very-long-word-that-has-to-break-somewhere-or-it-sticks-out-of-a-narrow-screen.
    Publish    four    --ticket    card
    The Site Needs Nothing But Its Files    four
    ${at}=    Serve    four
    Chrome Shows It At    ${at}    four    320    393    768    1440
    Start An iPhone With Safari
    Safari Opens    ${at}/
    iPhone Should Say    site-iphone-timeline    The shop, as it grows    People can pay by card    2 of 2 tests passed
    ${entry}=    Newest Of    four    card
    Safari Opens    ${at}/entries/${entry}/
    iPhone Should Say    site-iphone-entry    People can pay by card    What was tested    00:00:00

Nothing is published by itself, and somebody sees first what will be public
    [Documentation]    Nothing of the machine, the agent, the branch, the plan or a failure's reason is in any file of the site.
    [Tags]    case:garden/site/chosen    AC-5
    ${said}=    A Draft Publishes Nothing    five
    Only What Was Chosen Is There    five
    Another Folder Is Left Alone
    Drafts Go When Somebody Signs Out    five
    Picture Of    What somebody sees before anything is public    site-draft    garden site draft FOLDER --ticket card    ${{$said.replace($WORK, '~')}}

An entry is corrected at its address, or taken down with its pictures and videos
    [Tags]    case:garden/site/correct    AC-6
    Publish    six    --ticket    card
    Publish    six    --ticket    shelf
    ${at}=    Serve    six
    ${corrected}=    A Correction Keeps Its Place    six    ${at}
    ${entry}=    Newest Of    six    card
    Picture In Chrome    ${at}/entries/${entry}/    site-corrected    1100    1000
    ${gone}=    An Entry Is Taken Down    six    ${at}
    The Timeline Is    ${at}    See what is on the shelf
    What Somebody Put There Stays    six
    What Stops Halfway Can Be Done Again    seven
    Picture Of    Correcting an entry, and taking it down    site-correct    The draft of a correction    ${{$corrected.replace($WORK, '~')}}    Taking it down    ${{$gone.replace($WORK, '~')}}

*** Keywords ***
Prepare
    Build Garden
    ${commit}=    Make A Shop With Results    ${WORK}
    Set Suite Variable    ${COMMIT}    ${commit}
