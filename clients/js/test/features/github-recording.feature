Feature: Recording against the GitHub test org in Node: GitHub's test steps, as a test customer
  testing-github.js, as src/integrations/testing/github.py: the customer pubtest's
  register(api, { customers: [github] }) takes. Recording, a repository a scenario
  names is made in the test org under a name of its own, its real names reach the
  Recorder as the scenario's, and pubtest's cleanup of the customer deletes it;
  replaying, the steps only say what the scenario's names are. These run against a
  stand-in for the test org (test/github-standin.mjs), and a stand-in for pubtest's
  tape where a scenario says it runs under the harness.

  Scenario: Recording, the repository holds exactly the scenario's files, in one commit, and is private
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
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

  Scenario: Recording, a repository is made under a name of its own, and its real names go in INTEGRATIONS_NAMES
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And the environment does not set "INTEGRATIONS_NAMES"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
    And the GitHub repository "o/r" holds:
      """
      {}
      """
    When I read INTEGRATIONS_NAMES
    Then the result's "recorded" matches "SustenautTest/rec-*-run1-*-*"
    And the result's "names" is:
      """
      {"SustenautTest/<r>": "o/r", "<r>": "r", "SustenautTest": "o"}
      """

  Scenario: Recording, the code under test calls the real repository, and the cassette says o/r
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
    And the code under test records its calls
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    When the code under test reads the repository "o/r"
    Then the result's "full_name" matches "SustenautTest/rec-*-run1-*"
    And the recording's answer 0 is:
      """
      {"url": "https://api.github.com/repos/o/r", "full_name": "o/r", "html_url": "https://github.com/o/r", "owner": "o"}
      """

  Scenario: Recording, someone else's push is a real commit, which the code under test meets
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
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

  Scenario: Replaying, the code under test meets the race as Python recorded it, and the steps call nothing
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

  Scenario: Recording, a push to a branch that does not exist makes it from the default branch, and null deletes a file
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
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

  Scenario: When pubtest cleans up the customer, its repositories are deleted and INTEGRATIONS_NAMES is as it was
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And the environment sets "INTEGRATIONS_NAMES" to "{\"x/y\": \"o/q\"}"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    And the GitHub repository "o/s" holds:
      """
      {}
      """
    When pubtest cleans up the scenario's test customer
    Then the result is:
      """
      {"left": [], "INTEGRATIONS_NAMES": "{\"x/y\": \"o/q\"}", "names": {"github.test": {}}}
      """

  Scenario: Recording, a scenario's repositories share one owner, the test org
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
    And the GitHub repository "o/r" holds:
      """
      {}
      """
    When I set up the GitHub repository "p/s" holding "{}"
    Then it is refused, saying "a scenario's repositories are all in the test org, so they share one owner: \"p/s\" is not \"o/…\""

  Scenario: Recording needs pubtest's harness
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    When I set up the GitHub repository "o/r" holding "{}"
    Then it is refused, saying "recording GitHub repositories needs pubtest's record/replay harness: register(api, { customers: [github] })"

  Scenario: Recording without the recorder app's credentials stops, naming them and ./with-secrets
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment does not set "GITHUB_TEST_RECORDER_TOKEN"
    And the environment does not set "GITHUB_TEST_RECORDER_CLIENT_ID"
    And the environment does not set "GITHUB_TEST_RECORDER_APP_KEY"
    And the environment does not set "GITHUB_TEST_RECORDER_INSTALLATION_ID"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
    When I set up the GitHub repository "o/r" holding "{}"
    Then it is refused, saying "the GitHub test org needs the recorder app's credentials, and GITHUB_TEST_RECORDER_CLIENT_ID, GITHUB_TEST_RECORDER_APP_KEY, GITHUB_TEST_RECORDER_INSTALLATION_ID are not set: run it through ./with-secrets"

  Scenario: Recording with the app's client id, key and installation id mints its installation token
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment does not set "GITHUB_TEST_RECORDER_TOKEN"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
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
    And the scenario runs under pubtest's harness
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

  Scenario Outline: The token the code under test calls with: <mode>
    Given the environment sets "INTEGRATIONS_MODE" to "<mode>"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
    And the GitHub repository "o/r" holds:
      """
      {}
      """
    When I ask for the token the code under test calls GitHub with
    Then the result matches "<token>"

    Examples:
      | mode   | token        |
      | record | ghs_recorder |
      | replay | ghs_0*       |

  Scenario: Recording, a labelled race: the shas are written as their labels, and commit() is the real one
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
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
    And the recording's URLs are:
      """
      GET https://api.github.com/repos/o/r/git/ref/heads/main 200
      GET https://api.github.com/repos/o/r/git/commits/⟦integrations:commit:start⟧ 200
      POST https://api.github.com/repos/o/r/git/trees 201
      POST https://api.github.com/repos/o/r/git/commits 201
      PATCH https://api.github.com/repos/o/r/git/refs/heads/main 422
      """

  Scenario: Replaying a labelled race Python recorded, commit() is the placeholder the cassette hands back, and the code still matches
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
      | why        | label | saying                                                                                               |
      | taken      | start | the commit label \"start\" is taken already, by o/r: a scenario's labels are its own, one commit each |
      | not a word | 1x    | \"1x\" is no commit label: a letter, then letters, digits, _ and -                                    |

  Scenario Outline: An unknown commit label is refused, naming the repository's: <name>
    Given the environment does not set "INTEGRATIONS_MODE"
    And the GitHub repository "<name>" holds:
      """
      <files>
      """
    When I ask for the commit labelled "nope" of "<name>"
    Then it is refused, saying "<name> has no commit labelled \"nope\": its labels are <labels>"

    Examples:
      | name | files          | labels |
      | o/r  | {"a.txt": "x"} | start  |
      | o/e  | {}             | none   |

  Scenario: Recording, a short sha stays as it was, not its commit's label
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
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
    And the scenario runs under pubtest's harness
    And the stand-in test org makes a new repository's first branch only after 2 asks
    And the harness's sleep is kept
    And the GitHub repository "o/r" holds:
      """
      {"a.txt": "old\n"}
      """
    When I ask how long the harness slept
    Then the result is "[1, 1]"


  Scenario: Recording, the test org's other repositories are in no listing
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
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
    And the scenario runs under pubtest's harness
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
    And the scenario runs under pubtest's harness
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
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
    When I declare the GitHub repository "o/r" as "{\"environments\": {\"live\": {\"branches\": \"any\"}}}"
    Then it is refused, saying "or a list of branch name patterns"

  Scenario: Recording, archived is made last, after all else
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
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
    And the scenario runs under pubtest's harness
    And the stand-in test org shows what it made only after 2 reads
    And the harness's sleep is kept
    When I declare the GitHub repository "o/r" as "{\"files\": {\"a.txt\": \"x\"}, \"variables\": {\"A\": \"1\"}}"
    Then it is not refused
    When I ask how long the harness slept
    Then the result is "[1, 1]"

  Scenario: Recording, a repository that does not read back as declared fails, naming each difference
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
    And the stand-in test org forgets the variables it is given
    And the harness's sleep is kept
    When I declare the GitHub repository "o/r" as "{\"files\": {\"a.txt\": \"x\"}, \"variables\": {\"A\": \"1\"}}"
    Then it is refused, saying "is not as the scenario declares it: variables.A is None, not '1'"
    When I ask how long the harness slept
    Then the result is "[1, 1, 1, 1]"

  Scenario: Replaying, a declared repository makes nothing, and its files' commit is labelled
    Given the environment does not set "INTEGRATIONS_MODE"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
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
    And the scenario runs under pubtest's harness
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
    When I ask which name the test org holds "NEW" under
    Then the result is "REC_AB12CD34_NEW"
    When I read INTEGRATIONS_SEEDED
    Then the result is:
      """
      ["REC_AB12CD34_S", "REC_AB12CD34_V", "REC_AB12CD34_NEW"]
      """

  Scenario: When pubtest cleans up the customer, the scenario's org secrets and variables are deleted, and nothing else
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
    And the stand-in test org holds the org secret "DATA_APP_KEY", made 900 hours ago
    And the stand-in test org holds the org secret "REC_99999999_S", made 1 hour ago
    And the GitHub organisation "o" holds:
      """
      {"secrets": {"S": {"visibility": "all"}}, "variables": {"V": {"value": "1", "visibility": "all"}}}
      """
    When pubtest cleans up the scenario's test customer and I read the stand-in's org secrets and variables
    Then the result is:
      """
      {"secrets": ["DATA_APP_KEY", "REC_99999999_S"], "variables": []}
      """

  Scenario: Recording, "holds now" reads the org back through the scenario's transport, and the replay reads the same
    Given the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "PUBTEST_RUN" to "run1"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json"
    And the environment sets "GITHUB_TEST_RECORDER_TOKEN" to "ghs_recorder"
    And a stand-in GitHub test org
    And the scenario runs under pubtest's harness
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
    And the scenario runs under pubtest's harness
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
    And the scenario runs under pubtest's harness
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
    And the scenario runs under pubtest's harness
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
      | private repositories only   | {"secrets": {"S": {"visibility": "private"}}}                                  | is refused, as test repositories holding secrets |
      | a repository not declared   | {"secrets": {"S": {"visibility": "selected", "repositories": ["r"]}}}          | names r, which the scenario declares no repository as |
      | repositories with all       | {"secrets": {"S": {"visibility": "all", "repositories": ["r"]}}}               | S's repositories go with                   |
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
    And the scenario runs under pubtest's harness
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
    And the scenario runs under pubtest's harness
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
    And the scenario runs under pubtest's harness
    And the harness's sleep is kept
    And the GitHub repository "o/r" is:
      """
      {"files": {"a.txt": "old\n"}, "variables": {"A": "1"}}
      """
    When I ask whether the GitHub repository "o/r" is now "{\"variables\": {\"A\": \"2\"}, \"settings\": {\"archived\": false}}"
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
    And the scenario runs under pubtest's harness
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
    And the scenario runs under pubtest's harness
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
    And the scenario runs under pubtest's harness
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
    And the scenario runs under pubtest's harness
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
    And the scenario runs under pubtest's harness
    And the code under test records its calls
    And the GitHub repository "o/r" is:
      """
      {"files": {"a.txt": "x\n"},
       "settings": {"allow_auto_merge": true, "vulnerability_alerts": true,
                    "security_and_analysis": {"secret_scanning": "enabled", "secret_scanning_push_protection": "disabled"}}}
      """
    When I ask whether the GitHub repository "o/r" is now "{\"settings\": {\"visibility\": \"public\", \"allow_auto_merge\": true, \"vulnerability_alerts\": true, \"security_and_analysis\": {\"secret_scanning\": \"enabled\"}}}"
    Then it is not refused

  Scenario: Secret scanning declared on a private repository is refused
    Given the environment does not set "INTEGRATIONS_MODE"
    When I declare the GitHub repository "o/r" as "{\"settings\": {\"visibility\": \"private\", \"security_and_analysis\": {\"secret_scanning\": \"enabled\"}}}"
    Then it is refused, saying "secret scanning on a private repository needs GitHub Advanced Security: make it public"
