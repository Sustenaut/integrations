Feature: integrations make-public: a published record's links looked up, and its files copied
  publet's `pub make-public --verify --json` checks a project's list of published records from
  the checkout and writes a plan: each record's files in the order the copy writes them, and
  the links the list does not settle, with their addresses in the public tenants. `check`
  looks those up, for CI on the pull request, never in the private tenant; `copy` checks the chain again, then
  copies what the public tenant lacks from the private tenant or the checkout, with the job's
  own OIDC token. GitHub's token service and storage are stand-ins here.

  Background:
    Given a scratch directory
    And a plan publishing the record "R" whose link "L" is to be looked up in "example-public" and "https://storage.example.test/other"
    And the job may ask GitHub for an OIDC token

  Scenario: A link found in a public tenant is published, and the check passes
    Given the public tenant "other" on "https://storage.example.test" holds "L"
    When the plan is checked
    Then it succeeds
    And it prints "1 record(s) listed; 1 link(s) looked up; 0 not published"
    And nothing was asked of the private tenant

  Scenario: A link found in no public tenant fails the check, named
    When the plan is checked
    Then the exit code is 1
    And it prints "not published  L (linked by R)"

  Scenario: A file there whose bytes do not hash to its name does not count
    Given the public tenant "other" on "https://storage.example.test" holds other bytes under "L"'s name
    When the plan is checked
    Then the exit code is 1

  Scenario: A plan whose own check found problems looks nothing up
    Given the plan says it found the problem "R: listed twice"
    When the plan is checked
    Then the exit code is 1
    And it prints "problem  R: listed twice"
    And storage was asked nothing

  Scenario: A file that is not the plan is refused
    Given the file "plan.json" holds "{}"
    When the plan is checked
    Then the exit code is 2
    And stderr mentions "is not pub make-public --verify --json's output"

  Scenario: The copy checks the chain, then copies each file in order, the published annotation last
    Given the public tenant "other" on "https://storage.example.test" holds "L"
    When the plan is copied from "example"
    Then it succeeds
    And the public tenant "example-public" was given, in order, with the job's token:
      | name           |
      | content.pdf    |
      | record.cbor    |
      | published.cbor |
    And the content came from the private tenant "example", found under its hash
    And it prints "3 file(s) copied to example-public, 0 already there"

  Scenario: A copy run again copies nothing it already wrote, and finishes what a partial run began
    Given the public tenant "other" on "https://storage.example.test" holds "L"
    And the public tenant "example-public" already holds the content and the record
    When the plan is copied from "example"
    Then it succeeds
    And the public tenant "example-public" was given, in order, with the job's token:
      | name           |
      | published.cbor |
    And it prints "1 file(s) copied to example-public, 2 already there"

  Scenario: A chain that does not check copies nothing
    When the plan is copied from "example"
    Then the exit code is 1
    And stderr mentions "the chain does not check; nothing is copied"
    And the public tenant "example-public" was given nothing

  Scenario: Outside a job that may ask for a token, nothing is looked up or copied
    Given the public tenant "other" on "https://storage.example.test" holds "L"
    And the job may not ask GitHub for an OIDC token
    When the plan is copied from "example"
    Then the exit code is 1
    And stderr mentions "no OIDC token"
    And the public tenant "example-public" was given nothing
