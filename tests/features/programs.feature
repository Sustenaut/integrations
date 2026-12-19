Feature: Programs, run through the Caller as any other call
  In Python (tests/steps/test_programs.py) and in JavaScript
  (clients/js/test/programs.steps.mjs): a run is a call record, tried again by its
  operation, recorded and replayed; and integrations-shim, which stands in for a program
  that code with no Caller runs.

  Background:
    Given a scratch directory
    And the environment does not set "INTEGRATIONS_MODE"
    And the environment does not set "INTEGRATIONS_FAULTS"
    And the environment does not set "INTEGRATIONS_SHARED"
    And the environment does not set "INTEGRATIONS_CASSETTE_REPORT"
    And the environment does not set "GH_TOKEN"
    And the environment does not set "GITHUB_TOKEN"
    And the environment does not set "GH_REPO"
    And the environment sets "PUBTEST_RUN" to "1"

  Scenario: A run is one call record, whose status is its exit
    Given a program "gh" that runs:
      """
      cat; echo "{\"asked\": \"$*\"}"; echo warned >&2
      """
    When a caller runs "github.repo-ops" "settings-write" as "gh api -X PUT x --input -", with the input "12345"
    Then the result's "exit" is "0"
    And the result's "stdout" includes "12345"
    And the result's "stdout" includes "api -X PUT x --input -"
    And the result's "stderr" includes "warned"
    And the program's call records are:
      | plugin          | operation      | status | outcome | retries | bytes_out | route    |
      | github.repo-ops | settings-write | 0      | ok      | 0       | 5         | reported |

  Scenario: An exit other than 0 comes back, and is recorded as refused
    Given a program "gh" that runs:
      """
      echo no >&2; exit 3
      """
    When a caller runs "github.repo-ops" "repo-read" as "gh repo view"
    Then the result's "exit" is "3"
    And the result's "stderr" is "no"
    And the program's call records are:
      | status | outcome | retries |
      | 3      | refused | 0       |

  Scenario: A program that says no with exit 0 is recorded as refused
    Given a program "gh" that runs:
      """
      echo '{"ok": false}'
      """
    When a caller runs "github.repo-ops" "repo-read" as "gh repo view", refused when it says "ok" is false
    Then the result's "exit" is "0"
    And the program's call records are:
      | outcome |
      | refused |

  Scenario: A program that a signal ends has the signal's number, negative
    Given a program "gh" that runs:
      """
      kill -TERM $$
      """
    When a caller runs "github.repo-ops" "repo-read" as "gh repo view"
    Then the result's "exit" is "-15"

  Scenario: A program that is not installed is unavailable, and recorded
    Given no program is installed
    When a caller runs "github.repo-ops" "repo-read" as "gh repo view"
    Then it is refused, saying "github.repo-ops repo-read: gh: not installed"
    And the program's call records are:
      | status | outcome     | retries |
      | null   | unavailable | 0       |

  Scenario: A file that is not executable is not installed
    Given no program is installed
    And a file "bin/gh" holding "echo no"
    When a caller runs "github.repo-ops" "repo-read" as "gh repo view"
    Then it is refused, saying "not installed"

  Scenario: A program that does not finish in time is stopped
    Given a program "gh" that runs:
      """
      exec sleep 20
      """
    When the program "gh repo view" is run for at most 0.3 seconds
    Then the result's "error" is "timeout"
    And the result's "exit" is "null"

  Scenario: A repeatable operation is tried again when its program says the failure is transient
    Given a program "gh" that runs:
      """
      if [ -e again ]; then echo fine; else touch again; echo "gh: HTTP 502" >&2; exit 1; fi
      """
    When a caller runs "github.repo-ops" "settings-read" as "gh api -X GET x"
    Then the result's "stdout" is "fine"
    And the program's call records are:
      | status | outcome | retries |
      | 0      | ok      | 1       |

  Scenario: A repeatable operation that fails for good is not tried again
    Given a program "gh" that runs:
      """
      echo ran >> runs; echo "gh: HTTP 404" >&2; exit 1
      """
    When a caller runs "github.repo-ops" "settings-read" as "gh api -X GET x"
    Then the result's "exit" is "1"
    And the file "runs" holds "ran"

  Scenario: An operation that is not repeatable is not tried again
    Given a program "gh" that runs:
      """
      echo ran >> runs; echo "gh: HTTP 502" >&2; exit 1
      """
    When a caller runs "github.repo-ops" "settings-write" as "gh api -X PUT x"
    Then the result's "exit" is "1"
    And the file "runs" holds "ran"

  Scenario: A program that keeps running out of time is tried as its class says, then unavailable
    Given a program that never finishes, each try taking all the time it is given
    When a caller runs "github.repo-ops" "settings-read" as "gh api -X GET x"
    Then it is refused, saying "gh: timeout"
    And the tries were given "60" seconds, "4" at most
    And the program's call records are:
      | status | outcome     |
      | null   | unavailable |

  Scenario: An operation's own timeout is its tries'
    Given a program that never finishes, each try taking all the time it is given
    When a caller runs "k8s.cluster" "wait" as "kubectl -n a wait job/x"
    Then it is refused, saying "kubectl: timeout"
    And the tries were given "900" seconds, "1" at most

  Scenario Outline: A run that is not what it says is refused, and runs nothing: <why>
    Given a program "gh" that runs:
      """
      touch ran
      """
    When a caller runs "<plugin>" "<operation>" as "<argv>"
    Then it is refused, saying "<says>"
    And the file "ran" does not exist

    Examples:
      | why                     | plugin          | operation     | argv              | says                                                |
      | not an operation        | github.repo-ops | nope          | gh repo view      | github.repo-ops nope is not a registered operation  |
      | another operation       | github.repo-ops | settings-read | gh api -X DELETE x | is github.repo-ops settings-write, not github.repo-ops settings-read |
      | no operation of its own | github.repo-ops | settings-read | gh api graphql    | no plugin declares the program call: gh api graphql |
      | no plugin's program     | github.repo-ops | settings-read | nothing at all    | no plugin declares the program call                 |

  Scenario: A caller may say a run is another operation its row names
    Given a program "gh" that runs:
      """
      echo "{}"
      """
    When a caller runs "github.repo-ops" "release-read" as "gh api -X GET repos/o/r/releases/latest"
    Then the result's "exit" is "0"
    And the program's call records are:
      | operation    | outcome |
      | release-read | ok      |

  Scenario: A secret's value is never an argument
    Given a program "gh" that runs:
      """
      touch ran
      """
    And the environment sets "GH_TOKEN" to "ghs_sekrit123"
    When a caller runs "github.repo-ops" "settings-read" as "gh api -X GET x ghs_sekrit123"
    Then it is refused, saying "argument 5 of gh is a secret's value: pass it on standard input"
    And the file "ran" does not exist

  Scenario Outline: Another plugin's secret is no argument either: <variable>
    Given a program "gh" that runs:
      """
      touch ran
      """
    And the environment sets "<variable>" to "sekrit-value-1"
    When a caller runs "github.repo-ops" "secret-set" as "<argv>"
    Then it is refused, saying "is a secret's value: pass it on standard input"
    And the file "ran" does not exist

    Examples:
      | variable                    | argv                                   |
      | BWS_ACCESS_TOKEN            | gh secret set X --body sekrit-value-1  |
      | BWS_ACCESS_TOKEN            | gh secret set X --body=sekrit-value-1  |
      | CLOUDSDK_AUTH_ACCESS_TOKEN  | gh secret set X --body sekrit-value-1  |
      | CARGO_REGISTRY_TOKEN        | gh variable set X --body sekrit-value-1 |

  Scenario: A secret a recording has seen is no argument of what it records next
    Given a program "gh" that runs:
      """
      cat > /dev/null; echo "$*" >> runs
      """
    When "hunter2hunter2" is recorded as a secret, then a caller runs "gh release view hunter2hunter2"
    Then it is refused, saying "argument 3 of gh is a secret's value: pass it on standard input"
    And the file "runs" holds "secret set A"

  Scenario: A transport with no run says so
    When a caller whose transport runs no programs runs "github.repo-ops" "repo-read" as "gh repo view"
    Then it is refused, saying "runs no programs"

  Scenario: A shim first on PATH is never what a caller runs, nor what that runs
    Given a program "gh" that runs:
      """
      command -v gh
      """
    And the shims of "gh" are first on PATH
    When a caller runs "github.repo-ops" "repo-read" as "gh repo view"
    Then the result's "stdout" includes "/bin/gh"
    And the result's "exit" is "0"

  Scenario: A local operation is run for real in replay, the network shut, and is no call of the cassette
    Given a program "cargo" that runs:
      """
      echo "$1 $CARGO_NET_OFFLINE $npm_config_offline $UV_OFFLINE $HTTPS_PROXY $https_proxy $GIT_ALLOW_PROTOCOL"
      """
    And a cassette "c.json" of no calls
    And the environment sets "INTEGRATIONS_MODE" to "replay"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    When a caller runs "local.tools" "cargo-local" as "cargo metadata --no-deps"
    Then the result's "stdout" is "metadata true true 1 http://127.0.0.1:9 http://127.0.0.1:9 file"
    And the program's call records are:
      | plugin      | operation   | outcome |
      | local.tools | cargo-local | ok      |

  Scenario: cargo public-api is a local operation, run for real in replay
    Given a program "cargo" that runs:
      """
      echo "$1 $RUSTC_BOOTSTRAP $CARGO_NET_OFFLINE"
      """
    And a cassette "c.json" of no calls
    And the environment sets "INTEGRATIONS_MODE" to "replay"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    And the environment sets "RUSTC_BOOTSTRAP" to "1"
    When a caller runs "local.tools" "cargo-local" as "cargo public-api -sss --all-features"
    Then the result's "stdout" is "public-api 1 true"
    And the program's call records are:
      | plugin      | operation   | outcome |
      | local.tools | cargo-local | ok      |

  Scenario: codespell is a local operation: run for real in replay, its finding a refusal to read
    Given a program "codespell" that runs:
      """
      echo "letter.md:3: recieve ==> receive"; exit 65
      """
    And a cassette "c.json" of no calls
    And the environment sets "INTEGRATIONS_MODE" to "replay"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    When a caller runs "local.tools" "codespell-local" as "codespell letter.md"
    Then the result's "exit" is "65"
    And the result's "stdout" is "letter.md:3: recieve ==> receive"
    And the program's call records are:
      | plugin      | operation       | outcome |
      | local.tools | codespell-local | refused |

  Scenario: A git that reaches a remote in a local operation fails in replay
    Given a cassette "c.json" of no calls
    And the environment sets "INTEGRATIONS_MODE" to "replay"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    When a caller runs "local.tools" "git-local" as "git archive --remote=https://github.com/o/r HEAD"
    Then the result's "exit" is "128"
    And the result's "stderr" includes "not allowed"

  Scenario: A recording keeps the calls that reach out, and no local one
    Given a program "git" that runs:
      """
      echo "$*"
      """
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    When "git ls-files" and "git ls-remote origin" are recorded to "c.json"
    Then the JSON in "c.json" has "current.calls.0.request.argv.1" equal to "ls-remote"
    And the JSON in "c.json" has "current.calls.0.kind" equal to "program"
    And the JSON in "c.json" has "current.calls.0.result.exit" equal to "0"
    And the cassette "c.json" has 1 calls

  Scenario: A recording's git push to a remote of the scenario's o/r, which nothing mapped, is refused and not made
    Given the shims of "git" are first on PATH
    And the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    And the environment sets "INTEGRATIONS_NAMES" to "{\"SustenautTest/rec-x-1\": \"o/r\"}"
    And the environment sets "GIT_TERMINAL_PROMPT" to "0"
    And the scenario's processes share the directory "shared"
    When the shell runs "git init -q w && git -C w remote add origin https://github.com/o/r.git && git -C w push origin main"
    Then the result's "exit" is "70"
    And the result's "stderr" includes "git push reaches github.com/o/r, which is not the test org's (sustenauttest)"

  Scenario: A recording's git push to GitHub with no repository named goes to the test org alone
    Given the shims of "git" are first on PATH
    And the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    And the environment does not set "INTEGRATIONS_NAMES"
    And the environment sets "INTEGRATIONS_TEST_ORG" to "OtherTest"
    And the environment sets "GIT_TERMINAL_PROMPT" to "0"
    And the scenario's processes share the directory "shared"
    When the shell runs "git init -q w && git -C w push https://github.com/o/r.git main"
    Then the result's "exit" is "70"
    And the result's "stderr" includes "git push reaches github.com/o/r, which is not the test org's (othertest)"

  Scenario: A shim answers from the cassette, as the program would
    Given a cassette "c.json" of the calls:
      | operation | argv         | exit | stdout | stderr |
      | repo-read | gh repo view | 4    | out    | err    |
    And the shims of "gh" are first on PATH
    And the environment sets "INTEGRATIONS_MODE" to "replay"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    And the environment sets "INTEGRATIONS_CASSETTE_REPORT" to "report.jsonl" in the scratch directory
    When the shell runs "gh repo view"
    Then the result's "exit" is "4"
    And the result's "stdout" is "out"
    And the result's "stderr" includes "err"
    And the shims reported 1 calls sent and 1 answered

  Scenario: A scenario's shims share its cassette: each answers the next recorded call
    Given a cassette "c.json" of the calls:
      | operation | argv         | exit | stdout | stderr |
      | repo-read | gh repo view | 0    | one    |        |
      | repo-read | gh repo view | 0    | two    |        |
    And the shims of "gh" are first on PATH
    And the environment sets "INTEGRATIONS_MODE" to "replay"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    And the environment sets "INTEGRATIONS_CASSETTE_REPORT" to "report.jsonl" in the scratch directory
    And the scenario's processes share the directory "shared"
    When the shell runs "gh repo view; gh repo view; gh repo view"
    Then the result's "stdout" includes "one"
    And the result's "stdout" includes "two"
    And the result's "exit" is "70"
    And the result's "stderr" includes "already answered in another process"
    And the shims reported 3 calls sent and 2 answered

  Scenario: The scenario's own cassette hears what its shims answered
    Given a cassette "c.json" of the calls:
      | operation | argv         | exit | stdout | stderr |
      | repo-read | gh repo view | 0    | one    |        |
    And the shims of "gh" are first on PATH
    And the environment sets "INTEGRATIONS_MODE" to "replay"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    And the environment sets "INTEGRATIONS_CASSETTE_REPORT" to "report.jsonl" in the scratch directory
    When the shell runs "gh repo view"
    And I close the cassette "c.json" with its programs' reports
    Then it is not refused

  Scenario Outline: A shim fails, and runs nothing: <why>
    Given a program "gh" that runs:
      """
      touch ran
      """
    And a cassette "c.json" of no calls
    And the shims of "gh" are first on PATH
    And the environment sets "INTEGRATIONS_MODE" to "<mode>"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    When the shell runs "<argv>"
    Then the result's "exit" is "70"
    And the result's "stderr" includes "<says>"
    And the file "ran" does not exist

    Examples:
      | why                  | mode   | argv                  | says                                                |
      | undeclared           | replay | gh api graphql        | no plugin declares the program call: gh api graphql |
      | undeclared recording | record | gh api graphql        | no plugin declares the program call: gh api graphql |
      | not recorded         | replay | gh repo view          | no recorded call                                    |
      | live                 | live   | gh repo view          | only a test harness installs the shims              |
      | its own name         | replay | integrations-shim a b | is run under a program's name                       |

  Scenario: Shims record the real program, one after another, into one cassette with one map
    Given a program "gh" that runs:
      """
      echo "{\"id\": 81234567, \"args\": \"$*\"}"
      """
    And the shims of "gh" are first on PATH
    And the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    And the scenario's processes share the directory "shared"
    When the shell runs "gh api -X GET a; gh api -X PUT a/81234567"
    Then the result's "exit" is "0"
    And the cassette "c.json" has 2 calls
    And the JSON in "c.json" has "current.calls.0.result.stdout.json.id" equal to "⟦integrations:id:1⟧"
    And the JSON in "c.json" has "current.calls.1.request.argv.4" equal to "a/⟦integrations:id:1⟧"
    And the JSON in "c.json" has "current.calls.1.result.stdout.json.id" equal to "⟦integrations:id:1⟧"

  Scenario: A secret one shim was given is not in what a later one records
    Given a program "gh" that runs:
      """
      cat > /dev/null; echo "kept: hunter2hunter2"
      """
    And the shims of "gh" are first on PATH
    And the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    And the scenario's processes share the directory "shared"
    And a program "quiet" that runs:
      """
      exit 0
      """
    When "hunter2hunter2" is set as a secret through a quiet shim, then the shell runs "gh repo view"
    Then the result's "stderr" includes "a secret seen at calls.0.request.input would be written in calls.1.result"
    And the cassette "c.json" has 1 calls
    And no file in "shared" holds "hunter2hunter2"

  Scenario: A secret one shim was given is no argument of a later one
    Given a program "gh" that runs:
      """
      cat > /dev/null; echo "$*" >> runs
      """
    And a program "quiet" that runs:
      """
      cat > /dev/null
      """
    And the shims of "gh" are first on PATH
    And the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    And the scenario's processes share the directory "shared"
    When "hunter2hunter2" is set as a secret through a quiet shim, then the shell runs "gh release view hunter2hunter2"
    Then the result's "exit" is "70"
    And the result's "stderr" includes "argument 3 of gh is a secret's value"
    And the file "runs" does not exist

  Scenario: A fault that happens once happens once in a scenario, whichever shim meets it
    Given a cassette "c.json" of the calls:
      | operation | argv         | exit | stdout | stderr |
      | repo-read | gh repo view | 0    | one    |        |
    And the shims of "gh" are first on PATH
    And the environment sets "INTEGRATIONS_MODE" to "replay"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    And the faults of the scenario's processes are:
      """
      [{"program": "gh", "nth": "first", "effect": "exit 9", "stderr": "once"}]
      """
    And the scenario's processes share the directory "shared"
    When the shell runs "gh repo view; echo $?; gh repo view"
    Then the result's "stdout" includes "9"
    And the result's "stdout" includes "one"
    And the result's "exit" is "0"

  Scenario Outline: A shim of a program that reads no input leaves an open pipe alone, as it would: <mode>
    Given a program "gh" that runs:
      """
      echo one
      """
    And a cassette "c.json" of the calls:
      | operation | argv         | exit | stdout | stderr |
      | repo-read | gh repo view | 0    | one    |        |
    And the shims of "gh" are first on PATH
    And the environment sets "INTEGRATIONS_MODE" to "<mode>"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    When the shell runs "mkfifo open && exec 3<>open && timeout 20 gh repo view <&3"
    Then the result's "exit" is "0"
    And the result's "stdout" is "one"

    Examples:
      | mode   |
      | replay |
      | record |

  Scenario: A shim of a program that reads its input takes it to the end
    Given a program "gh" that runs:
      """
      cat
      """
    And a cassette "c.json" of no calls
    And the shims of "gh" are first on PATH
    And the environment sets "INTEGRATIONS_MODE" to "record"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    When the shell runs "(echo one; sleep 1; echo two) | gh variable set A"
    Then the result's "stdout" includes "one"
    And the result's "stdout" includes "two"

  Scenario Outline: Whether a run reads standard input: <argv>
    When I ask whether "<argv>" reads standard input
    Then the result is "<reads>"

    Examples:
      | argv                                       | reads |
      | gh api -X GET repos/o/r                    | false |
      | gh api -X PUT repos/o/r --input -          | true  |
      | gh api -X POST repos/o/r -F body=@-        | true  |
      | gh secret set A                            | true  |
      | gh variable set A                          | true  |
      | gh repo view                               | false |
      | gh api graphql                             | false |
      | nothing at all                             | false |
      | gcloud secrets create a --data-file=-      | true  |
      | gcloud secrets create a --data-file=/dev/stdin | true |
      | kubectl -n a apply -f -                    | true  |
      | kubectl -n a apply -f-                     | true  |
      | kubectl -n a apply -f a.yaml               | false |
      | k3s kubectl -n a exec -i x -- psql         | true  |
      | k3s kubectl -n a exec x -- psql            | false |
      | ssh host true                              | true  |
      | git -C /x ls-files                         | false |
      | git -C /x hash-object -w --stdin           | true  |
      | git commit -m a-                           | false |
      | npm run build                              | true  |
      | npm ci                                     | false |
      | uv run x                                   | true  |

  Scenario: A replay with no cassette says so, and runs nothing
    Given a program "gh" that runs:
      """
      touch ran
      """
    And the shims of "gh" are first on PATH
    And the environment sets "INTEGRATIONS_MODE" to "replay"
    And the environment sets "INTEGRATIONS_CASSETTES" to "." in the scratch directory
    And the environment sets "INTEGRATIONS_CASSETTE" to "demo/reads.json" in the scratch directory
    When the shell runs "gh repo view"
    Then the result's "exit" is "70"
    And the result's "stderr" is "integrations-shim: gh: no cassette for demo/reads: record it (`pubtest record`)"
    And the file "ran" does not exist

  Scenario Outline: A shim ends as its program would: <effect>
    Given a cassette "c.json" of no calls
    And the shims of "gh" are first on PATH
    And the environment sets "INTEGRATIONS_MODE" to "replay"
    And the environment sets "INTEGRATIONS_CASSETTE" to "c.json" in the scratch directory
    And the faults of the scenario's processes are:
      """
      [{"program": "gh", "effect": "<effect>"}]
      """
    When the shell runs "gh repo view"
    Then the result's "exit" is "<exit>"

    Examples:
      | effect        | exit |
      | not-installed | 127  |
      | timeout       | 124  |
      | exit -15      | 143  |

  Scenario Outline: The HTTP method and path a program run is, for counting a scenario's writes: <argv>
    When I ask which HTTP call "<argv>" is
    Then the result is "<call>"

    Examples:
      | argv                                   | call                |
      | gh api -X GET repos/o/r                | GET /repos/o/r      |
      | gh api -X PUT repos/o/r/x?y=1          | PUT /repos/o/r/x    |
      | gh api repos/o/r/dispatches -f ref=main | POST /repos/o/r/dispatches |
      | gh api graphql -f query=x              | POST /graphql       |
      | gh secret set A                        | PUT                 |
      | gh variable set A                      | POST                |
      | gh repo view                           | GET                 |
      | gh release view v1                     | GET                 |
      | git ls-files                           | none                |
