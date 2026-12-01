Feature: GitHub through gh: one API call, and setting a secret or a variable

  Background:
    Given a scratch directory
    And the environment does not set "INTEGRATIONS_MODE"
    And the environment does not set "GH_TOKEN"
    And the environment does not set "GITHUB_TOKEN"

  Scenario: A GET answers its JSON, and gh prints the same wherever it runs
    Given a program "gh" that runs:
      """
      echo "{\"asked\": \"$*\", \"env\": \"$GH_NO_UPDATE_NOTIFIER $GH_PROMPT_DISABLED $GH_PAGER $NO_COLOR $TERM\"}"
      """
    When gh_api asks "get" "repos/o/r"
    Then the result's "asked" is "api -X GET -H Accept: application/vnd.github+json repos/o/r"
    And the result's "env" is "1 1 cat 1 dumb"
    And the calls recorded are:
      | plugin          | operation     | outcome |
      | github.repo-ops | settings-read | ok      |

  Scenario: A body goes on standard input, and an empty answer is None
    Given a program "gh" that runs:
      """
      cat > body
      """
    When gh_api asks "PUT" "repos/o/r" with the body {"a": 1}
    Then the result is "null"
    And the JSON in "body" has "a" equal to "1"
    And the calls recorded are:
      | operation      | outcome |
      | settings-write | ok      |

  Scenario: A refusal says what gh said, and GitHub's reasons
    Given a program "gh" that runs:
      """
      echo '{"message": "Validation Failed", "errors": [{"message": "no such actor"}, "and this", {"code": "x"}]}'
      echo "gh: Validation Failed (HTTP 422)" >&2; exit 1
      """
    When gh_api asks "POST" "repos/o/r/rulesets" with the body {"a": 1}
    Then it is refused, saying "gh api -X POST repos/o/r/rulesets: gh: Validation Failed (HTTP 422); no such actor; and this"
    And the refusal's "status" is "422"

  Scenario: A refusal with no answer and no status
    Given a program "gh" that runs:
      """
      echo none; exit 4
      """
    When gh_api asks "GET" "x"
    Then it is refused, saying "gh exited 4"
    And the refusal's "status" is "null"

  Scenario Outline: A <kind>'s value is on standard input
    Given a program "gh" that runs:
      """
      cat > value; echo "$*" > asked
      """
    When gh_set sets the <kind> "A" of "o/r" to "hunter2hunter2" in "<env>"
    Then the result is "null"
    And the file "value" holds "hunter2hunter2"
    And the file "asked" holds "<asked>"
    And the calls recorded are:
      | operation  | outcome | bytes_out |
      | secret-set | ok      | 14        |

    Examples:
      | kind     | env  | asked                                |
      | secret   |      | secret set A -R o/r                  |
      | variable | live | variable set A -R o/r --env live     |

  Scenario: What gh said when it refused
    Given a program "gh" that runs:
      """
      echo "no such repository" >&2; exit 1
      """
    When gh_set sets the secret "A" of "o/r" to "hunter2hunter2" in ""
    Then the result is "no such repository"

  Scenario: gh sets a secret or a variable only
    When gh_set sets the alias "A" of "o/r" to "x" in ""
    Then it is refused, saying "gh sets a secret or a variable, not 'alias'"

  Scenario Outline: A GET may be another read of github.repo-ops: <operation>
    Given a program "gh" that runs:
      """
      echo '{"tag_name": "v1"}'
      """
    When gh_api asks "GET" "repos/o/r/releases/latest" as "<operation>"
    Then the result's "tag_name" is "v1"
    And the calls recorded are:
      | operation   | outcome |
      | <operation> | ok      |

    Examples:
      | operation     |
      | release-read  |
      | repo-read     |
      | settings-read |

  Scenario: A read said to be a release's is tried again, as that operation is
    Given a program "gh" that runs:
      """
      if [ -e again ]; then echo '{}'; else touch again; echo "gh: HTTP 502" >&2; exit 1; fi
      """
    When gh_api asks "GET" "repos/o/r/releases/latest" as "release-read"
    Then the calls recorded are:
      | operation    | outcome | retries |
      | release-read | ok      | 1       |

  Scenario Outline: An operation that is not such a call's is refused, and runs nothing: <method> as <operation>
    Given a program "gh" that runs:
      """
      touch ran
      """
    When gh_api asks "<method>" "repos/o/r" as "<operation>"
    Then it is refused, saying "<says>"
    And the file "ran" does not exist
    And no call was recorded

    Examples:
      | method | operation    | says                                                      |
      | GET    | nope         | github.repo-ops nope is not a registered operation         |
      | GET    | secret-set   | is github.repo-ops settings-read, not github.repo-ops secret-set |
      | DELETE | release-read | is github.repo-ops settings-write, not github.repo-ops release-read |

  Scenario Outline: An organization's <kind>, its value on standard input
    Given a program "gh" that runs:
      """
      cat > value; echo "$*" > asked
      """
    When gh_set sets the <kind> "A" of the organization "o" to "hunter2hunter2"
    Then the result is "null"
    And the file "value" holds "hunter2hunter2"
    And the file "asked" holds "<kind> set A --org o"

    Examples:
      | kind     |
      | secret   |
      | variable |

  Scenario: A secret sealed and not stored
    Given a program "gh" that runs:
      """
      cat > value; echo "$*" > asked; echo "c2VhbGVk"
      """
    When gh_set seals the secret "A" of the organization "o" with "hunter2hunter2"
    Then the result is "c2VhbGVk"
    And the file "value" holds "hunter2hunter2"
    And the file "asked" holds "secret set A --org o --no-store"
    And the calls recorded are:
      | operation  | outcome |
      | secret-set | ok      |

  Scenario Outline: A secret gh does not seal is refused: <why>
    Given a program "gh" that runs:
      """
      <does>
      """
    When gh_set seals the secret "A" of the organization "o" with "hunter2hunter2"
    Then it is refused, saying "<says>"

    Examples:
      | why             | does                                            | says                    |
      | refused         | echo "HTTP 403: no (HTTP 403)" >&2; exit 1      | HTTP 403: no (HTTP 403) |
      | nothing printed | exit 0                                          | gh exited 0             |

  Scenario Outline: What gh_set cannot set is refused, and runs nothing: <says>
    Given a program "gh" that runs:
      """
      touch ran
      """
    When gh_set is given <given>
    Then it is refused, saying "<says>"
    And the file "ran" does not exist

    Examples:
      | given                                                       | says                                                     |
      | {"kind": "secret", "repo": "o/r", "org": "o"}               | gh sets it in a repository or in an organization: name one |
      | {"kind": "secret", "repo": null}                            | gh sets it in a repository or in an organization: name one |
      | {"kind": "secret", "repo": null, "org": "o", "env": "live"} | an organization has no environments                      |
      | {"kind": "variable", "repo": "o/r", "store": false}         | gh seals a secret only                                   |
