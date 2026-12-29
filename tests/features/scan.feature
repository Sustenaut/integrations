Feature: Comparing a repository's calls with its integrations.json

  Background:
    Given a scratch directory
    And the program under test is "integrations"
    And the environment does not set "GITHUB_ACTIONS"

  Scenario: Everything used is declared
    Given a file "tools/post.py" holding "requests.post('https://slack.com/api/x')"
    And its integrations.json declares "slack.post" in "tools/post.py"
    When I run "integrations scan ."
    Then it succeeds
    And it prints "all accounted for"

  Scenario: A signature hit that is not declared fails, naming the file and line
    Given a file "tools/post.py" holding "url = 'https://api.linear.app/graphql'"
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it fails
    And it prints "tools/post.py:1: undeclared: api.linear.app (linear.sync)"

  Scenario: A use declared for another file does not cover this one
    Given a file "tools/a.py" holding "LINEAR_API_KEY"
    And a file "tools/b.py" holding "LINEAR_API_KEY"
    And its integrations.json declares "linear.sync" in "tools/a.py"
    When I run "integrations scan ."
    Then it fails
    And it prints "tools/b.py:1: undeclared: LINEAR_API_KEY"

  Scenario: A declared use with no hit is stale
    Given a file "tools/a.py" holding "print('hello')"
    And its integrations.json declares "linear.sync" in "tools/a.py"
    When I run "integrations scan ."
    Then it fails
    And it prints "stale: linear.sync: nothing in tools/a.py uses it"

  Scenario: One stale path among good ones is reported
    Given a file "tools/a.py" holding "LINEAR_API_KEY"
    And a file "tools/b.py" holding "print('hello')"
    And its integrations.json declares "linear.sync" in "tools/a.py,tools/b.py"
    When I run "integrations scan ."
    Then it fails
    And it prints "stale: linear.sync: nothing in tools/b.py uses it"

  Scenario: A plugin with signatures must name where it is used
    Given a file "a.py" holding "print('hello')"
    And its integrations.json declares "linear.sync" with no paths
    When I run "integrations scan ."
    Then it fails
    And it prints "stale: linear.sync: it names no paths"

  Scenario: An advisory use with no hit warns and passes
    Given a file "a.py" holding "print('hello')"
    And its integrations.json declares "linear.sync" in "a.py" as advisory
    When I run "integrations scan ."
    Then it succeeds
    And it prints "advisory: stale: linear.sync: nothing in a.py uses it"
    And it prints "with 1 advisory findings"

  Scenario: An advisory use may name no paths yet
    Given a file "a.py" holding "print('hello')"
    And its integrations.json declares "linear.sync" as advisory with no paths
    When I run "integrations scan ."
    Then it succeeds
    And it prints "advisory: stale: linear.sync: it names no paths"

  Scenario: A hit outside an advisory use's paths still fails
    Given a file "a.py" holding "LINEAR_API_KEY"
    And a file "b.py" holding "LINEAR_API_KEY"
    And its integrations.json declares "linear.sync" in "a.py" as advisory
    When I run "integrations scan ."
    Then it fails
    And it prints "b.py:1: undeclared: LINEAR_API_KEY"

  Scenario: A required use beside an advisory one still fails
    Given a file "a.py" holding "print('hello')"
    And its integrations.json declares "linear.sync" in "a.py" as advisory
    And its integrations.json declares "anthropic.api" in "a.py"
    When I run "integrations scan ."
    Then it fails
    And it prints "stale: anthropic.api: nothing in a.py uses it"

  Scenario: An advisory finding is an annotation in CI
    Given a file "a.py" holding "print('hello')"
    And its integrations.json declares "linear.sync" in "a.py" as advisory
    And the environment sets "GITHUB_ACTIONS" to "true"
    When I run "integrations scan ."
    Then it succeeds
    And it prints "::warning file=integrations.json::"

  Scenario: A Terraform stack can be advisory
    Given a file "a.py" holding "print('hello')"
    And its integrations.json has an advisory stack "infra" with "terraform.hetzner"
    When I run "integrations scan ."
    Then it succeeds
    And it prints "advisory: stale: terraform.hetzner"

  Scenario: A signature several plugins share is declared by any of them
    Given a file "lib/pr.py" holding "https://api.github.com/repos"
    And its integrations.json declares "github.edit-pr" in "lib/"
    When I run "integrations scan ."
    Then it succeeds

  Scenario: A manual plugin needs no hit
    Given a file "a.py" holding "print('hello')"
    And its integrations.json declares "inwx.registrar" in "help/dns.md"
    When I run "integrations scan ."
    Then it succeeds

  Scenario Outline: A call through a Caller is a use of the plugin it names
    Given a file "<file>" holding "<code>"
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it fails
    And it prints "<file>:1: undeclared: caller.<method> github.board-read (github.board-read)"

    Examples:
      | file        | code                                                   | method |
      | app/a.js    | const f = caller.fetch('github.board-read', 'read');   | fetch  |
      | app/b.js    | await this.caller.call('github.board-read', 'read');   | call   |
      | tools/c.py  | read = self.caller.opener('github.board-read', 'read') | opener |

  Scenario: A Caller call whose plugin is on the next line is found where the call starts
    Given a file "app/a.js" holding:
      """
      const answer = await caller.call(
        "github.board-read", "read", request);
      """
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it fails
    And it prints "app/a.js:1: undeclared: caller.call github.board-read"

  Scenario: A declared Caller call is accounted for, not stale
    Given a file "app/a.js" holding "const f = caller.fetch('github.board-read', 'read');"
    And its integrations.json declares "github.board-read" in "app/a.js"
    When I run "integrations scan ."
    Then it succeeds

  Scenario Outline: A commented Caller call, or one naming no registered plugin, is not a use
    Given a file "app/a.js" holding "<code>"
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it succeeds

    Examples:
      | code                                        |
      | // caller.call('github.board-read', 'read') |
      | caller.call('my.thing', 'read')             |

  Scenario: A comment is not a call
    Given a file "a.py" holding "# see https://api.linear.app/graphql"
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it succeeds

  Scenario: A host no plugin names is an unregistered provider
    Given a file "a.py" holding "get('https://api.newvendor.io/v1')"
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it fails
    And it prints "a.py:1: host api.newvendor.io is not registered"

  Scenario: A host may be listed with its reason
    Given a file "a.py" holding "get('https://api.newvendor.io/v1')"
    And its integrations.json lists "other_hosts" entry "host" "api.newvendor.io"
    When I run "integrations scan ."
    Then it succeeds

  Scenario: The repository's own domains are not providers
    Given a file "a.py" holding "get('https://app.mine.example/x')"
    And its integrations.json owns "mine.example"
    When I run "integrations scan ."
    Then it succeeds

  Scenario: A name that merely ends like a registered host is not that host
    Given a file "a.py" holding "get('https://notslack.com/x')"
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it fails
    And it prints "host notslack.com is not registered"

  Scenario: A workflow secret no plugin names fails
    Given a file ".github/workflows/a.yml" holding "token: ${{ secrets.NEWVENDOR_TOKEN }}"
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it fails
    And it prints "secret NEWVENDOR_TOKEN is not registered"

  Scenario: A secret may be listed with its reason
    Given a file ".github/workflows/a.yml" holding "token: ${{ secrets.NEWVENDOR_TOKEN }}"
    And its integrations.json lists "other_secrets" entry "name" "NEWVENDOR_TOKEN"
    When I run "integrations scan ."
    Then it succeeds

  Scenario Outline: A GitHub App's credentials in a workflow are uses of github.app-token
    Given a file ".github/workflows/a.yml" holding "<line>"
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it fails
    And it prints ".github/workflows/a.yml:1: undeclared: "
    And it prints "(github.app-token)"
    And it does not print "is not registered"

    Examples:
      | line                                         |
      | client-id: ${{ secrets.DATA_APP_CLIENT_ID }} |
      | client-id: ${{ vars.RELEASE_APP_CLIENT_ID }} |
      | app-id: ${{ secrets.RELEASE_APP_ID }}        |
      | private-key: ${{ secrets.DATA_APP_KEY }}     |

  Scenario: A GitHub App's client id is declared by github.app-token, so it needs no other reason
    Given a file ".github/workflows/a.yml" holding "client-id: ${{ secrets.DATA_APP_CLIENT_ID }}"
    And its integrations.json declares "github.app-token" in ".github/workflows/**"
    When I run "integrations scan ."
    Then it succeeds
    And it prints "all accounted for"

  Scenario: A Terraform provider no plugin names fails
    Given a file "infra/versions.tf" holding:
      """
      source = "newvendor/thing"
      """
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it fails
    And it prints "Terraform provider newvendor/thing is not registered"

  Scenario: A Terraform stack declares its providers for everything under it
    Given a file "infra/versions.tf" holding:
      """
      source = "hetznercloud/hcloud"
      """
    And its integrations.json has a stack "infra" with "terraform.hetzner"
    When I run "integrations scan ."
    Then it succeeds

  Scenario: A Terraform provider's source is matched whatever its case
    Given a file "infra/versions.tf" holding:
      """
      source = "Valodim/desec"
      """
    And its integrations.json has a stack "infra" with "terraform.desec"
    When I run "integrations scan ."
    Then it succeeds

  Scenario: A GitHub Action is matched by its prefix
    Given a file ".github/workflows/a.yml" holding "- uses: google-github-actions/auth@abc"
    And its integrations.json declares "google.cloud" in ".github/workflows/**"
    When I run "integrations scan ."
    Then it succeeds

  Scenario: An SDK import is a use
    Given a file "draft.py" holding "    import anthropic"
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it fails
    And it prints "draft.py:1: undeclared"

  Scenario: Using a client here is a use of its plugin
    Given a file "app.py" holding "from integrations.clients.github_edit_pr import Change"
    And its integrations.json declares "github.edit-pr" in "app.py"
    When I run "integrations scan ."
    Then it succeeds

  Scenario: A file's presence can be a use
    Given a file "with-secrets.json" holding "{}"
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it fails
    And it prints "with-secrets.json:1: undeclared: with-secrets.json (bitwarden.secrets)"

  Scenario: A JSON file's top-level key can be a use
    Given a file "pubrules.json" holding "{"kind": "service", "bitwarden": {"version": 1, "project": "p"}}"
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it fails
    And it prints "pubrules.json:1: undeclared: pubrules.json:bitwarden (bitwarden.secrets)"

  Scenario: The key declared where it is passes
    Given a file "pubrules.json" holding "{"kind": "service", "bitwarden": {"version": 1, "project": "p"}}"
    And its integrations.json declares "bitwarden.secrets" in "pubrules.json"
    When I run "integrations scan ."
    Then it succeeds

  Scenario: The same file without the key, or with it only further in, is no use
    Given a file "pubrules.json" holding "{"kind": "service", "deploy": {"bitwarden": 1}}"
    And its integrations.json declares "bitwarden.secrets" in "pubrules.json"
    When I run "integrations scan ."
    Then it fails
    And it prints "stale: bitwarden.secrets: nothing in pubrules.json uses it"

  Scenario: An excluded path is not read
    Given a file "tests/fake.py" holding "https://api.linear.app/graphql"
    And its integrations.json lists "exclude" entry "path" "tests/**"
    When I run "integrations scan ."
    Then it succeeds

  Scenario: Prose and lock files are not read
    Given a file "README.md" holding "https://api.linear.app/graphql"
    And a file "package-lock.json" holding "https://api.linear.app/graphql"
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it succeeds

  Scenario: A script without a suffix is read when it has a shebang
    Given a file "deploy" holding:
      """
      #!/bin/sh
      bws run
      """
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it fails
    And it prints "deploy:2: undeclared: bws (bitwarden.secrets)"

  Scenario: No integrations.json is an error, not a pass
    Given a file "a.py" holding "print('hello')"
    When I run "integrations scan ."
    Then the exit code is 2
    And stderr mentions "integrations.json is missing"

  Scenario: A plugin the registry does not have is an error
    Given a file "a.py" holding "print('hello')"
    And its integrations.json declares "nope.nothing" in "a.py"
    When I run "integrations scan ."
    Then the exit code is 2
    And stderr mentions "nope.nothing is not a registered plugin"

  Scenario: An integrations.json that is not JSON is an error
    Given a file "integrations.json" holding "{"
    When I run "integrations scan ."
    Then the exit code is 2
    And stderr mentions "it is not JSON"

  Scenario: A path that is not a directory is an error
    When I run "integrations scan missing"
    Then the exit code is 2
    And stderr mentions "is not a directory"

  Scenario: Suggest drafts a file from what is there
    Given a file "a.py" holding "LINEAR_API_KEY"
    And a file "b.py" holding "get('https://api.newvendor.io')"
    When I run "integrations scan --suggest ."
    Then it succeeds
    And it prints ""plugin": "linear.sync""
    And stderr mentions "place: b.py:1: host api.newvendor.io is not registered"

  Scenario: Suggest names a signature several plugins share
    Given a file "a.py" holding "https://api.github.com/x"
    When I run "integrations scan --suggest ."
    Then it succeeds
    And stderr mentions "choose: a.py:1 api.github.com:"

  Scenario: A script posts to Slack without its token on the command line
    Given the environment does not set "SLACK_TOKEN"
    When I run "integrations slack post --channel U1 --text hi"
    Then the exit code is 2
    And stderr mentions "SLACK_TOKEN is not set"

  Scenario Outline: A declared program run outside Caller.run fails, naming the file and line: <what>
    Given a file "<file>" holding:
      """
      <text>
      """
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it fails
    And it prints "<file>:<line>: git is run outside Caller.run (local.tools)"
    And stderr mentions "1 outside Caller.run"

    Examples:
      | what                  | file       | line | text                                                                  |
      | a list                | src/a.py   | 1    | import subprocess; subprocess.run(["git", "status"])                   |
      | a path                | src/a.py   | 1    | import subprocess; subprocess.run(["/usr/bin/git", "status"])          |
      | text                  | src/a.py   | 1    | import subprocess; subprocess.check_output("git status", shell=True)   |
      | an f-string           | src/a.py   | 1    | import subprocess; subprocess.run(f"git log {x}", shell=True)          |
      | a name                | src/a.py   | 1    | import subprocess; argv = ["git"]; subprocess.Popen(argv + ["x"])      |
      | the args keyword      | src/a.py   | 1    | import subprocess; subprocess.run(args=("git", "x"))                   |
      | an imported name      | src/a.py   | 1    | from subprocess import run; run(["git"])                               |
      | which                 | src/a.py   | 1    | import subprocess, shutil; subprocess.run([shutil.which("git") or "x"]) |
      | os.system             | src/a.py   | 1    | import os; os.system("git status")                                     |
      | JavaScript            | src/a.mjs  | 1    | import { spawnSync } from "node:child_process"; spawnSync("git", [])   |
      | child_process.        | src/a.js   | 1    | child_process.execSync("git status")                                   |
      | Rust                  | src/a.rs   | 1    | fn f() { Command::new("git"); }                                        |

  Scenario Outline: What is no run of a declared program passes: <what>
    Given a file "<file>" holding:
      """
      <text>
      """
    And its integrations.json declares nothing
    When I run "integrations scan ."
    Then it succeeds

    Examples:
      | what                       | file              | text                                                               |
      | another program            | src/a.py          | import subprocess; subprocess.run(["ls"])                           |
      | an argv handed in          | src/a.py          | import subprocess; run = lambda argv: subprocess.run(argv)          |
      | an empty text              | src/a.py          | import subprocess; subprocess.run("")                               |
      | another call               | src/a.py          | import subprocess; subprocess.DEVNULL; other.run(["git"])           |
      | Python no parser reads     | src/a.py          | import subprocess; subprocess.run(["git"                            |
      | a suite's file             | tests/steps/a.py  | import subprocess; subprocess.run(["git"])                          |
      | a step file                | src/a.steps.mjs   | import "node:child_process"; spawnSync("git")                       |
      | a regex's exec             | src/a.js          | "child_process"; /x/.exec("git status")                             |
      | a comment                  | src/a.js          | // child_process: spawnSync("git")                                  |
      | JavaScript with no runs    | src/a.js          | exec("git status")                                                  |
      | a Rust crate's own tests   | src/a.rs          | #[cfg(test)] mod t { fn f() { Command::new("git"); } }              |

  Scenario: An exception lets a program be run until its day
    Given a file "src/a.py" holding "import subprocess; subprocess.run(['git'])"
    And its integrations.json excepts "git" in "src/a.py" until "2026-12-31"
    When the scan is run on "2026-12-31"
    Then the result's "outside" is "[]"
    And the result's "excepted" is "1"
    And the result's "stale" is "[]"

  Scenario: An exception past its day fails, saying so
    Given a file "src/a.py" holding "import subprocess; subprocess.run(['git'])"
    And its integrations.json excepts "git" in "src/a.py" until "2026-12-30"
    When the scan is run on "2026-12-31"
    Then the result's "outside" includes "src/a.py:1: git is run outside Caller.run (local.tools), and its exception ended on 2026-12-30"

  Scenario: An exception that covers nothing is stale
    Given a file "src/a.py" holding "print()"
    And its integrations.json excepts "git" in "src/a.py" until "2026-12-31"
    When the scan is run on "2026-12-01"
    Then the result's "stale" includes "outside_caller: nothing in src/a.py runs git outside Caller.run"

  Scenario: A use routed through the shim is a use, and its runs pass
    Given a file "src/a.rs" holding "fn f() { Command::new("gh"); }"
    And its integrations.json declares "github.repo-ops" in "src/a.rs" with the route "shim"
    When I run "integrations scan ."
    Then it succeeds

  Scenario: A use routed through the shim covers its own plugin's programs only
    Given a file "src/a.rs" holding "fn f() { Command::new("git"); Command::new("gh"); }"
    And its integrations.json declares "github.repo-ops" in "src/a.rs" with the route "shim"
    When I run "integrations scan ."
    Then it fails
    And it prints "src/a.rs:1: git is run outside Caller.run (local.tools)"
    And it does not print "gh is run outside"

  Scenario: A plugin with no program has nothing to route through the shim
    Given its integrations.json declares "slack.post" in "a" with the route "shim"
    When I run "integrations scan ."
    Then it fails
    And stderr mentions "slack.post has no program for a shim to stand in for"

  Scenario: A use naming an operation its plugin does not have is an error
    Given a file "integrations.json" holding "{"uses": [{"plugin": "slack.post", "paths": ["a"], "operations": ["nope"]}]}"
    When I run "integrations scan ."
    Then it fails
    And stderr mentions "slack.post has no operation nope"

  Scenario Outline: The named exceptions are their own repository's files: <name>, <file>
    Given a file "pyproject.toml" holding "name = "<name>""
    And a file "<file>" holding "import subprocess; subprocess.run(['git'])"
    And its integrations.json declares nothing
    When the scan is run on "2026-12-01"
    Then the result's "count" is "<count>"

    Examples:
      | name         | file                        | count |
      | pubtestrules | src/pubtest/record_branch.py | 0    |
      | another      | src/pubtest/record_branch.py | 1    |
      | pubtestrules | src/pubtest/other.py         | 1    |
      | pubint       | src/integrations/calls.py    | 0    |
      | integrations | src/integrations/calls.py    | 1    |

  Scenario: Migrating writes the newest version, and excepts what is run outside Caller.run
    Given a file "src/a.py" holding "import subprocess; subprocess.run(['git'])"
    And a file "integrations.json" holding "{"uses": [], "own_hosts": ["mine.example"]}"
    When I run "integrations migrate --except-until 2026-12-31 --reason later"
    Then it succeeds
    And it prints "integrations.json: brought to version 2"
    And the JSON in "integrations.json" is:
      """
      {"version": 2, "uses": [], "own_hosts": ["mine.example"],
       "outside_caller": [{"path": "src/a.py", "program": "git", "until": "2027-03-31", "reason": "later"}]}
      """

  Scenario Outline: Migrating renews an exception that ends on the previous last day, and no other: <until>
    Given a file "integrations.json" holding "{"version": 2, "uses": [], "outside_caller": [{"path": "src/a.py", "program": "git", "until": "<until>", "reason": "why"}]}"
    When I run "integrations migrate"
    Then it succeeds
    And the JSON in "integrations.json" is:
      """
      {"version": 2, "uses": [], "outside_caller": [{"path": "src/a.py", "program": "git", "until": "<becomes>", "reason": "why"}]}
      """

    Examples:
      | until      | becomes    |
      | 2026-12-31 | 2027-03-31 |
      | 2026-12-30 | 2026-12-30 |
      | 2027-01-31 | 2027-01-31 |

  Scenario: Migrating a file at the newest version changes nothing
    Given a file "integrations.json" holding "{"version": 2, "uses": []}"
    When I run "integrations migrate --except-until 2026-12-31"
    Then it succeeds
    And it prints "nothing to change"
    And the file "integrations.json" holds "{"version": 2, "uses": []}"

  Scenario: Migrating with --check changes nothing, and fails when there is something to change
    Given a file "integrations.json" holding "{"uses": []}"
    When I run "integrations migrate --check"
    Then it fails
    And stderr mentions "run `integrations migrate` to bring it to version 2"
    And the file "integrations.json" holds "{"uses": []}"

  Scenario Outline: What cannot be migrated is an error, and stays as it was: <why>
    Given a file "integrations.json" holding "<text>"
    When I run "integrations migrate <flags>"
    Then the exit code is 2
    And stderr mentions "<says>"
    And the file "integrations.json" holds "<text>"

    Examples:
      | why              | text           | flags                     | says                                |
      | not JSON         | {              |                           | it is not JSON                      |
      | not an object    | []             |                           | it must be a JSON object            |
      | a later version  | {"version": 9} |                           | version must be 2                   |
      | past the last day | {"uses": []}  | --except-until 2027-04-01 | may be no later than 2027-03-31     |

  Scenario: No integrations.json to migrate is an error
    When I run "integrations migrate"
    Then the exit code is 2
    And stderr mentions "integrations.json is missing"
