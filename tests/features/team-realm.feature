Feature: integrations.team_realm checks a person's token for a service
  A service that a person's token is sent to asks `TeamRealm(...).person(authorization)`:
  who they are and their roles, or a `TokenRefused` with the status to answer. The tokens
  are tests/vectors/team-realm/tokens.json's, signed by a key made for that file, and the
  realm is a fake service.

  Scenario: Each kind of token gets the answer written beside it
    Given the realm publishes the vectors' keys
    When the service checks each of the vectors' tokens
    Then each gets the answer written beside it
    And the calls recorded are:
      | plugin       | operation | outcome |
      | auth.sign-in | keys      | ok      |

  Scenario Outline: A header without a bearer token is refused: "<header>"
    Given the realm publishes the vectors' keys
    When the service checks the header "<header>"
    Then the token is refused with 401 "<reason>"

    Examples:
      | header       | reason      |
      |              | no-token    |
      | Bearer       | no-token    |
      | Basic abc    | no-token    |
      | Bearer abc   | not-a-token |
      | bearer a.b.c | not-a-token |

  Scenario: The keys are reused for an hour, by when the token itself is too old
    Given the realm publishes the vectors' keys
    When the service checks the valid token
    And 3599 seconds later it checks the valid token again
    Then the token is refused with 401 "expired"
    And the realm's keys were read once

  Scenario Outline: A signed token that names nobody, or whose roles aren't a list: <claims>
    Given the realm publishes a key that signs what the scenario says
    When the service checks a token whose <claims>
    Then <answer>

    Examples:
      | claims              | answer                                     |
      | "sub" is ""         | the token is refused with 401 "no-subject" |
      | "access" is "admin" | the person has no roles                    |

  Scenario Outline: A key the realm doesn't publish reads its keys again, at most once a minute: <later> seconds later
    Given the realm publishes the vectors' keys
    When the service checks the token of an unknown key
    And <later> seconds later it checks the token of an unknown key again
    Then the token is refused with 401 "unknown-key"
    And the realm's keys were read <times>

    Examples:
      | later | times |
      | 59    | once  |
      | 61    | twice |

  Scenario: Nobody is let in on keys that are over an hour old
    Given the realm publishes the vectors' keys
    When the service checks the valid token
    And the realm stops answering
    And 3601 seconds later it checks the valid token again
    Then the token is refused with 503 "keys-unavailable"

  Scenario Outline: Keys that can't be read let nobody in: <answer>
    Given the realm's keys are <answer>
    When the service checks the valid token
    Then the token is refused with 503 "keys-unavailable"

    Examples:
      | answer                                          |
      | {"error": "nope"}                               |
      | {"keys": [{"kty": "RSA", "kid": "vector-key"}]} |
      | {"keys": ["vector-key"]}                        |

  Scenario Outline: A service that doesn't say its <missing> doesn't start
    When a service makes its check without its <missing>
    Then it says "a TeamRealm needs its issuer, its audience and its client"

    Examples:
      | missing  |
      | issuer   |
      | audience |
      | client   |
