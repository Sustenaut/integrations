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
