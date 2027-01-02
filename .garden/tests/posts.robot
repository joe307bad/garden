*** Settings ***
Documentation     Results and releases on the site: .garden/plans/p83r8-post-results.md and y82a2-posts-on-garden-site.md. The site, its
...               posts server and a Keycloak of their own run on this Mac alone. Every address, name and key in the shop is made up.
Resource          steps/garden.resource
Library           steps/screen.py
Library           steps/posting.py
Suite Setup       Prepare
Suite Teardown    Put Devices Away
Test Teardown     Stop Posts

*** Variables ***
${WORK}           ${ROOT}/target/posts
${OPEN}           ${ROOT}/target/open/Garden.app
# The site as it was before it had results.
${SITE_BEFORE}    1e16729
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

Posts are readable without scripts, and what somebody writes stays words
    [Tags]    case:garden/posts/readable    AC-8
    Serve Posts    readable
    Posts Are Readable Without Scripts

A refresh shows the newest posts of everybody who may publish
    [Tags]    case:garden/posts/newest    AC-9
    Serve Posts    newest
    A Refresh Shows The Newest Of Everybody

A post is corrected at its address, or taken down with its pictures and videos
    [Tags]    case:garden/posts/correct    AC-10
    Serve Posts    correct
    A Post Is Corrected And Taken Down
    What Was Kept Out Is Asked About Again

Only people who are let in can publish, and the server refuses everybody else
    [Tags]    case:garden/posts/people    AC-11
    Serve Posts    people
    Only Who Is Let In Publishes

The front page and docs stay at their addresses, and posts stay when the site is deployed again
    [Documentation]    The site's own image, run twice on this Mac. Nothing is deployed anywhere.
    [Tags]    case:garden/posts/lasting    AC-12
    Serve Posts    lasting
    Posts Outlive The Server
    The Site Is Deployed Again    ${SITE_BEFORE}

The list and each post look like the rest of the site
    [Documentation]    Beside a page of the docs in Chrome: header, links, letters and colours, in light and dark, at three widths.
    [Tags]    case:garden/posts/look    AC-1
    Serve Posts    look
    Posts Look Like The Site

Results and releases are in one list, newest first
    [Tags]    case:garden/posts/list    AC-2
    Serve Posts    list
    Results And Releases Are One List

Nothing of a post can be read without signing in, also not by its address
    [Tags]    case:garden/posts/closed    AC-3
    Serve Posts    closed
    Nothing Can Be Read Without Signing In

Somebody signs in and out on the site with their Garden account
    [Documentation]    In Chrome, on Keycloak's own page. Somebody who is taken off there is out, and nobody is let in while it is away.
    [Tags]    case:garden/posts/account    AC-4
    Serve Posts    account
    Somebody Signs In And Out On The Site

Whoever signs in from the Mac app can publish
    [Tags]    case:garden/posts/apps    AC-5
    Serve Posts    apps-mac
    Somebody Signs In And Publishes From    mac

Whoever signs in from the iPhone app can publish
    [Tags]    case:garden/posts/apps    AC-5
    Serve Posts    apps-phone
    Somebody Signs In And Publishes From    phone

A release that is out is posted from Garden
    [Tags]    case:garden/posts/release    AC-6
    Serve Posts    release
    ${id}=    A Release Is Posted From    mac
    The Release Can Be Read    ${id}
    Serve Posts    release-phone
    A Release Is Posted From    phone

People correct and take down their own posts, and nobody else's
    [Tags]    case:garden/posts/own    AC-7
    Serve Posts    own
    People Change Only Their Own

Results and releases are published only once each mark is decided and somebody looked through them
    [Tags]    case:garden/posts/checked    AC-8
    Serve Posts    checked
    Nothing Is Published Unchecked

There is one place for results and releases
    [Tags]    case:garden/posts/one    AC-9
    Serve Posts    one
    Garden Site Is Gone

What putting it online takes and costs is written down
    [Tags]    case:garden/posts/deploy    AC-10
    What A Deploy Needs Is Written Down

*** Keywords ***
Prepare
    Build Garden
    Needs The Apps
    Make A Shop With Private Things    ${WORK}
    Add A Release
    ${built}=    The Site Is Built
    Start The Site    ${built}

The Site Is Built
    [Documentation]    As `site/build.sh` does, without the pictures for shared links.
    In The Checkout    blood    build    site.main    -o    target/site-build
    Remove Directory    ${ROOT}/target/site-tests    recursive=True
    In The Checkout    target/site-build    target/site-tests    results
    ${at}=    Normalize Path    ${ROOT}/target/site-tests
    RETURN    ${at}
