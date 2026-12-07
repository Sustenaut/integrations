Feature: integrations storage-token: a token for storage, for the person at this machine
  The sign-in is a fake service (tests/steps/providers.py). The person's browser
  is a stand-in that comes back to the address it was given, as the sign-in's
  own redirect does. The access tokens are made for the tests: the first is
  "corpus", which holds the role storage-corpus; "none" holds no role.

  Background:
    Given a scratch directory
    And a fake "auth.sustenaut.eu" service

  Scenario: The first time, the browser signs the person in, and only the token is printed
    Given the sign-in answers with the token "corpus" and the refresh token "r-1"
    And the person signs in
    When I ask for a storage token
    Then it prints exactly the token "corpus"
    And stderr mentions "Sign in, in the browser that opens"
    And the browser was sent to sign in with PKCE, back to this machine
    And the code was exchanged with the verifier the browser's challenge is made of
    And the session file holds the refresh token "r-1", and only its owner may read it
    And the session file does not hold the token "corpus"

  Scenario: After that it is refreshed, with no browser
    Given the session holds the refresh token "r-1"
    And the sign-in answers with the token "corpus" and the refresh token "r-2"
    When I ask for a storage token
    Then it prints exactly the token "corpus"
    And no browser was opened
    And the sign-in was sent the form field "refresh_token" set to "r-1"
    And the session file holds the refresh token "r-2", and only its owner may read it

  Scenario: A refresh that gives no new refresh token keeps the old one
    Given the session holds the refresh token "r-1"
    And the sign-in answers with the token "corpus" and no refresh token
    When I ask for a storage token
    Then it prints exactly the token "corpus"
    And the session file holds the refresh token "r-1", and only its owner may read it

  Scenario: A session the sign-in has ended starts anew
    Given the session holds the refresh token "r-1"
    And the sign-in refuses with 400 "invalid_grant"
    And the sign-in answers with the token "corpus" and the refresh token "r-2"
    And the person signs in
    When I ask for a storage token
    Then it prints exactly the token "corpus"
    And the session file holds the refresh token "r-2", and only its owner may read it

  Scenario Outline: Any other failure keeps the session, and asks nobody to sign in: <status>
    Given the session holds the refresh token "r-1"
    And the sign-in refuses with <status> "<error>"
    When I ask for a storage token
    Then it ends with 1
    And it prints nothing
    And no browser was opened
    And the session file holds the refresh token "r-1", and only its owner may read it
    And nothing it said holds "r-1"

    Examples:
      | status | error               |
      | 401    | unauthorized_client |
      | 503    | down                |

  Scenario: Where no sign-in may start, it says so
    When I ask for a storage token, starting no sign-in
    Then it ends with 2
    And it prints nothing
    And stderr mentions "not signed in"
    And no browser was opened

  Scenario: Someone with no storage role is told, and still gets their token
    Given the sign-in answers with the token "none" and the refresh token "r-1"
    And the person signs in
    When I ask for a storage token
    Then it prints exactly the token "none"
    And stderr mentions "ann@example.org holds no storage role"

  Scenario Outline: What the browser brings back is taken only as this sign-in's own answer: <what>
    Given the person's browser comes back with <what>
    When I ask for a storage token
    Then it ends with 1
    And it prints nothing
    And stderr mentions "<says>"
    And the "auth.sustenaut.eu" service was asked nothing
    And there is no session file

    Examples:
      | what                             | says                                   |
      | another sign-in's state          | nobody signed in                       |
      | no state                         | nobody signed in                       |
      | another path                     | nobody signed in                       |
      | another issuer                   | came back from another sign-in         |
      | the error "access_denied"        | the sign-in said 'access_denied'       |
      | nothing at all                   | nobody signed in                       |

  Scenario: The page the browser is shown repeats nothing it was sent
    Given the sign-in answers with the token "corpus" and the refresh token "r-1"
    And the person signs in
    When I ask for a storage token
    Then the browser was shown "Signed in. You can close this tab."

  Scenario: On another machine: the device flow, waiting as it is told
    Given the sign-in starts a device with the code "ABCD-EFGH", every 5 seconds for 600
    And the sign-in refuses with 400 "authorization_pending"
    And the sign-in refuses with 400 "slow_down"
    And the sign-in answers with the token "corpus" and the refresh token "r-1"
    When I ask for a storage token on another machine
    Then it prints exactly the token "corpus"
    And stderr mentions "ABCD-EFGH"
    And no browser was opened
    And it waited 5, 5 and 10 seconds
    And the session file holds the refresh token "r-1", and only its owner may read it

  Scenario Outline: The device flow ends when <end>
    Given the sign-in starts a device with the code "ABCD-EFGH", every 5 seconds for 10
    And the sign-in refuses with 400 "<error>"
    When I ask for a storage token on another machine
    Then it ends with 1
    And it prints nothing
    And stderr mentions "<says>"

    Examples:
      | end                  | error                 | says             |
      | nobody opens it      | authorization_pending | nobody signed in |
      | the person says no   | access_denied         | access_denied    |

  Scenario: Signing out ends the session at the sign-in, and here
    Given the session holds the refresh token "r-1"
    And the sign-in ends a session
    When I sign out
    Then it ends with 0
    And it prints nothing
    And the sign-in was sent the form field "token" set to "r-1"
    And there is no session file

  Scenario: A session that could not be ended is kept, to try again
    Given the session holds the refresh token "r-1"
    When I sign out
    Then it ends with 1
    And the session file holds the refresh token "r-1", and only its owner may read it

  Scenario: Signed out already
    When I sign out
    Then it ends with 0
    And stderr mentions "Not signed in."

  Scenario Outline: A session file that is not its owner's alone is refused: <how>
    Given the session holds the refresh token "r-1"
    And the session file is <how>
    When I ask for a storage token
    Then it ends with 2
    And it prints nothing
    And stderr mentions "remove it"
    And the "auth.sustenaut.eu" service was asked nothing

    Examples:
      | how                       |
      | readable by others        |
      | a link to another file    |

  Scenario Outline: A session file of no use is as none: <how>
    Given the session file is <how>
    When I ask for a storage token, starting no sign-in
    Then it ends with 2
    And stderr mentions "not signed in"

    Examples:
      | how                         |
      | not JSON                    |
      | another sign-in's           |
      | without a refresh token     |

  Scenario Outline: Where the session is kept: <XDG_STATE_HOME>
    When I ask where the session is kept, with XDG_STATE_HOME "<XDG_STATE_HOME>" and HOME "/home/ann"
    Then the result is "<path>"

    Examples:
      | XDG_STATE_HOME | path                                                             |
      | /state         | /state/integrations/storage-sign-in.json                         |
      |                | /home/ann/.local/state/integrations/storage-sign-in.json         |
      | state          | /home/ann/.local/state/integrations/storage-sign-in.json         |

  Scenario Outline: The sign-in answering what it should not is a failure: <body>
    Given the session holds the refresh token "r-1"
    And the "auth.sustenaut.eu" service answers "POST /realms/team/protocol/openid-connect/token" with 200 and:
      """
      <body>
      """
    When I ask for a storage token
    Then it ends with 1
    And stderr mentions "answered without a token"

    Examples:
      | body                  |
      | not JSON              |
      | []                    |
      | {"access_token": 7}   |

  Scenario: Each call is recorded as the sign-in's, with no token in it
    Given the session holds the refresh token "r-1"
    And the sign-in answers with the token "corpus" and the refresh token "r-2"
    When I ask for a storage token
    Then the calls recorded are "auth.sign-in token"

  Scenario: The command takes it all from its arguments
    When I run the command "integrations storage-token --no-sign-in" with an empty home
    Then it ends with 2
    And stderr mentions "not signed in"

  # The same sign-in, for the convergence engine: integrations engine-token, and access_token() for a program.

  Scenario: The engine's token is refreshed with its own client
    Given the session holds the refresh token "r-1" of the client "convergence-cli"
    And the sign-in answers with the token "corpus" and the refresh token "r-2"
    When I ask for an engine token
    Then it prints exactly the token "corpus"
    And no browser was opened
    And the sign-in was sent the form field "client_id" set to "convergence-cli"

  Scenario: Storage's session is not the engine's
    Given the session holds the refresh token "r-1"
    When I ask for an engine token, starting no sign-in
    Then it ends with 2
    And stderr mentions "run `integrations engine-token` at a terminal"

  Scenario: A program gets the engine's tokens from the kept session
    Given the session holds the refresh token "r-1" of the client "convergence-cli"
    And the sign-in answers with the token "corpus" and the refresh token "r-2"
    When a program asks for the engine's tokens, starting no sign-in
    Then the result is "true"

  Scenario: The engine's session is kept apart from storage's
    When I ask where the engine's session is kept, with HOME "/home/ann"
    Then the result is "/home/ann/.local/state/integrations/engine-sign-in.json"

  Scenario: integrations engine-token, with no session and no sign-in, fails
    When I run the command "integrations engine-token --no-sign-in" with an empty home
    Then it ends with 2
    And stderr mentions "run `integrations engine-token` at a terminal"
