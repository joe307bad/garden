*** Settings ***
Documentation     Results that become posts: .garden/plans/p83r8-post-results.md. A posts server of its own runs on this Mac alone, and
...               every address, name and key in the shop is made up.
Resource          steps/garden.resource
Library           steps/screen.py
Library           steps/posting.py
Suite Setup       Prepare
Suite Teardown    Put Devices Away
Test Teardown     Stop Posts

*** Variables ***
${WORK}           ${ROOT}/target/posts
${OPEN}           ${ROOT}/target/open/Garden.app
${SITE}           https://github.com/joe307bad/garden
${SITE_COMMIT}    5053e9c
${PHONE_APP}      ${ROOT}/target/phone/Garden.app

*** Test Cases ***
A result becomes a preview from the Mac, the iPhone or an agent, and nothing is published
    [Documentation]    From a ticket's page on the Mac, from a use case's results on the iPhone, and with an agent's tool.
    [Tags]    case:garden/posts/promote    AC-1
    Serve Posts    promote
    A Result Becomes A Preview From    mac
    A Result Becomes A Preview From    phone
    A Result Becomes A Preview From    agent

A preview looks as the post will, and only people who may publish can open it
    [Tags]    case:garden/posts/preview    AC-2
    Serve Posts    preview
    Only Who May Publish Sees The Preview
    iPhone Opens The Preview In Safari

What may be private is marked, in texts, screenshots and recordings, with what it is and where
    [Tags]    case:garden/posts/marks    AC-3
    Serve Posts    marks
    Everything Private Is Marked
    What Nobody Can Check Is Said

Each mark is solved by changing, hiding, covering, leaving out or saying it is fine, and nothing hidden is published
    [Tags]    case:garden/posts/solve    AC-4
    Serve Posts    solve
    Each Mark Is Solved

An agent that is asked gets the whole post with its pictures, and its findings stand beside Garden's
    [Tags]    case:garden/posts/review    AC-5
    Serve Posts    review
    An Agent Reviews When Asked

Nothing is published while something is open, and what is published is what was last looked through
    [Tags]    case:garden/posts/seen    AC-6
    Serve Posts    seen
    Nothing Open Or Unseen Is Published

A person publishes in the app, or lets an agent publish that one post, and the post says who and when
    [Tags]    case:garden/posts/publish    AC-7
    Serve Posts    publish
    A Person Publishes Or Lets An Agent

The site is readable without scripts, and a shared link has a title and a picture
    [Tags]    case:garden/posts/readable    AC-8
    Serve Posts    readable
    The Site Is Readable Without Scripts

A refresh shows the newest posts of everybody who may publish
    [Tags]    case:garden/posts/newest    AC-9
    Serve Posts    newest
    A Refresh Shows The Newest Of Everybody

A post is corrected at its address, or taken down with its pictures and videos
    [Tags]    case:garden/posts/correct    AC-10
    Serve Posts    correct
    A Post Is Corrected And Taken Down
    What Was Kept Out Is Asked About Again

Only people who were let in can publish, and the server refuses everybody else
    [Tags]    case:garden/posts/people    AC-11
    Serve Posts    people
    Only Who Was Let In Publishes

The front page and docs stay at their addresses, and posts stay when the site is deployed again
    [Documentation]    The site's own image, run twice on this Mac. Nothing is deployed anywhere.
    [Tags]    case:garden/posts/lasting    AC-12
    Serve Posts    lasting
    Posts Outlive The Server
    The Site Is Deployed Again    ${SITE}    ${SITE_COMMIT}

*** Keywords ***
Prepare
    Build Garden
    Needs The Apps
    Make A Shop With Private Things    ${WORK}
