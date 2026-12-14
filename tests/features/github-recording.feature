Feature: Recording against the GitHub test org: GitHub's test steps, and the janitor
  integrations.testing.github. Recording (INTEGRATIONS_MODE=record), a repository a
  scenario names is made in the test org under a name of its own, its real names
  reach the Recorder as the scenario's, and it is deleted when the scenario ends;
  replaying, the steps only say what the scenario's names are, as the cassette holds
  what the code met. These run against a stand-in for the test org
  (steps/github_standin.py), never GitHub. The janitor, `integrations test-org
  sweep`, deletes the rec-* repositories a run left behind.

  Scenario: Recording, a repository is made in the test org under a name of its own
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n", "dir/b.txt": "keep\n"}
      """
    When I ask which name "o/r" was made under
    Then the result matches "SustenautTest/rec-*-run1-*-*"

  Scenario: Recording, the repository holds exactly the scenario's files, in one commit, and is private
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n", "dir/b.txt": "keep\n"}
      """
    When I read the stand-in test org
    Then the result is:
      """
      {"o/r": {"private": true, "description": "A recording's repository: its run deletes it, and the janitor any left after a day",
               "branches": {"main": {"files": {"a.txt": "old\n", "dir/b.txt": "keep\n"}, "commits": 1}}}}
      """

  Scenario: Recording, a repository that holds nothing is empty
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the GitHub repository "o/r" holds:
      """
      {}
      """
    When I read the stand-in test org
    Then the result's "o/r.branches" is "{}"

  Scenario: Recording, the repository's real names reach the Recorder as the scenario's
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And the environment does not set "INTEGRATIONS_NAMES"
    And a stand-in GitHub test org
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    When I read INTEGRATIONS_NAMES
    Then the result is:
      """
      {"SustenautTest/<r>": "o/r", "<r>": "r", "SustenautTest": "o", "<sha of start>": "⟦integrations:commit:start⟧"}
      """

  Scenario: Recording, the code under test calls the real repository, and the cassette says o/r
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the code under test records its calls
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    When the code under test reads the repository "o/r"
    Then the result's "full_name" matches "SustenautTest/rec-*-run1-*"
    And the recording's calls are:
      | plugin         | operation | method | url                              | status |
      | github.edit-pr | read      | GET    | https://api.github.com/repos/o/r | 200    |
    And the recording's answer 0 has "full_name" equal to "o/r"
    And the recording's answer 0 has "html_url" equal to "https://github.com/o/r"
    And the recording's answer 0 has "owner.login" equal to "o"

  Scenario: Recording, someone else's push is a real commit, which the code under test meets
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the code under test records its calls
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    And the code under test read "main" of "o/r"
    And someone else pushes to "main" of "o/r":
      """
      {"a.txt": "theirs\n"}
      """
    When the code under test commits "a.txt" as "mine" on what it read of "main" of "o/r"
    Then the result is:
      """
      {"status": 422, "message": "Update is not a fast forward"}
      """
    And the recording's calls are:
      | plugin         | operation | method | url                                                                  | status |
      | github.edit-pr | read      | GET    | https://api.github.com/repos/o/r/git/ref/heads/main                  | 200    |
      | github.edit-pr | read      | GET    | https://api.github.com/repos/o/r/git/commits/⟦integrations:commit:start⟧ | 200    |
      | github.edit-pr | open-pr   | POST   | https://api.github.com/repos/o/r/git/trees                           | 201    |
      | github.edit-pr | open-pr   | POST   | https://api.github.com/repos/o/r/git/commits                         | 201    |
      | github.edit-pr | open-pr   | PATCH  | https://api.github.com/repos/o/r/git/refs/heads/main                 | 422    |

  Scenario: Replaying, the code under test meets the race as it was recorded, and the steps call nothing
    Given the environment does not set "INTEGRATIONS_MODE"
    And the code under test replays the cassette in "tests/vectors/github/race.json"
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    And the code under test read "main" of "o/r"
    And someone else pushes to "main" of "o/r":
      """
      {"a.txt": "theirs\n"}
      """
    When the code under test commits "a.txt" as "mine" on what it read of "main" of "o/r"
    Then the result is:
      """
      {"status": 422, "message": "Update is not a fast forward"}
      """
    And every call the cassette holds was made

  Scenario: Replaying, someone else's push is only noted
    Given the environment does not set "INTEGRATIONS_MODE"
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    And someone else pushes to "feature" of "o/r":
      """
      {"a.txt": null}
      """
    When I list the scenario's GitHub repositories
    Then the result is:
      """
      {"o/r": {"recorded": "o/r", "files": {"a.txt": "old\n"}, "pushes": [{"branch": "feature", "files": {"a.txt": null}}]}}
      """

  Scenario: Recording, a push to a branch that does not exist makes it from the default branch, and null deletes a file
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n", "b.txt": "keep\n"}
      """
    And someone else pushes to "feature" of "o/r":
      """
      {"a.txt": null, "c.txt": "new\n"}
      """
    When I read the stand-in test org
    Then the result's "o/r.branches" is:
      """
      {"main": {"files": {"a.txt": "old\n", "b.txt": "keep\n"}, "commits": 1},
       "feature": {"files": {"b.txt": "keep\n", "c.txt": "new\n"}, "commits": 2}}
      """

  Scenario: Recording, a push to a repository the scenario did not name is refused
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    When I push to "main" of "o/r" as someone else
    Then it is refused, saying "no GitHub repository "o/r": a step says what it holds first"

  Scenario: Recording, the repository's name says whose run it is, and the next number when one is taken
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "Run_42"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org says the first name it is asked for is taken
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    When I ask how many repositories the stand-in test org was asked to make, and what it holds
    Then the result's "asked" is "2"
    And the result's "holds" is "1"

  Scenario: Recording, a scenario's repositories share one owner, the test org
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the GitHub repository "o/r" holds:
      """
      {}
      """
    When I set up the GitHub repository "p/s" holding "{}"
    Then it is refused, saying "a scenario's repositories are all in the test org, so they share one owner: "p/s" is not "o/…""

  Scenario Outline: A repository is named "owner/name": <name>
    Given the environment does not set "INTEGRATIONS_MODE"
    When I set up the GitHub repository "<name>" holding "{}"
    Then it is refused, saying ""<name>" is no repository: a scenario names one "owner/name", such as "o/r""

    Examples:
      | name  |
      | r     |
      | o/r/x |
      | /r    |

  Scenario: What a repository holds is text
    Given the environment does not set "INTEGRATIONS_MODE"
    When I set up the GitHub repository "o/r" holding "{"a.txt": 1}"
    Then it is refused, saying "o/r's files are a JSON object from each file's path to its text"

  Scenario: When the scenario ends, its repositories are deleted and INTEGRATIONS_NAMES is as it was
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And the environment sets "INTEGRATIONS_NAMES" to "{"x/y": "o/q"}"
    And a stand-in GitHub test org
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    And the GitHub repository "o/s" holds:
      """
      {}
      """
    When the scenario's recording ends
    Then the result is:
      """
      {"left": [], "INTEGRATIONS_NAMES": "{\"x/y\": \"o/q\"}"}
      """

  Scenario: Its repositories are deleted after the harness has put the cassette's variable back
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    When the harness puts INTEGRATIONS_CASSETTE back, and then the scenario's recording ends
    Then the result is:
      """
      {"left": [], "INTEGRATIONS_MODE": "record"}
      """

  Scenario: A repository whose files could not be written is deleted all the same
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org answers "POST /repos/SustenautTest/*/git/trees" with 422
    When I set up the GitHub repository "o/r" holding "{"a.txt": "old\n"}", and the scenario's recording ends
    Then the result's "refused" includes "writing a tree in SustenautTest/rec-"
    And the result's "left" is "[]"

  Scenario: Recording, a repository an earlier operation still holds is asked again, waiting longer each time
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org answers "POST /repos/SustenautTest/*/git/trees" that an earlier operation is still in progress 3 times
    And the harness's sleep is kept
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    When I ask how long the harness slept
    Then the result is "[1, 2, 4]"

  Scenario: Recording, a name whose lock GitHub could not take yet is asked for again
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org answers "POST /repos/SustenautTest/*/git/trees" that the name's lock could not be acquired 2 times
    And the harness's sleep is kept
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    When I ask how long the harness slept
    Then the result is "[1, 2]"

  Scenario: Recording, a release GitHub does not yet let the app make is asked for again
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org answers "POST /repos/SustenautTest/*/releases" that it is not accessible 2 times
    And the harness's sleep is kept
    And the GitHub repository "o/r" is:
      """
      {"files": {"a.txt": "x\n"}, "releases": [{"tag": "v1.0.0"}]}
      """
    When I ask how long the harness slept
    Then the result is "[1, 2]"

  Scenario: Recording, a tag GitHub does not yet let the app make is asked for again
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org answers "POST /repos/SustenautTest/*/git/refs" that it is not accessible 2 times
    And the harness's sleep is kept
    And the GitHub repository "o/r" is:
      """
      {"files": {".github/workflows/ci.yml": "on: push\n"}, "releases": [{"tag": "v1.0.0"}]}
      """
    When I ask how long the harness slept
    Then the result is "[1, 2]"

  Scenario: Recording, another write GitHub says is not accessible is not asked for again
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org answers "POST /repos/SustenautTest/*/actions/variables" that it is not accessible 1 times
    When I declare the GitHub repository "o/r" as '{"files": {"a.txt": "x\n"}, "variables": {"A": "1"}}'
    Then it is refused, saying "setting the variable A of rec-"
    And it is refused, saying "Resource not accessible by integration"

  Scenario: Recording, a repository GitHub keeps locked for now is asked again
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org answers "POST /repos/SustenautTest/*/git/trees" that the repository has been locked 2 times
    And the harness's sleep is kept
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    When I ask how long the harness slept
    Then the result is "[1, 2]"

  Scenario: Recording ends, a repository a conflicting operation still holds is deleted once it is let go
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org answers "DELETE /repos/SustenautTest/*" that a conflicting repository operation is still in progress 3 times
    And the harness's sleep is kept
    When I set up the GitHub repository "o/r" holding "{"a.txt": "old\n"}", and the scenario's recording ends
    Then the result's "left" is "[]"

  Scenario: Recording, a write GitHub refuses for want of a permission names the permission GitHub accepts
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org answers "POST /repos/SustenautTest/*/releases" that the app needs "contents=write"
    And the harness's sleep is kept
    When I declare the GitHub repository "o/r" as '{"files": {"a.txt": "x\n"}, "releases": [{"tag": "v1.0.0"}]}'
    Then it is refused, saying "releasing v1.0.0 of rec-"
    And it is refused, saying "Resource not accessible by integration (GitHub accepts it with contents=write)"

  Scenario: Recording, a read GitHub fails with 500 is asked for again
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org makes a new repository's first branch only after 1 asks
    And the stand-in test org answers "GET /repos/SustenautTest/*/git/ref/heads/main" with 500 1 times
    And the harness's sleep is kept
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    When I ask how long the harness slept
    Then the result is "[1, 1]"

  Scenario: Recording, a write GitHub fails with 500 is not asked for again
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org answers "POST /repos/SustenautTest/*/git/trees" with 500 1 times
    And the harness's sleep is kept
    When I set up the GitHub repository "o/r" holding "{"a.txt": "old\n"}", and the scenario's recording ends
    Then the result's "refused" includes "HTTP 500"
    And the result's "left" is "[]"

  Scenario: Recording, a repository an earlier operation holds for too long is refused, saying so
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org answers "POST /repos/SustenautTest/*/git/trees" that an earlier operation is still in progress 8 times
    And the harness's sleep is kept
    When I set up the GitHub repository "o/r" holding "{"a.txt": "old\n"}", and the scenario's recording ends
    Then the result's "refused" includes "operation is still in progress"
    And the result's "left" is "[]"

  Scenario: Recording with the app's client id, key and installation id mints its installation token
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment does not set "GITHUB_TEST_RECORDER_TOKEN"
    And a stand-in GitHub test org
    And the recorder app's client id "Iv23liTestRecorder", installation id "456" and a key of its own are in the environment
    And the GitHub repository "o/r" holds:
      """
      {}
      """
    When I ask how the stand-in test org was called
    Then the result is:
      """
      [{"call": "github.app-token mint-in-app POST /app/installations/456/access_tokens", "auth": "a JWT"},
       {"call": "github.repo-ops test-org POST /orgs/SustenautTest/repos", "auth": "Bearer ghs_minted"}]
      """

  Scenario Outline: Recording with a client id that is not one stops, without showing it: <what>
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment does not set "GITHUB_TEST_RECORDER_TOKEN"
    And a stand-in GitHub test org
    And the recorder app's client id "<value>", installation id "456" and a key of its own are in the environment
    When I set up the GitHub repository "o/r" holding "{}"
    Then it is refused, saying "GITHUB_TEST_RECORDER_CLIENT_ID is not a client id: it starts Iv, then letters, digits and . (the app's client id, not its app id)"
    And the refusal does not show "<value>"

    Examples:
      | what                 | value              |
      | the app's id         | 5551234            |
      | a lower-case iv      | iv23liTestRecorder |
      | a space in it        | Iv23 liTestRecord  |
      | too short            | Iv1.               |

  Scenario: The token the code under test calls with is the recorder app's when recording
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the GitHub repository "o/r" holds:
      """
      {}
      """
    When I ask for the token the code under test calls GitHub with
    Then the result is "ghs_recorder"

  Scenario: The token the code under test calls with is a stand-in when replaying
    Given the environment does not set "INTEGRATIONS_MODE"
    When I ask for the token the code under test calls GitHub with
    Then the result matches "ghs_*"

  Scenario: Recording without the recorder app's credentials stops, naming them and ./with-secrets
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment does not set "GITHUB_TEST_RECORDER_TOKEN"
    And the environment does not set "GITHUB_TEST_RECORDER_CLIENT_ID"
    And the environment does not set "GITHUB_TEST_RECORDER_APP_KEY"
    And the environment does not set "GITHUB_TEST_RECORDER_INSTALLATION_ID"
    And a stand-in GitHub test org
    When I set up the GitHub repository "o/r" holding "{}"
    Then it is refused, saying "the GitHub test org needs the recorder app's credentials, and GITHUB_TEST_RECORDER_CLIENT_ID, GITHUB_TEST_RECORDER_APP_KEY, GITHUB_TEST_RECORDER_INSTALLATION_ID are not set: run it through ./with-secrets"

  Scenario: The test org is INTEGRATIONS_TEST_ORG when it is set
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And the environment sets "INTEGRATIONS_TEST_ORG" to "OtherTest"
    And a stand-in GitHub test org "OtherTest"
    And the GitHub repository "o/r" holds:
      """
      {}
      """
    When I ask which name "o/r" was made under
    Then the result matches "OtherTest/rec-*-run1-*"

  Scenario: The janitor deletes the rec-* repositories older than a day, and nothing else
    Given the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And the environment does not set "INTEGRATIONS_TEST_ORG"
    And a stand-in GitHub test org
    And the stand-in test org holds "rec-pubpr-a-1", made 30 hours ago
    And the stand-in test org holds "rec-pubpr-b-1", made 2 hours ago
    And the stand-in test org holds "kept-for-good", made 900 hours ago
    When I run the janitor on the stand-in test org, for repositories older than 24 hours
    Then the result is:
      """
      {"code": 0, "stdout": ["deleted SustenautTest/rec-pubpr-a-1", "SustenautTest: deleted 1 rec-* repositories older than 24 h, kept 1 newer"],
       "stderr": "", "left": ["kept-for-good", "rec-pubpr-b-1"]}
      """

  Scenario: The janitor reads every page of the org's repositories
    Given the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org holds 150 repositories "rec-old-N", made 48 hours ago
    When I run the janitor on the stand-in test org, for repositories older than 24 hours
    Then the result's "left" is "[]"
    And the result's "code" is "0"

  Scenario: The janitor deletes the REC_* org secrets and variables older than a day, and nothing else
    Given the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org holds the org secret "REC_0A1B2C3D_OLD", made 30 hours ago
    And the stand-in test org holds the org variable "REC_0A1B2C3D_WHERE", made 30 hours ago
    And the stand-in test org holds the org secret "REC_99999999_NEW", made 2 hours ago
    And the stand-in test org holds the org secret "DATA_APP_KEY", made 900 hours ago
    When I run the janitor on the stand-in test org, for repositories older than 24 hours
    Then the result is:
      """
      {"code": 0,
       "stdout": ["SustenautTest: deleted 0 rec-* repositories older than 24 h, kept 0 newer",
                  "deleted SustenautTest's secret REC_0A1B2C3D_OLD",
                  "deleted SustenautTest's variable REC_0A1B2C3D_WHERE",
                  "SustenautTest: deleted 2 REC_* org secrets and variables older than 24 h, kept 1 newer"],
       "stderr": "", "left": [], "left_org": ["DATA_APP_KEY", "REC_99999999_NEW"]}
      """

  Scenario: The janitor reads every page of the org's secrets and variables
    Given the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org holds 150 org variables "REC_00000000_VN", made 48 hours ago
    And the stand-in test org holds the org secret "DATA_APP_KEY", made 48 hours ago
    When I run the janitor on the stand-in test org, for repositories older than 24 hours
    Then the result's "left_org" is:
      """
      ["DATA_APP_KEY"]
      """

  Scenario: The janitor's calls are github.repo-ops' test-org-sweep
    Given the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org holds "rec-pubpr-a-1", made 30 hours ago
    When I run the janitor on the stand-in test org, for repositories older than 24 hours
    Then the calls recorded are:
      | plugin          | operation      | status |
      | github.repo-ops | test-org-sweep | 200    |
      | github.repo-ops | test-org-sweep | 204    |
      | github.repo-ops | test-org-sweep | 200    |
      | github.repo-ops | test-org-sweep | 200    |

  Scenario: The janitor says what GitHub refused
    Given the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_wrong"
    And a stand-in GitHub test org
    When I run the janitor on the stand-in test org, for repositories older than 24 hours
    Then the result's "code" is "1"
    And the result's "stderr" includes "listing SustenautTest's repositories: HTTP 401: Bad credentials"

  Scenario: The janitor without the recorder app's credentials stops, naming them
    Given the program under test is "integrations"
    And the environment does not set "GITHUB_TEST_RECORDER_TOKEN"
    And the environment does not set "GITHUB_TEST_RECORDER_CLIENT_ID"
    And the environment does not set "GITHUB_TEST_RECORDER_APP_KEY"
    And the environment does not set "GITHUB_TEST_RECORDER_INSTALLATION_ID"
    When I run "integrations test-org sweep"
    Then the exit code is 2
    And stderr mentions "are not set: run it through ./with-secrets, which exports GITHUB_TEST_RECORDER_CLIENT_ID, GITHUB_TEST_RECORDER_APP_KEY and GITHUB_TEST_RECORDER_INSTALLATION_ID from Bitwarden's github-test-recorder-* items"

  Scenario: The janitor's age is more than nothing
    Given the program under test is "integrations"
    When I run "integrations test-org sweep --older-than-hours 0"
    Then the exit code is 2
    And stderr mentions "--older-than-hours is more than 0"

  Scenario: Recording, a labelled race: the shas are written as their labels, and commit() is the real one
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the code under test records its calls
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    And the code under test read "main" of "o/r"
    And someone else pushes to "main" of "o/r" as commit "theirs":
      """
      {"a.txt": "theirs\n"}
      """
    When the code under test commits "a.txt" as "mine" on what it read of "main" of "o/r"
    Then the result is:
      """
      {"status": 422, "message": "Update is not a fast forward"}
      """
    And what the code under test read of "main" is the commit labelled "start" of "o/r"
    And the commit labelled "theirs" of "o/r" is the stand-in's "main" of "o/r"
    And the recording's calls are:
      | method | url                                                                       | status |
      | GET    | https://api.github.com/repos/o/r/git/ref/heads/main                       | 200    |
      | GET    | https://api.github.com/repos/o/r/git/commits/⟦integrations:commit:start⟧ | 200    |
      | POST   | https://api.github.com/repos/o/r/git/trees                                | 201    |
      | POST   | https://api.github.com/repos/o/r/git/commits                              | 201    |
      | PATCH  | https://api.github.com/repos/o/r/git/refs/heads/main                      | 422    |
    And the recording's answer 0 has "object.sha" equal to "⟦integrations:commit:start⟧"

  Scenario: Replaying a labelled race, commit() is the placeholder the cassette hands back, and the code still matches
    Given the environment does not set "INTEGRATIONS_MODE"
    And the code under test replays the cassette in "tests/vectors/github/race-labelled.json"
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    And the code under test read "main" of "o/r"
    And someone else pushes to "main" of "o/r" as commit "theirs":
      """
      {"a.txt": "theirs\n"}
      """
    When the code under test commits "a.txt" as "mine" on what it read of "main" of "o/r"
    Then the result is:
      """
      {"status": 422, "message": "Update is not a fast forward"}
      """
    And what the code under test read of "main" is the commit labelled "start" of "o/r"
    And every call the cassette holds was made

  Scenario: Replaying, a labelled commit is its placeholder
    Given the environment does not set "INTEGRATIONS_MODE"
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    And someone else pushes to "main" of "o/r" as commit "theirs":
      """
      {"a.txt": "theirs\n"}
      """
    When I ask for the commit labelled "theirs" of "o/r"
    Then the result is "⟦integrations:commit:theirs⟧"

  Scenario: A later repository's first commit is labelled start-<name>
    Given the environment does not set "INTEGRATIONS_MODE"
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    And the GitHub repository "o/s" holds:
      """
      {"b.txt": "old\n"}
      """
    When I ask for the commit labelled "start-s" of "o/s"
    Then the result is "⟦integrations:commit:start-s⟧"

  Scenario Outline: A commit label that is not one is refused: <why>
    Given the environment does not set "INTEGRATIONS_MODE"
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    When I push to "main" of "o/r" as someone else, as commit "<label>"
    Then it is refused, saying "<saying>"

    Examples:
      | why            | label | saying                                                                                         |
      | taken          | start | the commit label "start" is taken already, by o/r: a scenario's labels are its own, one commit each |
      | not a word     | 1x    | "1x" is no commit label: a letter, then letters, digits, _ and -                              |

  Scenario Outline: An unknown commit label is refused, naming the repository's: <name>
    Given the environment does not set "INTEGRATIONS_MODE"
    And the GitHub repository "<name>" holds:
      """
      <files>
      """
    When I ask for the commit labelled "nope" of "<name>"
    Then it is refused, saying "<name> has no commit labelled "nope": its labels are <labels>"

    Examples:
      | name | files            | labels |
      | o/r  | {"a.txt": "x"}   | start  |
      | o/e  | {}               | none   |

  Scenario: Recording, a short sha stays as it was, not its commit's label
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the code under test records its calls
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    When the code under test reads "o/r" at the short sha of its commit labelled "start"
    Then the recording's call 0 holds that short sha as it was

  Scenario: Recording, a new repository's first branch is waited for with the harness's sleep
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org makes a new repository's first branch only after 2 asks
    And the harness's sleep is kept
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    When I ask how long the harness slept
    Then the result is "[1, 1]"

  Scenario: Recording, a repository's name has this process's part, so parallel workers never share one
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the GitHub repository "o/r" holds:
      """
      {}
      """
    When I ask which name "o/r" was made under
    Then the result is "SustenautTest/rec-<consumer>-run1-<this process's part>-<n>"


  Scenario: Recording, the test org's other repositories are in no listing
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the code under test records its calls
    And the stand-in test org holds "rec-other-1", made 1 hours ago
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    When the code under test lists the test org's repositories
    Then the result is:
      """
      ["<r>"]
      """

  Scenario: Recording, a declared repository is made as it says, and read back
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And the environment does not set "INTEGRATIONS_SEEDED"
    And a stand-in GitHub test org
    And the GitHub repository "o/r" is:
      """
      {"files": {"a.txt": "old\n"},
       "settings": {"default_branch": "trunk"},
       "variables": {"A": "1"},
       "secrets": ["S"],
       "environments": {"live": {"variables": {"B": "2"}, "secrets": ["T"]}},
       "rulesets": [{"name": "main", "target": "branch", "enforcement": "active", "rules": [{"type": "deletion"}]}],
       "pulls": [{"head": "topic", "base": "trunk", "title": "Topic", "files": {"b.txt": "new\n"}, "state": "merged"},
                 {"head": "other", "base": "trunk", "files": {"c.txt": "c\n"}, "state": "open"}],
       "tags": [{"name": "v0.1.0", "ref": "trunk"}],
       "checks": [{"ref": "trunk", "name": "ci / passed", "status": "completed", "conclusion": "success"}],
       "statuses": [{"ref": "v0.1.0", "context": "deploy", "state": "pending"}],
       "releases": [{"tag": "v1.0.0", "prerelease": true, "assets": {"a.whl": "wheel"}}]}
      """
    When I read the stand-in's "o/r"
    Then the result is:
      """
      {"visibility": "public", "archived": false, "default_branch": "trunk",
       "files": {"a.txt": "old\n", "b.txt": "new\n"},
       "variables": {"A": "1"}, "secrets": {"S": "a seeded secret's value"},
       "environments": {"live": {"variables": {"B": "2"}, "secrets": {"T": "a seeded secret's value"}}},
       "rulesets": ["main"], "tags": ["v0.1.0", "v1.0.0"],
       "pulls": [["topic", "closed", true], ["other", "open", false]],
       "checks": [["ci / passed", "success"]], "statuses": [["deploy", "pending"]],
       "releases": [["v1.0.0", true, ["a.whl"]]]}
      """
    When I read INTEGRATIONS_SEEDED
    Then the result is:
      """
      ["A", "S", "B", "T"]
      """

  Scenario Outline: Recording, an environment deploys from the branches declared
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the GitHub repository "o/r" is:
      """
      {"files": {"a.txt": "a\n"}, "environments": {"live": {"branches": <branches>}}}
      """
    When I read the stand-in's "o/r"
    Then the result's "environments" is:
      """
      {"live": <held>}
      """

    Examples:
      | branches          | held                                                                                                                               |
      | "protected"       | {"variables": {}, "secrets": {}, "policy": {"protected_branches": true, "custom_branch_policies": false}, "branches": []}         |
      | ["main", "rel/*"] | {"variables": {}, "secrets": {}, "policy": {"protected_branches": false, "custom_branch_policies": true}, "branches": ["main", "rel/*"]} |

  Scenario: An environment's branches are "protected" or a list of patterns
    When I declare the GitHub repository "o/r" as '{"environments": {"live": {"branches": "any"}}}'
    Then it is refused, saying "or a list of branch name patterns"

  Scenario: Recording, archived is made last, after all else
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the GitHub repository "o/r" is:
      """
      {"files": {"a.txt": "old\n"}, "settings": {"archived": true, "visibility": "private"}, "variables": {"A": "1"}}
      """
    When I read the stand-in's "o/r"
    Then the result's "archived" is "true"
    And the result's "variables" is:
      """
      {"A": "1"}
      """

  Scenario: Recording, what GitHub shows only after a moment is waited for
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org shows what it made only after 2 reads
    And the harness's sleep is kept
    When I declare the GitHub repository "o/r" as '{"files": {"a.txt": "x"}, "variables": {"A": "1"}}'
    Then it is not refused
    When I ask how long the harness slept
    Then the result is "[1, 1]"

  Scenario: Recording, a repository that does not read back as declared fails, naming each difference
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org forgets the variables it is given
    And the harness's sleep is kept
    When I declare the GitHub repository "o/r" as '{"files": {"a.txt": "x"}, "variables": {"A": "1"}}'
    Then it is refused, saying "is not as the scenario declares it: variables.A is None, not '1'"
    When I ask how long the harness slept
    Then the result is "[1, 1, 1, 1]"

  Scenario: Replaying, a declared repository makes nothing, and its files' commit is labelled
    Given the environment does not set "INTEGRATIONS_MODE"
    And a stand-in GitHub test org
    And the GitHub repository "o/r" is:
      """
      {"files": {"a.txt": "old\n"}, "variables": {"A": "1"}, "secrets": ["S"], "rulesets": [{"name": "main"}],
       "pulls": [{"head": "topic", "base": "main", "files": {"b.txt": "b"}}], "releases": [{"tag": "v1"}]}
      """
    When I ask how many calls the stand-in test org was asked
    Then the result is "0"
    When I ask for the commit labelled "start" of "o/r"
    Then the result is "⟦integrations:commit:start⟧"

  Scenario Outline: A repository declared wrongly is refused, recording or not: <why>
    Given the environment does not set "INTEGRATIONS_MODE"
    When I declare the GitHub repository "o/r" as '<world>'
    Then it is refused, saying "<says>"

    Examples:
      | why                          | world                                                         | says                                                        |
      | a key it has not             | {"branches": {}}                                              | no key 'branches'                                           |
      | private with rulesets        | {"settings": {"visibility": "private"}, "rulesets": [{"name": "x"}]} | make it public                                       |
      | secrets with values          | {"secrets": {"S": "v"}}                                       | secrets is a list of names                                  |
      | a pull of no head            | {"pulls": [{"base": "main"}]}                                 | each of pulls names its head                                |
      | a pull of another state      | {"pulls": [{"head": "a", "base": "main", "files": {"x": "y"}, "state": "draft"}]} | a pull's state is open, closed or merged |
      | a pull of no files           | {"pulls": [{"head": "a", "base": "main", "state": "merged"}]} | the pull from a needs files: GitHub opens no pull request whose head branch has no commits of its own |
      | a pull of empty files        | {"pulls": [{"head": "a", "base": "main", "files": {}}]}       | the pull from a needs files                                 |

  Scenario: Recording, a declared organisation's secrets and variables are made under the scenario's own upper-case prefix, and read back
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And the environment does not set "INTEGRATIONS_SEEDED"
    And a stand-in GitHub test org
    And the scenario's org names are made from the hash "ab12cd34"
    And the GitHub repository "o/r" is:
      """
      {"files": {"a.txt": "a\n"}}
      """
    And the GitHub organisation "o" holds:
      """
      {"secrets": {"S": {"visibility": "selected", "repositories": ["r"]}},
       "variables": {"V": {"value": "1", "visibility": "all"}},
       "absent": ["NEW"]}
      """
    When I read the stand-in's org secrets and variables
    Then the result is:
      """
      {"secrets": {"REC_AB12CD34_S": {"visibility": "selected", "repositories": ["r"]}},
       "variables": {"REC_AB12CD34_V": {"visibility": "all", "value": "1"}}}
      """
    When I ask which name the test org holds "S" under
    Then the result is "REC_AB12CD34_S"
    When I ask which name the test org holds "NEW" under
    Then the result is "REC_AB12CD34_NEW"
    When I read INTEGRATIONS_SEEDED
    Then the result is:
      """
      ["REC_AB12CD34_S", "REC_AB12CD34_V", "REC_AB12CD34_NEW"]
      """

  Scenario: Recording, the scenario's org secrets and variables are deleted when it ends, and nothing else
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the stand-in test org holds the org secret "DATA_APP_KEY", made 900 hours ago
    And the stand-in test org holds the org secret "REC_99999999_S", made 1 hours ago
    And the GitHub organisation "o" holds:
      """
      {"secrets": {"S": {"visibility": "all"}}, "variables": {"V": {"value": "1", "visibility": "all"}}}
      """
    When the scenario's recording ends
    And I read the stand-in's org secrets and variables
    Then the result is:
      """
      {"secrets": {"DATA_APP_KEY": {"visibility": "all"}, "REC_99999999_S": {"visibility": "all"}}, "variables": {}}
      """

  Scenario: Recording, "holds now" reads the org back through the scenario's transport, and the replay reads the same
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the code under test records its calls
    And the GitHub repository "o/r" is:
      """
      {"files": {"a.txt": "a\n"}}
      """
    And the GitHub organisation "o" holds:
      """
      {"variables": {"V": {"value": "1", "visibility": "selected", "repositories": ["r"]}}, "absent": ["S"]}
      """
    Then the GitHub organisation "o" holds now:
      """
      {"variables": {"V": {"value": "1", "visibility": "selected", "repositories": ["r"]}}, "absent": ["S"]}
      """
    And every call recorded is github.repo-ops' test-assert
    When the scenario replays what it recorded
    Then the GitHub organisation "o" holds now:
      """
      {"variables": {"V": {"value": "1", "visibility": "selected", "repositories": ["r"]}}, "absent": ["S"]}
      """
    And the stand-in test org was asked nothing since
    And every call the cassette holds was made

  Scenario: Recording, an org that does not hold what "holds now" says fails, naming the difference
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the code under test records its calls
    And the GitHub organisation "o" holds:
      """
      {"variables": {"V": {"value": "1", "visibility": "all"}}}
      """
    When I ask whether the GitHub organisation "o" holds now '{"variables": {"V": {"value": "2", "visibility": "all"}}}'
    Then it is refused, saying "variables.V is '1', not '2'"

  Scenario: Replaying, a declared organisation makes nothing
    Given the environment does not set "INTEGRATIONS_MODE"
    And a stand-in GitHub test org
    When I declare the GitHub organisation "o" as '{"secrets": {"S": {"visibility": "all"}}}'
    Then it is not refused
    When I ask how many calls the stand-in test org was asked
    Then the result is "0"

  Scenario: Recording, an organisation is the scenario's repositories' owner
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the GitHub repository "o/r" is:
      """
      {"files": {"a.txt": "a\n"}}
      """
    When I declare the GitHub organisation "p" as '{"secrets": {"S": {"visibility": "all"}}}'
    Then it is refused, saying "so one owner"

  Scenario Outline: An organisation declared wrongly is refused, recording or not: <why>
    Given the environment does not set "INTEGRATIONS_MODE"
    When I declare the GitHub organisation "o" as '<world>'
    Then it is refused, saying "<says>"

    Examples:
      | why                         | world                                                                          | says                                       |
      | a key it has not            | {"rulesets": []}                                                               | no key 'rulesets'                          |
      | private repositories only   | {"secrets": {"S": {"visibility": "private"}}}                                  | "private" is refused                       |
      | a repository not declared   | {"secrets": {"S": {"visibility": "selected", "repositories": ["r"]}}}          | names r, which the scenario declares no repository as |
      | repositories with all       | {"secrets": {"S": {"visibility": "all", "repositories": ["r"]}}}               | go with "selected" alone                   |
      | a lower-case name           | {"variables": {"v": {"value": "1", "visibility": "all"}}}                       | A-Z, 0-9 and _, not GITHUB_                |
      | a GITHUB_ name              | {"absent": ["GITHUB_X"]}                                                       | A-Z, 0-9 and _, not GITHUB_                |
      | a variable of no value      | {"variables": {"V": {"visibility": "all"}}}                                    | variables.V's value is text                |
      | a name twice                | {"secrets": {"S": {"visibility": "all"}}, "absent": ["S"]}                     | S is named twice                           |

  Scenario: Recording, "is now" reads back through the scenario's transport, as test-assert calls, and the replay reads the same
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the code under test records its calls
    And the GitHub repository "o/r" is:
      """
      {"files": {"a.txt": "old\n"}, "variables": {"A": "1", "WHERE": "{\"repo\": \"o/r\"}"}}
      """
    Then the GitHub repository "o/r" is now:
      """
      {"variables": {"A": "1", "WHERE": "{\"repo\": \"o/r\"}"}}
      """
    And every call recorded is github.repo-ops' test-assert
    When the scenario replays what it recorded
    Then the GitHub repository "o/r" is now:
      """
      {"variables": {"A": "1", "WHERE": "{\"repo\": \"o/r\"}"}}
      """
    And the stand-in test org was asked nothing since
    And every call the cassette holds was made

  Scenario: Recording, "is now" tries again while what it reads differs, each try recorded, and the replay meets the same tries
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the harness's sleep is kept
    And the GitHub repository "o/r" is:
      """
      {"files": {"a.txt": "old\n"}, "variables": {"A": "1"}}
      """
    And the code under test records its calls
    And the stand-in test org shows what it made only after 2 reads
    Then the GitHub repository "o/r" is now:
      """
      {"variables": {"A": "1"}}
      """
    And 3 calls were recorded
    When the scenario replays what it recorded
    Then the GitHub repository "o/r" is now:
      """
      {"variables": {"A": "1"}}
      """
    And every call the cassette holds was made

  Scenario: Recording, "is now" fails naming what differs, after its tries
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the code under test records its calls
    And the harness's sleep is kept
    And the GitHub repository "o/r" is:
      """
      {"files": {"a.txt": "old\n"}, "variables": {"A": "1"}}
      """
    When I ask whether the GitHub repository "o/r" is now '{"variables": {"A": "2"}, "settings": {"archived": false}}'
    Then it is refused, saying "is not as the scenario declares it: variables.A is '1', not '2'"
    When I ask how long the harness slept
    Then the result is "[1, 1, 1, 1]"

  Scenario: Recording, a fork of a public repository is made in the test org, with the scenario's files on top
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the code under test records its calls
    And the stand-in's public repository "octocat/Hello-World" holds "README"
    And the stand-in test org makes a new repository's first branch only after 2 asks
    And the GitHub repository "o/r" is:
      """
      {"files": {"a.txt": "mine\n"}, "settings": {"fork_of": "octocat/Hello-World"}}
      """
    When I read the stand-in's "o/r"
    Then the result's "files" is:
      """
      {"README": "upstream\n", "a.txt": "mine\n"}
      """
    And the GitHub repository "o/r" is now:
      """
      {"settings": {"fork_of": "octocat/Hello-World"}}
      """

  Scenario: Recording, a fork of a repository the test org has a fork of already is refused, naming that fork
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the code under test records its calls
    And the stand-in's public repository "octocat/Hello-World" holds "README"
    And the stand-in test org has a fork of "octocat/Hello-World" already, "rec-old-1"
    When I declare the GitHub repository "o/r" as '{"settings": {"fork_of": "octocat/Hello-World"}}'
    Then it is refused, saying "the test org has a fork of octocat/Hello-World already (SustenautTest/rec-old-1)"

  Scenario: Recording, a fork GitHub refuses as a name taken, where no repository has that name, is refused at once, naming the parent
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the code under test records its calls
    And the stand-in's public repository "octocat/Hello-World" holds "README"
    And the stand-in test org has a fork of "octocat/Hello-World" already, "rec-old-1"
    And the stand-in test org refuses a second fork of a repository, as a name taken
    When I declare the GitHub repository "o/r" as '{"settings": {"fork_of": "octocat/Hello-World"}}'
    Then it is refused, saying "the test org has a fork of octocat/Hello-World already (one)"

  Scenario: Recording, a renamed repository is made under its old name, then renamed, and both names are the scenario's
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And the environment does not set "INTEGRATIONS_NAMES"
    And a stand-in GitHub test org
    And the code under test records its calls
    And the GitHub repository "o/moved" is:
      """
      {"files": {"a.txt": "x\n"}, "settings": {"renamed_from": "o/two"}}
      """
    When I ask which names INTEGRATIONS_NAMES gives "o/two" and "o/moved"
    Then the result is "two then moved, two names in the org"
    And the GitHub repository "o/moved" is now:
      """
      {"settings": {"renamed_from": "o/two"}}
      """

  Scenario Outline: A declaration of fork or rename that can't be is refused: <why>
    Given the environment does not set "INTEGRATIONS_MODE"
    When I declare the GitHub repository "o/r" as '<world>'
    Then it is refused, saying "<says>"

    Examples:
      | why                 | world                                                              | says                                                     |
      | a fork of no owner  | {"settings": {"fork_of": "Hello-World"}}                           | fork_of is the public repository OWNER/REPO              |
      | both                | {"settings": {"fork_of": "a/b", "renamed_from": "o/c"}}            | a repository is a fork or renamed, not both              |

  Scenario: Recording, auto-merge, secret scanning and vulnerability alerts are made, the repository public for scanning
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the code under test records its calls
    And the GitHub repository "o/r" is:
      """
      {"files": {"a.txt": "x\n"},
       "settings": {"allow_auto_merge": true, "vulnerability_alerts": true,
                    "security_and_analysis": {"secret_scanning": "enabled", "secret_scanning_push_protection": "disabled"}}}
      """
    When I ask whether the GitHub repository "o/r" is now '{"settings": {"visibility": "public", "allow_auto_merge": true, "vulnerability_alerts": true, "security_and_analysis": {"secret_scanning": "enabled"}}}'
    Then it is not refused

  Scenario: Recording, Actions is turned on through the org, so a ruleset may let GitHub Actions bypass it
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the code under test records its calls
    And the GitHub repository "o/r" is:
      """
      {"files": {"a.txt": "x\n"}, "settings": {"actions": true},
       "rulesets": [{"name": "tags", "target": "tag", "enforcement": "active",
                     "bypass_actors": [{"actor_id": 15368, "actor_type": "Integration", "bypass_mode": "always"}],
                     "conditions": {"ref_name": {"include": ["refs/tags/v*"], "exclude": []}},
                     "rules": [{"type": "deletion"}]}]}
      """
    When I ask whether the GitHub repository "o/r" is now '{"settings": {"actions": true}}'
    Then it is not refused

  Scenario: Actions declared as anything but true or false is refused
    Given the environment does not set "INTEGRATIONS_MODE"
    When I declare the GitHub repository "o/r" as '{"settings": {"actions": "on"}}'
    Then it is refused, saying "settings' actions is true or false"

  Scenario: Secret scanning declared on a private repository is refused
    Given the environment does not set "INTEGRATIONS_MODE"
    When I declare the GitHub repository "o/r" as '{"settings": {"visibility": "private", "security_and_analysis": {"secret_scanning": "enabled"}}}'
    Then it is refused, saying "secret scanning on a private repository needs GitHub Advanced Security: make it public"
