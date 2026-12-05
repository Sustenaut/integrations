Feature: The web.links client: whether a link answers
  `Links.resolve(url)` asks with HEAD, and again with GET when the host
  refuses HEAD, and reads only the status: under 400, redirects followed,
  the link answers. Only https links are tried. Nothing is sent but the
  request: no token, no cookie.

  Scenario: A link that answers
    Given the "example.org" service answers "HEAD /paper" with 200
    When the link "https://example.org/paper" is resolved
    Then the result's "ok" is "true"
    And the result's "status" is "200"
    And the calls recorded are:
      | plugin    | operation | outcome |
      | web.links | resolve   | ok      |

  Scenario: A link tried through an egress goes through its proxy
    Given the "example.org" service answers "HEAD /paper" with 200
    When the link "https://example.org/paper" is resolved through the egress of "home-node"
    Then the result's "ok" is "true"
    And every request went through the proxy "http://127.0.0.1:1055"

  Scenario: A link recorded through an egress replays without one
    Given a scratch directory
    When the link "https://example.org/paper" is recorded through the egress of "home-node", answering 200
    And the recording is replayed for "https://example.org/paper" with no egress
    Then the result's "ok" is "true"
    And the result's "status" is "200"
    And the file "links.json" does not include "127.0.0.1"

  Scenario: A link whose host does not allow HEAD is asked with GET
    Given the "example.org" service answers "HEAD /paper" with 405
    And the "example.org" service answers "GET /paper" with 200 and:
      """
      <html></html>
      """
    When the link "https://example.org/paper" is resolved
    Then the result's "ok" is "true"
    And the calls recorded are:
      | plugin    | operation | outcome |
      | web.links | resolve   | refused |
      | web.links | resolve   | ok      |

  Scenario: A link that is gone
    Given the "example.org" service answers "HEAD /gone" with 410
    When the link "https://example.org/gone" is resolved
    Then the result's "ok" is "false"
    And the result's "status" is "410"
    And the result's "detail" is "HTTP 410"

  Scenario: A host that does not answer
    Given "example.org" does not answer
    When the link "https://example.org/paper" is resolved
    Then the result's "ok" is "false"
    And the result's "status" is "null"

  Scenario: A link that is not https is not tried
    When the link "http://example.org/paper" is resolved
    Then the result's "ok" is "false"
    And the result's "detail" is "not https: only https links are tried"
    And no call was recorded

  Scenario: The fake answers as told
    When the fake resolves "https://example.org/gone" answering 404
    Then the result's "ok" is "false"
    And the result's "status" is "404"
