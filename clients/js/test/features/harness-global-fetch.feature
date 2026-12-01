Feature: Recording a suite that replaces the global fetch
  In Node a recording goes through the global fetch there is when the first
  scenario starts. Code under test that uses the global fetch is given one of
  the suite's own, which calls through a Caller, so through the recording: a
  network looked up at each call would be that fetch, which calls itself
  without end. The inner suite's network is the global fetch it starts with,
  which answers {"name": the URL's last part}.

  Background:
    Given a scratch directory
    And the program under test is "pubtest"
    And a file "pubrules.json" holding:
      """
      {"pubtest": {"cassettes": "cassettes"}}
      """
    And an inner suite that replaces the global fetch, with the feature "demo.feature":
      """
      Feature: Demo
        Scenario: Gets a repository
          When code that uses the global fetch gets "https://api.github.com/repos/o/r"
          Then the result's "name" is "r"

        Scenario: Gets another repository
          When code that uses the global fetch gets "https://api.github.com/repos/o/s"
          Then the result's "name" is "s"
      """

  Scenario: Each call is recorded once, from the network the suite started with
    When I run "pubtest record --all"
    Then it succeeds
    And it prints "recorded demo/gets-a-repository.json"
    And it prints "recorded demo/gets-another-repository.json"
    And the JSON in "cassettes/demo/gets-a-repository.json" has "current.calls.0.plugin" equal to "github.repo-ops"
    And the JSON in "cassettes/demo/gets-a-repository.json" has "current.calls.0.response.body.json.name" equal to "r"
    And the file "cassettes/demo/gets-a-repository.json" includes "api.github.com" once
    And the file "network.txt" holds:
      """
      the network was asked for https://api.github.com/repos/o/r
      the network was asked for https://api.github.com/repos/o/s
      """

  Scenario: The replay answers it from the cassette, and asks the network nothing
    When I run "pubtest record --all"
    And the file "network.txt" changes to:
      """
      nothing since the recording
      """
    And the inner suite runs
    Then it succeeds
    And the file "network.txt" holds "nothing since the recording"
