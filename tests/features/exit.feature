Feature: The net.exit client: an egress through the exit node a project has attached
  `Exits(caller).egress(node)` asks the local tailscaled (`tailscale status --json`,
  a local operation) whether the node is on the tailnet, online, offers an exit and
  is the exit this machine uses, and gives the egress: the node, and the proxy a
  request goes through to leave from it. A node that can't be used is refused with
  the reason, for a result that says what was not checked.

  Background:
    Given a scratch directory
    And the environment does not set "INTEGRATIONS_MODE"
    And tailscale says this machine is "Running" with the peer:
      """
      {"HostName": "home-node", "DNSName": "home-node.tail1234.ts.net.", "Online": true,
       "ExitNodeOption": true, "ExitNode": true}
      """

  Scenario: The node a project attached is the egress
    When the egress through "home-node" is asked for
    Then the result's "node" is "home-node"
    And the result's "proxy" is "http://127.0.0.1:1055"
    And the calls recorded are:
      | plugin   | operation | outcome |
      | net.exit | status    | ok      |

  Scenario: A node is found by its tailnet name too
    When the egress through "home-node.tail1234.ts.net" is asked for
    Then the result's "node" is "home-node.tail1234.ts.net"

  Scenario Outline: A node that can't be used: <why>
    Given tailscale says this machine is "Running" with the peer:
      """
      <peer>
      """
    When the egress through "home-node" is asked for
    Then the refusal is a "ExitUnavailable"
    And the refusal's "reason" is "<why>"

    Examples:
      | why                                 | peer                                                                                 |
      | offline                             | {"HostName": "home-node", "Online": false, "ExitNodeOption": true, "ExitNode": true} |
      | offers no exit node                 | {"HostName": "home-node", "Online": true, "ExitNodeOption": false}                   |
      | not the exit node this machine uses | {"HostName": "home-node", "Online": true, "ExitNodeOption": true, "ExitNode": false} |
      | not on the tailnet                  | {"HostName": "other-node", "Online": true, "ExitNodeOption": true, "ExitNode": true} |

  Scenario: Two devices sharing a HostName are told apart by their tailnet names
    Given tailscale says this machine is "Running" with the peers:
      """
      [{"HostName": "home-node", "DNSName": "home-node.tail1234.ts.net.", "Online": true,
        "ExitNodeOption": true, "ExitNode": true},
       {"HostName": "home-node", "DNSName": "home-node-1.tail1234.ts.net.", "Online": false}]
      """
    When the egress through "home-node" is asked for
    Then the result's "node" is "home-node"

  Scenario: A name that is still more than one device's is refused, naming them
    Given tailscale says this machine is "Running" with the peers:
      """
      [{"HostName": "home-node", "DNSName": "box-a.tail1234.ts.net.", "Online": true,
        "ExitNodeOption": true, "ExitNode": true},
       {"HostName": "home-node", "DNSName": "box-b.tail1234.ts.net.", "Online": true}]
      """
    When the egress through "home-node" is asked for
    Then the refusal's "reason" is "names 2 devices (box-a.tail1234.ts.net, box-b.tail1234.ts.net): name it by its tailnet name"

  Scenario: A machine that is not on the tailnet has no egress
    Given tailscale says this machine is "Stopped" with the peer:
      """
      {"HostName": "home-node", "Online": true, "ExitNodeOption": true, "ExitNode": true}
      """
    When the egress through "home-node" is asked for
    Then the refusal's "reason" is "this machine is not on the tailnet (Stopped)"

  Scenario: tailscale refusing is said
    Given a program "tailscale" that runs:
      """
      echo "failed to connect to local tailscaled" >&2; exit 1
      """
    When the egress through "home-node" is asked for
    Then the refusal's "reason" is "tailscale status: exit 1: failed to connect to local tailscaled"

  Scenario: No tailscale here
    Given no program is installed
    When the egress through "home-node" is asked for
    Then the refusal's "reason" is "tailscale: tailscale: not installed"

  Scenario: The check says whether tailscale is on the tailnet
    When the plugin is checked
    Then the result's "ok" is "true"

  Scenario: A request with an egress goes through its proxy, not straight to its host
    # example.invalid never resolves: a refused connection is the proxy's port saying no.
    When a request to "https://example.invalid/paper" goes through the proxy "http://127.0.0.1:9"
    Then the result's "status" is "null"
    And the result's "error" matches "no answer: *Connection refused"

  Scenario: The fake gives the egress it was told
    When the fake is asked for the egress through "home-node", which it may use
    Then the result's "proxy" is "http://127.0.0.1:1055"

  Scenario: The fake refuses a node it was not told of
    When the fake is asked for the egress through "elsewhere", which it may use
    Then the refusal's "reason" is "not on the tailnet"
