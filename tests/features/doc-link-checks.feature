Feature: integrations doc-link-checks: a nightly link check's facts, into storage's buffer
  pubdoc's facts (`pubdoc review --only links --json`, one JSON object a line) become
  rows of platform.doc_link_checks, one file a run in the doc-link-checks buffer,
  written with the job's own GitHub OIDC token. GitHub's token service and storage are
  stand-ins here.

  Background:
    Given a scratch directory
    And the facts file "facts.jsonl" holds:
      """
      {"doc": "fact-checks/whale", "checker": "links", "version": "pubint 0.23.5", "status": "failed", "advisory": true, "findings": ["whale.md:4: https://x.example: HTTP 404", "whale.md:9: https://y.example: HTTP 410"], "notes": [], "at": "2026-12-07T03:17:00Z", "pubdoc": "0.8.0"}

      {"doc": "job-applications/cv", "checker": "links", "version": "pubint 0.23.5", "status": "unchecked", "advisory": true, "findings": [], "notes": ["exit unavailable: offline"], "at": "2026-12-07T03:17:00Z", "pubdoc": "0.8.0"}
      """

  Scenario: Each fact is a row, as platform.doc_link_checks holds it
    When the facts are written to a file
    Then it prints "2 doc link checks written, 1 failed, 1 unchecked"
    And the file's rows are:
      | doc                 | status    | advisory | findings                                                                     | notes                     | observed_at               |
      | fact-checks/whale   | failed    | true     | whale.md:4: https://x.example: HTTP 404\nwhale.md:9: https://y.example: HTTP 410 |                           | 2026-12-07T03:17:00+00:00 |
      | job-applications/cv | unchecked | true     |                                                                              | exit unavailable: offline | 2026-12-07T03:17:00+00:00 |
    And every row's repository is "Sustenaut/docs" and its run "https://github.com/Sustenaut/docs/actions/runs/7"

  Scenario: In a GitHub Actions job, the file goes to the buffer with the job's own token
    Given the job may ask GitHub for an OIDC token
    When the facts are written to storage
    Then it prints "2 doc link checks written"
    And GitHub was asked for a token for "storage.sustenaut.eu"
    And storage was sent one file under "inbox/doc-link-checks/" of the tenant "doc-link-checks", with that token
    And the calls recorded are:
      | plugin              | operation | outcome |
      | github.actions-oidc | identity  | ok      |
      | storage.api         | buffer    | ok      |

  Scenario: Outside a job that may ask for a token, nothing is written
    When the facts are written to storage
    Then the exit code is 1
    And stderr mentions "no OIDC token: run in a GitHub Actions job with id-token: write"

  Scenario: A line that is not one of pubdoc's facts is refused
    Given the facts file "facts.jsonl" holds:
      """
      {"doc": "fact-checks/whale"}
      """
    When the facts are written to a file
    Then the exit code is 2
    And stderr mentions "line 1 is not a fact of pubdoc's"

  Scenario: A line that is not JSON is refused
    Given the facts file "facts.jsonl" holds:
      """
      not json
      """
    When the facts are written to a file
    Then the exit code is 2
    And stderr mentions "line 1 is not JSON"

  Scenario: Facts from outside the working and temporary directories are not read
    When the facts at "/etc/hostname" are written to a file
    Then the exit code is 2
    And stderr mentions "is not under the working directory or a temporary directory"
