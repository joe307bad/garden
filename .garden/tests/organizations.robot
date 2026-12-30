*** Settings ***
Documentation     Organizations, their teams, and the page to manage them: .garden/plans/kkhu9-organizations.md.
Resource          steps/garden.resource
Library           steps/screen.py
Library           steps/organizations.py
Suite Setup       Build Garden
Suite Teardown    Run Keywords    End Teamwork    AND    Delete Iphone
Test Teardown     End The Test

*** Test Cases ***
A first sign-in gives a person an organization with a team in it, and older teams keep everything
    [Tags]    case:garden/organizations/first    AC-1
    Needs Java
    A First Sign In Makes An Organization

People make organizations and teams in the app, and rename them
    [Tags]    case:garden/organizations/make    AC-2    apps
    Needs The Apps
    People Make Organizations In The App

Somebody invited by name is in the team once they accept
    [Tags]    case:garden/organizations/invite    AC-3    apps
    Needs The Apps
    Somebody Invited Is In Once They Accept

A device changes from team to team, and nothing of one is left in the other
    [Documentation]    While an agent and a sync go on on the same machine.
    [Tags]    case:garden/organizations/change    AC-4    apps
    Needs The Apps
    A Device Changes Its Team

Somebody taken out of a team is refused at once, and stays in their others
    [Tags]    case:garden/organizations/out    AC-5    apps
    Needs The Apps
    Somebody Taken Out Is Refused At Once

Only owners manage an organization, and it always has one
    [Tags]    case:garden/organizations/rights    AC-6    apps
    Needs The Apps
    Only Owners Manage

A deleted team is gone from the server
    [Tags]    case:garden/organizations/delete    AC-7    apps
    Needs The Apps
    A Deleted Team Is Gone

An agent's machine works in the team it was given
    [Tags]    case:garden/organizations/agent    AC-8
    Needs Java
    An Agent Works In The Team It Was Given

The Teams page works on a Mac and an iPhone
    [Documentation]    Every page of it is also checked against the guidelines, at three text sizes.
    [Tags]    case:garden/organizations/pages    AC-9    apps    iphone
    Needs The Apps
    The Teams Page Works On Both    ${ROOT}/target/phone/Garden.app    com.joebad.garden
