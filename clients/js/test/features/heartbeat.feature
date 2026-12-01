@heartbeat
Feature: caller.js's heartbeat in Cloud Monitoring, as heartbeat.py writes it
  Every CALL_LOG_METRIC_SECONDS, each instance of a sender writes 1 to the gauge
  custom.googleapis.com/sustenaut/heartbeat on the resource global, with exactly the
  labels project, sender and instance. Google is a stand-in fetch that keeps what it is
  sent: its STS, the account's impersonation and Monitoring. The clock starts at
  2027-01-15T08:00:00Z.

  Scenario: A beat trades the pod's token for the account's, and writes one point
    Given the heartbeat's environment, every 60 seconds
    And a StorageSink of "calls_release_controlplane" as "app-7d9f8c6b5d-x2k4p"
    When it beats 1 time
    Then the result is "true"
    And Google was sent:
      """
      [{"url": "https://sts.googleapis.com/v1/token", "authorization": null,
        "body": "grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&audience=%2F%2Fiam.example%2Fprovider&scope=https%3A%2F%2Fwww.googleapis.com%2Fauth%2Fcloud-platform&requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&subject_token=pod-token&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Ajwt"},
       {"url": "https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/beat@a-project.iam.gserviceaccount.com:generateAccessToken",
        "authorization": "Bearer federated", "body": {"scope": ["https://www.googleapis.com/auth/monitoring.write"], "lifetime": "3600s"}},
       {"url": "https://monitoring.googleapis.com/v3/projects/a-project/timeSeries", "authorization": "Bearer account",
        "body": {"timeSeries": [{
          "metric": {"type": "custom.googleapis.com/sustenaut/heartbeat",
                     "labels": {"project": "release_controlplane", "sender": "app", "instance": "app-7d9f8c6b5d-x2k4p"}},
          "resource": {"type": "global", "labels": {"project_id": "a-project"}},
          "points": [{"interval": {"endTime": "2027-01-15T08:00:00Z"}, "value": {"int64Value": "1"}}]}]}}]
      """
    And the heartbeat has sent 1 and failed 0

  Scenario: The account's token is kept until five minutes before its end
    Given the heartbeat's environment, every 60 seconds
    And a StorageSink of "calls_a" as "app-1"
    When it beats 2 times
    Then Google was asked 1 time for a token and 2 times for a write
    When 3300 seconds go by
    And it beats 1 time
    Then Google was asked 2 times for a token and 3 times for a write

  Scenario: A sink that names its own datasets beats for those alone
    Given the heartbeat's environment, every 60 seconds
    And a StorageSink of "calls_a,calls_b" as "app-1", whose own is "calls_b"
    When it beats 1 time
    Then the points are of "b"

  Scenario: A sink of two projects beats for each, in one request
    Given the heartbeat's environment, every 60 seconds
    And a StorageSink of "calls_b,calls_a" as "app-1"
    When it beats 1 time
    Then the points are of "a,b"
    And Google was asked 1 time for a token and 1 time for a write

  Scenario: With no project of its own, nothing is sent
    Given the heartbeat's environment, every 60 seconds
    And a StorageSink of "calls_a" as "app-1", whose own is ""
    When it beats 1 time
    Then the result is "true"
    And Google was asked 0 times for a token and 0 times for a write

  Scenario Outline: A failed beat is counted and said, never thrown
    Given the heartbeat's environment, every 60 seconds
    And a StorageSink of "calls_a" as "app-1"
    And <trouble>
    When it beats 1 time
    Then the result is "false"
    And the heartbeat has sent 0 and failed 1
    And stderr mentions "the heartbeat of app-1 didn't go: <why>"
    And stderr does not mention "pod-token"

    Examples:
      | trouble                                    | why                                           |
      | Monitoring answers 403                     | write: HTTP 403                               |
      | the token exchange answers 400             | token exchange: HTTP 400                      |
      | the impersonation answers 403              | impersonation: HTTP 403                       |
      | Google doesn't answer                      | google.monitoring write                       |
      | the pod's token can't be read              | ENOENT                                        |
      | the credential file holds "not json"       | /etc/google/credential.json isn't a Google credential |
      | the credential file holds "{}"             | /etc/google/credential.json isn't an external_account credential |

  Scenario: A credential that becomes readable is used at the next beat
    Given the heartbeat's environment, every 60 seconds
    And a StorageSink of "calls_a" as "app-1"
    And the credential file holds "not json"
    When it beats 1 time
    And the credential file is mended
    And it beats 1 time
    Then the result is "true"
    And the heartbeat has sent 1 and failed 1

  Scenario: GOOGLE_APPLICATION_CREDENTIALS will do for the credential
    Given the heartbeat's environment, every 60 seconds
    And the credential is named by GOOGLE_APPLICATION_CREDENTIALS
    And a StorageSink of "calls_a" as "app-1"
    When it beats 1 time
    Then the result is "true"

  Scenario Outline: Unset or empty, or into a bucket, there is no heartbeat
    Given <environment>
    And a StorageSink of "calls_a" as "app-1"<into>
    When its heartbeat is read
    Then the result is "null"

    Examples:
      | environment                                  | into            |
      | an environment without the heartbeat         |                 |
      | the heartbeat's environment, every "" seconds |                 |
      | the heartbeat's environment, every 60 seconds | , into a bucket |

  Scenario Outline: An interval that isn't at least 10 seconds is refused
    Given the heartbeat's environment, every "<text>" seconds
    And a StorageSink of "calls_a" as "app-1"
    When its heartbeat is read
    Then it is refused, saying "CALL_LOG_METRIC_SECONDS is a number of seconds, at least 10"

    Examples:
      | text     |
      | 5        |
      | soon     |
      | Infinity |

  Scenario: Set without a credential is refused
    Given the heartbeat's environment, every 60 seconds
    And no credential is named
    And a StorageSink of "calls_a" as "app-1"
    When its heartbeat is read
    Then it is refused, saying "CALL_LOG_METRIC_SECONDS is set, so the heartbeat needs a Google credential"

  Scenario: Started, it beats at once and then every interval, and close() stops it
    Given the heartbeat's environment, every 60 seconds
    And the timers are the test's
    And a started StorageSink of "calls_a" as "app-1"
    When 0 intervals of 60 seconds tick
    Then Monitoring was written to 1 time
    When 2 intervals of 60 seconds tick
    Then Monitoring was written to 3 times
    When the sink is closed
    And 2 intervals of 60 seconds tick
    Then Monitoring was written to 3 times

  Scenario: A sink that isn't started has a heartbeat that waits to be told
    Given the heartbeat's environment, every 60 seconds
    And a StorageSink of "calls_a" as "app-1"
    When its heartbeat is read
    Then Monitoring was written to 0 times

  Scenario Outline: The sender is the instance's name without its generated suffix
    When the sender of "<instance>" is read
    Then the result is "<sender>"

    Examples:
      | instance             | sender    |
      | app-7d9f8c6b5d-x2k4p | app       |
      | plan-00012-abc       | plan      |
      | ingest-x2k4p         | ingest    |
      | ingest-0             | ingest    |
      | e2e-proxy            | e2e-proxy |
