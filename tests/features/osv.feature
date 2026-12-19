Feature: The OSV client: advisories for locked package versions
  `Osv.advisories(packages)` asks OSV's public `querybatch`, through
  osv.audit's `query` operation, which advisories affect each locked
  version, then reads each advisory once through `advisory`. It returns one
  advisory per advisory and package asked about, with the package's
  affected ranges, its aliases and its source, in the shape pubfleet's
  `floors --propose` takes. It sends a User-Agent and no token.

  The fake service's answers are hand-written from OSV's documented API
  (https://google.github.io/osv.dev/api/): api.osv.dev is not reachable from
  where they were written. A real exchange from a laptop on 2026-12-19 (curl:
  querybatch for minimatch 11.0.8 and 11.0.10 and semver 7.8.5, then each
  advisory) matched the minimatch answers below field for field, and showed
  GitHub's records listing a package once per range; that scenario transcribes
  it. `pubtest record` makes them real recordings (integrations' record mode
  runs only under pubtest).

  Background:
    Given the "api.osv.dev" service answers "GET /v1/vulns/GHSA-3924-r96c-gp9w" with 200 and:
      """
      {"id": "GHSA-3924-r96c-gp9w", "aliases": ["CVE-2026-141514"],
       "database_specific": {"github_reviewed": true},
       "affected": [{"package": {"ecosystem": "npm", "name": "minimatch"},
                     "ranges": [{"type": "SEMVER", "events": [{"introduced": "11.0.6"}, {"fixed": "11.0.10"}]}]}]}
      """

  Scenario: A reviewed GitHub advisory for a locked npm version
    Given the "api.osv.dev" service answers "POST /v1/querybatch" with 200 and:
      """
      {"results": [{"vulns": [{"id": "GHSA-3924-r96c-gp9w", "modified": "2026-12-10T00:00:00Z"}]}]}
      """
    When OSV is asked about "npm" "minimatch" "11.0.8"
    Then the advisories are:
      """
      [{"id": "GHSA-3924-r96c-gp9w", "ecosystem": "npm", "package": "minimatch",
        "affected": [{"introduced": "11.0.6", "fixed": "11.0.10"}],
        "source": "ghsa-reviewed", "aliases": ["CVE-2026-141514"]}]
      """
    And the "api.osv.dev" service was sent:
      """
      {"queries":[{"package":{"ecosystem":"npm","name":"minimatch"},"version":"11.0.8"}]}
      """
    And every request to the "api.osv.dev" service carried the header "User-Agent" set to "integrations (https://github.com/Sustenaut/integrations)"
    And the calls recorded are:
      | plugin    | operation | outcome |
      | osv.audit | query     | ok      |
      | osv.audit | advisory  | ok      |

  Scenario: A version no advisory affects gives none, and reads no advisory
    Given the "api.osv.dev" service answers "POST /v1/querybatch" with 200 and:
      """
      {"results": [{}]}
      """
    When OSV is asked about "npm" "minimatch" "11.0.10"
    Then there are no advisories
    And the "api.osv.dev" service was asked "POST /v1/querybatch" 1 times

  Scenario Outline: Each source is named, and only by OSV's own record
    Given the "api.osv.dev" service answers "POST /v1/querybatch" with 200 and:
      """
      {"results": [{"vulns": [{"id": "<id>"}]}]}
      """
    And the "api.osv.dev" service answers "GET /v1/vulns/<id>" with 200 and:
      """
      {"id": "<id>", "database_specific": {"github_reviewed": <reviewed>},
       "affected": [{"package": {"ecosystem": "<osv>", "name": "pkg"},
                     "ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"fixed": "2.0.0"}]}]}]}
      """
    When OSV is asked about "<fleet>" "pkg" "1.0.0"
    Then the one advisory's source is "<source>"

    Examples:
      | id                  | reviewed | osv       | fleet  | source        |
      | RUSTSEC-2026-0001   | false    | crates.io | crates | rustsec       |
      | PYSEC-2026-1        | false    | PyPI      | pypi   | pysec         |
      | GHSA-aaaa-bbbb-cccc | true     | npm       | npm    | ghsa-reviewed |
      | GHSA-aaaa-bbbb-cccd | false    | npm       | npm    | other         |
      | OSV-2026-1          | false    | npm       | npm    | other         |

  Scenario: Ranges follow OSV's events; commits and other packages are left out
    Given the "api.osv.dev" service answers "POST /v1/querybatch" with 200 and:
      """
      {"results": [{"vulns": [{"id": "GHSA-rfgr-cjwv-66j6"}]}]}
      """
    And the "api.osv.dev" service answers "GET /v1/vulns/GHSA-rfgr-cjwv-66j6" with 200 and:
      """
      {"id": "GHSA-rfgr-cjwv-66j6", "database_specific": {"github_reviewed": true},
       "affected": [
         {"package": {"ecosystem": "npm", "name": "semver"},
          "ranges": [{"type": "GIT", "events": [{"introduced": "abc"}, {"fixed": "def"}]},
                     {"type": "SEMVER", "events": [{"introduced": "0"}, {"fixed": "5.7.3"},
                                                   {"introduced": "6.0.0"}, {"fixed": "6.3.2"},
                                                   {"introduced": "7.0.0"}, {"last_affected": "7.8.5"},
                                                   {"introduced": "9.0.0"}]}]},
         {"package": {"ecosystem": "npm", "name": "not-asked"},
          "ranges": [{"type": "SEMVER", "events": [{"introduced": "0"}, {"fixed": "1.0.0"}]}]}]}
      """
    When OSV is asked about "npm" "semver" "7.8.5"
    Then the one advisory's ranges are:
      """
      [{"introduced": "0", "fixed": "5.7.3"}, {"introduced": "6.0.0", "fixed": "6.3.2"},
       {"introduced": "7.0.0", "last_affected": "7.8.5"}, {"introduced": "9.0.0"}]
      """

  Scenario: An advisory its database withdrew says so, with OSV's time
    Given the "api.osv.dev" service answers "POST /v1/querybatch" with 200 and:
      """
      {"results": [{"vulns": [{"id": "GHSA-aaaa-bbbb-cccc"}]}]}
      """
    And the "api.osv.dev" service answers "GET /v1/vulns/GHSA-aaaa-bbbb-cccc" with 200 and:
      """
      {"id": "GHSA-aaaa-bbbb-cccc", "withdrawn": "2026-12-12T08:00:00Z", "database_specific": {"github_reviewed": true},
       "affected": [{"package": {"ecosystem": "npm", "name": "a"},
                     "ranges": [{"type": "SEMVER", "events": [{"introduced": "0"}, {"fixed": "2.0.0"}]}]}]}
      """
    When OSV is asked about "npm" "a" "1.0.0"
    Then the one advisory was withdrawn at "2026-12-12T08:00:00Z"

  Scenario: An advisory still standing has no withdrawn time
    Given the "api.osv.dev" service answers "POST /v1/querybatch" with 200 and:
      """
      {"results": [{"vulns": [{"id": "GHSA-3924-r96c-gp9w"}]}]}
      """
    When OSV is asked about "npm" "minimatch" "11.0.8"
    Then the one advisory was not withdrawn

  Scenario: Of the advisories a floor names, those withdrawn since are told, each read once
    Given the "api.osv.dev" service answers "GET /v1/vulns/GHSA-aaaa-bbbb-cccc" with 200 and:
      """
      {"id": "GHSA-aaaa-bbbb-cccc", "withdrawn": "2026-12-12T08:00:00Z", "affected": []}
      """
    When OSV is asked which of "GHSA-3924-r96c-gp9w, GHSA-aaaa-bbbb-cccc, GHSA-aaaa-bbbb-cccc" were withdrawn
    Then the withdrawn advisories are:
      """
      {"GHSA-aaaa-bbbb-cccc": "2026-12-12T08:00:00Z"}
      """
    And the "api.osv.dev" service was asked "GET /v1/vulns/GHSA-aaaa-bbbb-cccc" 1 times
    And the calls recorded are:
      | plugin    | operation | outcome |
      | osv.audit | advisory  | ok      |
      | osv.audit | advisory  | ok      |

  Scenario: A withdrawn time that is not a time is refused
    Given the "api.osv.dev" service answers "GET /v1/vulns/GHSA-aaaa-bbbb-cccc" with 200 and:
      """
      {"id": "GHSA-aaaa-bbbb-cccc", "withdrawn": 5, "affected": []}
      """
    When OSV is asked which of "GHSA-aaaa-bbbb-cccc" were withdrawn
    Then it is refused, saying "has withdrawn 5"
    And the error is "Refused"

  Scenario: The fake tells what it was told was withdrawn
    When the fake is asked which of "GHSA-aaaa-bbbb-cccc, GHSA-3924-r96c-gp9w" were withdrawn, knowing GHSA-aaaa-bbbb-cccc was
    Then the withdrawn advisories are:
      """
      {"GHSA-aaaa-bbbb-cccc": "2026-12-12T08:00:00Z"}
      """

  Scenario: One package listed in several affected entries is one advisory with every range
    # As OSV answered for GHSA-rfgr-cjwv-66j6 on 2026-12-19 (curl from a laptop; the
    # fields that matter, transcribed): GitHub's record gives each range its own entry.
    Given the "api.osv.dev" service answers "POST /v1/querybatch" with 200 and:
      """
      {"results": [{"vulns": [{"id": "GHSA-rfgr-cjwv-66j6", "modified": "2026-12-15T21:30:07.545424Z"}]}]}
      """
    And the "api.osv.dev" service answers "GET /v1/vulns/GHSA-rfgr-cjwv-66j6" with 200 and:
      """
      {"id": "GHSA-rfgr-cjwv-66j6", "aliases": ["CVE-2026-137201"],
       "database_specific": {"cwe_ids": ["CWE-400", "CWE-770"], "severity": "MODERATE", "github_reviewed": true,
                             "github_reviewed_at": "2026-12-15T21:16:58Z", "nvd_published_at": "2026-12-15T18:17:52Z"},
       "affected": [
         {"package": {"name": "semver", "ecosystem": "npm", "purl": "pkg:npm/semver"},
          "ranges": [{"type": "SEMVER", "events": [{"introduced": "0"}, {"fixed": "5.7.3"}]}]},
         {"package": {"name": "semver", "ecosystem": "npm", "purl": "pkg:npm/semver"},
          "ranges": [{"type": "SEMVER", "events": [{"introduced": "6.0.0"}, {"fixed": "6.3.2"}]}]},
         {"package": {"name": "semver", "ecosystem": "npm", "purl": "pkg:npm/semver"},
          "ranges": [{"type": "SEMVER", "events": [{"introduced": "7.0.0"}, {"fixed": "7.8.6"}]}]}]}
      """
    When OSV is asked about "npm" "semver" "7.8.5"
    Then the advisories are:
      """
      [{"id": "GHSA-rfgr-cjwv-66j6", "ecosystem": "npm", "package": "semver",
        "affected": [{"introduced": "0", "fixed": "5.7.3"}, {"introduced": "6.0.0", "fixed": "6.3.2"},
                     {"introduced": "7.0.0", "fixed": "7.8.6"}],
        "source": "ghsa-reviewed", "aliases": ["CVE-2026-137201"]}]
      """

  Scenario: An advisory naming two packages counts only for the one whose query it hit
    Given the "api.osv.dev" service answers "POST /v1/querybatch" with 200 and:
      """
      {"results": [{"vulns": [{"id": "GHSA-aaaa-bbbb-cccc"}]}, {}]}
      """
    And the "api.osv.dev" service answers "GET /v1/vulns/GHSA-aaaa-bbbb-cccc" with 200 and:
      """
      {"id": "GHSA-aaaa-bbbb-cccc", "database_specific": {"github_reviewed": true},
       "affected": [{"package": {"ecosystem": "npm", "name": "a"},
                     "ranges": [{"type": "SEMVER", "events": [{"introduced": "0"}, {"fixed": "2.0.0"}]}]},
                    {"package": {"ecosystem": "npm", "name": "b"},
                     "ranges": [{"type": "SEMVER", "events": [{"introduced": "0"}, {"fixed": "2.0.0"}]}]}]}
      """
    When OSV is asked about both "npm" "a" "1.0.0" and "npm" "b" "3.0.0"
    Then the one advisory's package is "a"

  Scenario: An advisory two packages share is read once
    Given the "api.osv.dev" service answers "POST /v1/querybatch" with 200 and:
      """
      {"results": [{"vulns": [{"id": "GHSA-3924-r96c-gp9w"}]}, {"vulns": [{"id": "GHSA-3924-r96c-gp9w"}]}]}
      """
    When OSV is asked about both "npm" "minimatch" "11.0.8" and "npm" "minimatch" "11.0.7"
    Then the "api.osv.dev" service was asked "GET /v1/vulns/GHSA-3924-r96c-gp9w" 1 times

  Scenario: A query OSV pages is asked again with its page token
    Given the "api.osv.dev" service answers "POST /v1/querybatch" with 200 and:
      """
      {"results": [{"vulns": [{"id": "GHSA-3924-r96c-gp9w"}], "next_page_token": "p2"}]}
      """
    When OSV is asked about "npm" "minimatch" "11.0.8"
    Then it is refused, saying "OSV still had pages after 20"
    And the "api.osv.dev" service was asked "POST /v1/querybatch" 20 times

  Scenario Outline: OSV failing or busy, after every try, is unavailable
    Given the "api.osv.dev" service answers "POST /v1/querybatch" with <status>
    When OSV is asked about "npm" "minimatch" "11.0.8"
    Then it is refused, saying "osv.audit query: HTTP <status>"
    And the error is "Unavailable"

    Examples:
      | status |
      | 503    |
      | 429    |

  Scenario: An answer that is not OSV's is refused
    Given the "api.osv.dev" service answers "POST /v1/querybatch" with 200 and:
      """
      {"results": []}
      """
    When OSV is asked about "npm" "minimatch" "11.0.8"
    Then it is refused, saying "OSV answered 0 results for 1 queries"
    And the error is "Refused"

  Scenario: An ecosystem the fleet does not name is refused before asking
    When OSV is asked about "maven" "junit" "4.0"
    Then it is refused, saying "is not one of npm, crates, pypi"
    And no call was recorded

  Scenario: The fake answers from its list
    When the fake is asked about "npm" "minimatch" "11.0.8", knowing GHSA-3924-r96c-gp9w affects it
    Then the one advisory's source is "ghsa-reviewed"
