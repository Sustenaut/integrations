Feature: Recording and replaying the programs a suite runs
  Each scenario runs a small suite of its own, whose repository declares gh
  (github.repo-ops). Its gh, in its bin directory, answers {"id": 81234567, "asked":
  its arguments}, and writes each run to gh.txt: its arguments, the mode of
  INTEGRATIONS_SHARED's directory, and what it was given.

  Background:
    Given a scratch directory
    And the program under test is "pubtest"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder0000000000"
    And the environment sets "GH_TOKEN" to "ghp_thelaptopsown0000"
    And the environment sets "GITHUB_TOKEN" to "ghp_thelaptopsown0000"
    And a file "pubrules.json" holding:
      """
      {"pubtest": {"cassettes": "cassettes"}}
      """
    And a file "integrations.json" holding:
      """
      {"version": 2, "uses": [{"plugin": "github.repo-ops", "paths": ["a"]}]}
      """
    And the inner suite has a gh

  Scenario: Programs other programs run are recorded through their shims, and replayed without them
    Given an inner suite with the feature "demo.feature":
      """
      Feature: Demo
        Scenario: Two runs
          When I run "sh -c 'gh api -X GET a && gh api -X PUT a/81234567'"
          Then it succeeds
          And it prints "api -X GET a"
      """
    When I run "pubtest record --all"
    Then it succeeds
    And the JSON in "cassettes/demo/two-runs.json" has "current.calls.0.request.argv.4" equal to "a"
    And the JSON in "cassettes/demo/two-runs.json" has "current.calls.1.request.argv.4" equal to "a/⟦integrations:id:1⟧"
    And the JSON in "cassettes/demo/two-runs.json" has "current.calls.0.request.env.GH_TOKEN" equal to "present"
    And the file "gh.txt" includes "api -X GET a|700|ghs_recorder0000000000||1 1 cat 1 dumb|0" once
    And the file "cassettes/demo/two-runs.json" does not include "ghs_recorder"
    And the file "gh.txt" does not include "ghp_thelaptopsown0000"

  Scenario: The replay runs no gh
    Given an inner suite with the feature "demo.feature":
      """
      Feature: Demo
        Scenario: Two runs
          When I run "sh -c 'gh repo view && gh repo view'"
          Then it succeeds
      """
    When I run "pubtest record --all"
    And the file "gh.txt" changes to:
      """
      nothing since the recording
      """
    And the inner suite runs
    Then it succeeds
    And the file "gh.txt" holds "nothing since the recording"

  Scenario: The Caller's own runs and a program's are recorded into one cassette
    Given an inner suite with the feature "demo.feature":
      """
      Feature: Demo
        Scenario: Both
          When the inner client runs "gh release view v1"
          And I run "gh repo view"
          Then it succeeds
      """
    When I run "pubtest record --all"
    And the inner suite runs
    Then it succeeds
    And the file "cassettes/demo/both.json" includes "release-read" once
    And the file "cassettes/demo/both.json" includes "repo-read" once

  Scenario: A call made by the Caller and by a program is refused, as a replay can't tell them apart
    Given an inner suite with the feature "demo.feature":
      """
      Feature: Demo
        Scenario: Both
          When the inner client runs "gh repo view"
          And I run "gh repo view"
          Then it succeeds
      """
    When I run "pubtest record --all"
    Then it fails
    And the inner run says "made a call itself that a program it ran made too, github.repo-ops repo-read"

  Scenario: A recorded run no process makes fails the scenario
    Given an inner suite with the feature "demo.feature":
      """
      Feature: Demo
        Scenario: One run
          When I run "sh -c 'gh repo view; test -e skip || gh pr view 7'"
          Then it succeeds
      """
    When I run "pubtest record --all"
    And the file "features/demo.feature" changes to:
      """
      Feature: Demo
        Scenario: One run
          When I run "sh -c 'gh repo view'"
          Then it succeeds
      """
    And the inner suite runs
    Then it fails
    And the inner run says "github.repo-ops repo-read gh pr view 7"

  Scenario: Program faults, over the happy path's recording
    Given an inner suite with the feature "demo.feature":
      """
      Feature: Demo
        Scenario: Reads
          When I run "gh repo view"
          Then it succeeds

        @cassette:demo/reads
        Scenario: Fails once
          Given "gh" exits 4 on "repo view *" once, then as recorded
          When I run "sh -c 'gh repo view; echo first $?; gh repo view'"
          Then it succeeds
          And it prints "first 4"

        @cassette:demo/reads
        Scenario: Says why
          Given "gh" exits 3 on "(repo|pr) view *", saying:
            ```
            gh: no (HTTP 403)
            ```
          When I run "gh repo view"
          Then the exit code is 3
          And stderr mentions "gh: no (HTTP 403)"

        @cassette:demo/reads
        Scenario: Not in time
          Given "gh" does not finish in time
          When I run "gh repo view"
          Then the exit code is 124

        @cassette:demo/reads
        Scenario: Not installed
          Given "gh" is not installed
          When I run "sh -c 'command -v gh || command -v sh'"
          Then it succeeds
          And it does not print "gh"

        @cassette:demo/reads
        Scenario: Not installed, for a Caller
          Given "gh" is not installed
          When the inner client runs "gh repo view"
          Then it is refused, saying "gh: not installed"

        @cassette:demo/reads
        Scenario: Can't be reached
          Given the "github" integration can't be reached
          When I run "gh repo view"
          Then the exit code is 1
          And stderr mentions "error connecting to api.github.com"

        @cassette:demo/reads
        Scenario: No such program
          Given "nogh" does not finish in time
          When I run "gh repo view"
      """
    When I run "pubtest record 'demo.feature: Reads'"
    And the inner suite runs
    Then it fails
    And the inner run says "no integration plugin declares a program"
    And in the inner run 7 scenarios passed and 1 failed

  Scenario: An answer's status on an API call made through gh is what gh makes of it
    Given an inner suite with the feature "demo.feature":
      """
      Feature: Demo
        Scenario: Reads
          When I run "gh api -X GET repos/o/r/rulesets"
          Then it succeeds

        @cassette:demo/reads
        Scenario: Refused
          Given the "github.repo-ops" integration answers "GET /repos/o/r/rulesets" with 403 and:
            ```
            {"message": "Upgrade to GitHub Pro"}
            ```
          When I run "gh api -X GET repos/o/r/rulesets?page=1"
          Then the exit code is 1
          And stderr mentions "gh: Upgrade to GitHub Pro (HTTP 403)"
          And it prints "Upgrade to GitHub Pro"

        @cassette:demo/reads
        Scenario: Shaped
          Given the "github.repo-ops" integration answers "GET /repos/o/r/rulesets" with 404 and:
            ```
            {"message": "Not Found"}
            ```
          When I run "gh api -X GET repos/o/r/rulesets --jq .[0]"
          Then the exit code is 70
          And stderr mentions "the fault cannot apply to gh api GET /repos/o/r/rulesets: --jq"
      """
    When I run "pubtest record 'demo.feature: Reads'"
    And the inner suite runs
    Then it succeeds

  Scenario: An organisation reads as the scenario names it
    Given an inner suite with the feature "demo.feature":
      """
      Feature: Demo
        Scenario: An organisation
          Given the GitHub organisation "o"
          When the inner client runs "gh api -X GET orgs/{o}/rulesets"
          Then it is not refused
      """
    And the environment sets "INTEGRATIONS_TEST_ORG" to "RealTestOrg"
    When I run "pubtest record --all"
    And the inner suite runs
    Then it succeeds
    And the file "gh.txt" includes "orgs/RealTestOrg/rulesets" once
    And the file "cassettes/demo/an-organisation.json" does not include "RealTestOrg"
    And the JSON in "cassettes/demo/an-organisation.json" has "current.calls.0.request.argv.4" equal to "orgs/o/rulesets"
