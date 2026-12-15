Feature: The crates.io client: a crate's newest release
  `CratesIo.latest(name)` asks crates.io's public API for a crate, through
  crates-io.publish's `versions` operation, and reads its newest stable
  release. A crate crates.io does not have is none. It sends a User-Agent,
  as crates.io asks, and no token.

  Scenario: A crate's newest stable release
    Given the "crates.io" service answers "GET /api/v1/crates/serde" with 200 and:
      """
      {"crate": {"name": "serde", "max_version": "1.1.0-rc.1", "max_stable_version": "1.0.230"}}
      """
    When the newest release of the crate "serde" is asked for
    Then the result is "1.0.230"
    And every request to the "crates.io" service carried the header "User-Agent" set to "integrations (https://github.com/Sustenaut/integrations)"
    And the calls recorded are:
      | plugin            | operation | outcome |
      | crates-io.publish | versions  | ok      |

  Scenario: A crate with only pre-releases gives its newest
    Given the "crates.io" service answers "GET /api/v1/crates/early" with 200 and:
      """
      {"crate": {"name": "early", "max_version": "0.1.0-alpha.2", "max_stable_version": null}}
      """
    When the newest release of the crate "early" is asked for
    Then the result is "0.1.0-alpha.2"

  Scenario: A crate crates.io does not have is none
    Given the "crates.io" service answers "GET /api/v1/crates/no-such-crate" with 404
    When the newest release of the crate "no-such-crate" is asked for
    Then the result is empty

  Scenario: No answer from crates.io is an error, not "no such crate"
    Given "crates.io" does not answer
    When the newest release of the crate "serde" is asked for
    Then it is refused

  Scenario Outline: crates.io failing or busy, after every try, is unavailable, not "no such crate"
    Given the "crates.io" service answers "GET /api/v1/crates/serde" with <status>
    When the newest release of the crate "serde" is asked for
    Then it is refused, saying "crates-io.publish versions: HTTP <status>"
    And the error is "Unavailable"

    Examples:
      | status |
      | 503    |
      | 429    |

  Scenario: Any other answer that is not a crate is refused
    Given the "crates.io" service answers "GET /api/v1/crates/serde" with 403
    When the newest release of the crate "serde" is asked for
    Then it is refused, saying "crates.io answered 403 for serde"
    And the error is "Refused"

  Scenario: A name crates.io would not take is refused before asking
    When the newest release of the crate "../etc" is asked for
    Then it is refused, saying "is not a crate name"
    And no call was recorded

  Scenario: A recorded answer replays
    Given a scratch directory
    When the newest release of "serde" is recorded, crates.io answering "1.0.230"
    And the recording is replayed for the crate "serde"
    Then the result is "1.0.230"

  Scenario: The fake answers from its table
    When the fake is asked for the crate "serde", knowing it at "1.0.230"
    Then the result is "1.0.230"
