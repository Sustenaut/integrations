Feature: Reading traffic for the staging copy
  `scripts/staging_traffic.py` asks the staging copy for the test repository's
  newest commit, then for a file at it, in turn, so that there is something to see
  when a part of staging is unplugged. It never writes.

  Background:
    Given a scratch directory
    And a fake "STAGING" service
    And the environment sets "TRAFFIC_TOKEN" to "a-test-token"
    And the environment sets "STAGING_SECONDS_BETWEEN" to "0"

  Scenario: It reads the newest commit, then a file at it
    Given the "STAGING" service answers "GET /v1/github/edit-pr/snapshot" with 200 and:
      """
      {"branch": "main", "commit": "c0ffee", "can_push": false, "paths": ["README.md"], "truncated": false}
      """
    And the "STAGING" service answers "POST /v1/github/edit-pr/files" with 200 and:
      """
      {"files": {"README.md": "Hello"}}
      """
    When the traffic runs with "--minutes 2 --per-minute 2"
    Then the exit code is 0
    And it prints "4 requests: 4 x 200"
    And the "STAGING" service was asked "GET /v1/github/edit-pr/snapshot" 2 times
    And the "STAGING" service was sent:
      """
      {"repo": "SustenautTest/staging-traffic", "commit": "c0ffee", "paths": ["README.md"]}
      """
    And every request to the "STAGING" service carried the header "Authorization" set to "Bearer a-test-token"
    And each request kept has an id of its own, which the service was sent

  Scenario: A request that fails is kept, and the traffic goes on
    Given the "STAGING" service answers "GET /v1/github/edit-pr/snapshot" with 200 and:
      """
      {"commit": "c0ffee"}
      """
    And the "STAGING" service answers "POST /v1/github/edit-pr/files" with 503
    When the traffic runs with "--minutes 2 --per-minute 2"
    Then the exit code is 0
    And it prints "4 requests: 2 x 200, 2 x 503"

  Scenario: With nothing answered there was no traffic
    Given the "STAGING" service answers "GET /v1/github/edit-pr/snapshot" with 403
    When the traffic runs with "--minutes 1 --per-minute 2"
    Then the exit code is 1
    And stderr mentions "nothing was answered with 200"

  Scenario: A redirect is not followed, so the token goes nowhere else
    Given the "STAGING" service answers "GET /v1/github/edit-pr/snapshot" with 302 and the header "Location" set to "/elsewhere"
    When the traffic runs with "--minutes 1 --per-minute 1"
    Then it prints "1 requests: 1 x 302"
    And the "STAGING" service was asked "GET /elsewhere" 0 times

  Scenario: A staging copy that isn't there
    Given the environment sets "STAGING_URL" to "http://127.0.0.1:9"
    When the traffic runs with "--minutes 1 --per-minute 1"
    Then it prints "1 requests: 1 x ConnectionRefusedError"

  Scenario: An answer cut short is kept, and the traffic goes on
    Given a staging copy that closes in the middle of each answer
    When the traffic runs with "--minutes 1 --per-minute 2"
    Then it prints "2 requests: 2 x IncompleteRead"

  Scenario: An outage means fewer requests, not a burst after it
    When 1 minute of traffic, 10 a minute, meets answers that take 25, 25 and then 0 seconds
    Then the result is "0, 25, 50, 56"

  Scenario Outline: More than staging or GitHub should get is refused
    When the traffic runs with "<asked>"
    Then the exit code is 2
    And stderr mentions "<said>"
    And the "STAGING" service was asked nothing

    Examples:
      | asked           | said                                |
      | --minutes 31    | '31' is not a number from 1 to 30   |
      | --per-minute 11 | '11' is not a number from 1 to 10   |
      | --minutes 0     | '0' is not a number from 1 to 30    |

  Scenario: Without a token nothing is asked
    Given the environment does not set "TRAFFIC_TOKEN"
    When the traffic runs with "--minutes 1"
    Then the exit code is 2
    And stderr mentions "TRAFFIC_TOKEN is not set"
