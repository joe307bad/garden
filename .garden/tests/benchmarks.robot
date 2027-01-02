*** Settings ***
Documentation     Use cases that measure something: .garden/plans/uezn9-benchmark-use-cases.md. A small shop says how long paying
...               took, in real runs on two machines, and people set the range in both apps.
Resource          steps/garden.resource
Library           steps/screen.py
Library           steps/dots.py
Library           steps/measuring.py
Suite Setup       Prepare
Suite Teardown    Put Devices Away

*** Variables ***
${WORK}           ${ROOT}/target/benchmarks
${OPEN}           ${ROOT}/target/open/Garden.app
${PHONE_APP}      ${ROOT}/target/phone/Garden.app
# A commit of Garden's own garden.toml with benchmarks in it.
${TOML_COMMIT}    b0affad0d88069ef0aaa7e8c782bd54c92cbfcbd

*** Test Cases ***
A use case becomes a benchmark in garden.toml, and keeps its range from the app
    [Tags]    case:garden/benchmarks/mark    AC-1
    Begin With    bare
    Gardens Own File Marks Benchmarks    ${TOML_COMMIT}

In the Mac app, a person makes a use case a benchmark and says what is fine
    [Tags]    case:garden/benchmarks/mark    AC-1
    Begin With    bare
    A Person Marks It In The App    mac

In the iPhone app, a person makes a use case a benchmark and says what is fine
    [Tags]    case:garden/benchmarks/mark    AC-1
    Begin With    bare
    A Person Marks It In The App    phone

A benchmark is optional: a ticket is done without it, and shows it
    [Tags]    case:garden/benchmarks/optional    AC-2
    Begin With    bare
    An Agent Marks It    most=100
    The Shop Is Measured    joes-mac    250    benchmarks=with
    Gates Say    1 of 1 passed    optional    250 ms
    A Person Presses On The Ticket    mac    spare    Optional    Require It

A ticket can require a benchmark, and waits for a number in its range
    [Tags]    case:garden/benchmarks/required    AC-3
    Begin With    bare
    An Agent Marks It    most=100
    The Shop Is Measured    joes-mac    250    benchmarks=with
    A Person Presses On The Ticket    mac    require    Required    Make It Optional    250 ms, out of range
    Gates Say    required    out of range
    A Commit    Quicker
    The Shop Is Measured    joes-mac    80    benchmarks=with
    Gates Say    80 ms    not out of range
    A Person Presses On The Ticket    phone    spare    Optional    Require It

A full run leaves benchmarks out, and they can run by themselves
    [Tags]    case:garden/benchmarks/runs    AC-4
    Begin With    bare
    An Agent Marks It    most=100
    ${said}    ${ran}=    The Shop Is Measured    joes-mac    80
    Should Be Equal    ${ran}    ${{['Somebody pays']}}
    Should Contain    ${said}    leaves out 1
    # What ran has passed, and nothing was measured.
    The Page Is Shown    mac    benchmark-mac-left-out    Somebody pays    Nothing measured yet
    ${said}    ${ran}=    The Shop Is Measured    joes-mac    80    benchmarks=only
    Should Be Equal    ${ran}    ${{['Paying is quick']}}
    The Page Is Shown    mac    benchmark-mac-alone    Somebody pays    80 ms    The newest, in range

Every number is kept with its commit, its machine and its time
    [Tags]    case:garden/benchmarks/kept    AC-5
    Begin With    bare
    An Agent Marks It    most=100
    ${first}=    A Commit    The first
    The Shop Is Measured    joes-mac    80.5    benchmarks=only
    ${second}=    A Commit    The second
    The Shop Is Measured    joes-box    120    benchmarks=only
    Show Says    80.5 ms    ${first}    joes-mac    120 ms    ${second}    joes-box    The second
    The Page Goes Down To    mac    benchmark-mac-kept    80.5 ms, in range    ${first}    The first    On joes-mac

A limit is set beside the chart, and either one may be left out
    [Documentation]    The scale goes from 0 to 300: the highest number, 240, and a quarter more. Each step is 3.
    [Tags]    case:garden/benchmarks/range    AC-6
    Begin With    bare
    An Agent Marks It    most=100
    The Shop Is Measured    joes-mac    80    benchmarks=only
    The Shop Is Measured    joes-mac    240    benchmarks=only
    ${b}=    A Person Sets A Limit Beside The Chart    mac    most    50    150 ms
    Should Be True    $b['most'] == 150 and $b.get('least') is None
    ${b}=    A Person Sets A Limit Beside The Chart    phone    least    20    60 to 150 ms
    Should Be True    $b['most'] == 150 and $b['least'] == 60
    ${b}=    A Person Sets A Limit Beside The Chart    mac    most    100    at least 60 ms
    Should Be True    $b.get('most') is None and $b['least'] == 60

On a Mac, the charts show each machine's numbers over time, and which are in range without colour
    [Tags]    case:garden/benchmarks/time    AC-7    AC-8    AC-9
    Two Machines Measured
    Charts Say All Of It    mac

On an iPhone, the charts show each machine's numbers over time, and which are in range without colour
    [Tags]    case:garden/benchmarks/time    AC-7    AC-8    AC-9
    Two Machines Measured
    Charts Say All Of It    phone

*** Keywords ***
Prepare
    Build Garden
    Needs The Apps
    Make A Shop That Measures    ${WORK}

Needs The Apps
    Needs A Mac
    Stay Behind
    IF    not $APPS_BUILT    In The Checkout    sh    ${STEPS}/apps.sh

Two Machines Measured
    Begin With    bare
    An Agent Marks It    least=20    most=100
    FOR    ${machine}    ${took}    IN    joes-mac    80    joes-mac    130    joes-box    60    joes-mac    90    joes-box    15
        A Commit    It took ${took}
        The Shop Is Measured    ${machine}    ${took}    benchmarks=only
    END

Charts Say All Of It
    [Arguments]    ${kind}
    ${said}=    The Page Is Pictured    ${kind}    benchmark-${kind}-charts    Range    20 to 100 ms
    FOR    ${words}    IN    3 of 5 results in range    130 ms, out of range, on joes-mac    15 ms, out of range, on joes-box    Time to pay on joes-mac    Time to pay on joes-box    2 of 3 results in range    1 of 2 results in range    At Least    At Most
        Should Contain    ${said}    ${words}    ignore_case=True
    END
