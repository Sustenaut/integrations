Feature: The sign-in's public keys, for a service checking a person's token
  `SignIn(caller, client, issuer).keys()` reads the realm's JWKS, the operation
  auth.sign-in keys, which a service (the convergence engine) checks a person's
  token for it against. The sign-in is a fake service.

  Scenario: The realm's keys
    Given the "auth.sustenaut.eu" service answers "GET /realms/team/protocol/openid-connect/certs" with 200 and:
      """
      {"keys": [{"kty": "RSA", "kid": "k1", "n": "AQAB", "e": "AQAB"}]}
      """
    When the realm's keys are read
    Then the result's "keys" has 1 key
    And the calls recorded are:
      | plugin       | operation | outcome |
      | auth.sign-in | keys      | ok      |

  Scenario: An answer without keys is refused
    Given the "auth.sustenaut.eu" service answers "GET /realms/team/protocol/openid-connect/certs" with 200 and:
      """
      {"error": "nope"}
      """
    When the realm's keys are read
    Then it is refused, saying "auth.sign-in keys: HTTP 200 answered without keys"

  Scenario: A realm that refuses is refused
    Given the "auth.sustenaut.eu" service answers "GET /realms/team/protocol/openid-connect/certs" with 404
    When the realm's keys are read
    Then it is refused, saying "auth.sign-in keys: HTTP 404 answered without keys"
