Feature: The registries client: one release of a package, and its files
  `Registries.release(ecosystem, name, version)` asks npm, PyPI or crates.io for
  one release, through the `release` operation of npm.publish, pypi.publish or
  crates-io.publish, and gives its files with their hashes. `archive` reads one of
  them, through `archive`. Neither sends a token.

  Scenario: A release on npm
    Given the "registry.npmjs.org" service answers "GET /@a%2Fleft/1.3.0" with 200 and:
      """
      {"name": "@a/left", "version": "1.3.0", "dist": {"integrity": "sha512-abc",
       "tarball": "https://registry.npmjs.org/@a/left/-/left-1.3.0.tgz"}}
      """
    When the release "1.3.0" of "@a/left" is asked for on "npm"
    Then its files are:
      | name           | url                                                  | hashes     | size |
      | left-1.3.0.tgz | https://registry.npmjs.org/@a/left/-/left-1.3.0.tgz | sha512-abc |      |
    And every request to the "registry.npmjs.org" service carried the header "User-Agent" set to "integrations (https://github.com/Sustenaut/integrations)"
    And the calls recorded are:
      | plugin      | operation | outcome |
      | npm.publish | release   | ok      |

  Scenario: A release on PyPI has several files
    Given the "pypi.org" service answers "GET /pypi/left/1.3/json" with 200 and:
      """
      {"info": {}, "urls": [
        {"filename": "left-1.3.tar.gz", "url": "https://files.pythonhosted.org/p/left-1.3.tar.gz", "size": 9, "digests": {"sha256": "aa"}},
        {"filename": "left-1.3-py3-none-any.whl", "url": "https://files.pythonhosted.org/p/left.whl", "size": 7, "digests": {"sha256": "bb"}}]}
      """
    When the release "1.3" of "left" is asked for on "pypi"
    Then its files are:
      | name                      | url                                              | hashes    | size |
      | left-1.3.tar.gz           | https://files.pythonhosted.org/p/left-1.3.tar.gz | sha256:aa | 9    |
      | left-1.3-py3-none-any.whl | https://files.pythonhosted.org/p/left.whl        | sha256:bb | 7    |

  Scenario: A release on crates.io
    Given the "crates.io" service answers "GET /api/v1/crates/left/1.3.0" with 200 and:
      """
      {"version": {"num": "1.3.0", "checksum": "cc", "crate_size": 8}}
      """
    When the release "1.3.0" of "left" is asked for on "crates"
    Then its files are:
      | name             | url                                                      | hashes    | size |
      | left-1.3.0.crate | https://static.crates.io/crates/left/left-1.3.0.crate | sha256:cc | 8    |

  Scenario: A release the registry does not have is none
    Given the "registry.npmjs.org" service answers "GET /left/9.9.9" with 404
    When the release "9.9.9" of "left" is asked for on "npm"
    Then the result is empty

  Scenario Outline: <what> is refused, or unavailable
    Given the "registry.npmjs.org" service answers "GET /left/1.3.0" with <status> and:
      """
      {"error": "no"}
      """
    When the release "1.3.0" of "left" is asked for on "npm"
    Then it is refused, saying "npm.publish release: <says>"

    Examples:
      | what                         | status | says                                  |
      | an answer that is no release | 200    | its answer for left 1.3.0 is no release |
      | a no                         | 403    | it answered 403 for left 1.3.0        |
      | a busy registry              | 503    | HTTP 503                              |

  Scenario Outline: A name or version no registry has is refused before asking: <name> <version>
    When the release "<version>" of "<name>" is asked for on "<ecosystem>"
    Then it is refused, saying "is not a release's name and version"
    And no call was recorded

    Examples:
      | ecosystem | name     | version |
      | npm       | ../left  | 1.0.0   |
      | npm       | @a/b/c   | 1.0.0   |
      | pypi      | left?a   | 1.0     |
      | crates    | left/own | 1.0.0   |
      | npm       | left     | ../1    |

  Scenario: An archive's bytes
    Given the "files.pythonhosted.org" service answers "GET /p/left.whl" with 200 and:
      """
      its bytes
      """
    When the archive "https://files.pythonhosted.org/p/left.whl" is read from "pypi"
    Then the bytes are "its bytes"
    And the calls recorded are:
      | plugin       | operation | outcome |
      | pypi.publish | archive   | ok      |

  Scenario: An archive that is not there is refused
    Given the "static.crates.io" service answers "GET /crates/left/left-1.crate" with 403
    When the archive "https://static.crates.io/crates/left/left-1.crate" is read from "crates"
    Then it is refused, saying "it answered 403"

  Scenario Outline: An archive elsewhere is refused before asking: <url>
    When the archive "<url>" is read from "npm"
    Then it is refused, saying "is not on registry.npmjs.org"
    And no call was recorded

    Examples:
      | url                                              |
      | https://example.org/left.tgz                     |
      | http://registry.npmjs.org/left.tgz               |
      | https://registry.npmjs.org@example.org/left.tgz  |
      | https://registry.npmjs.org:8080/left.tgz         |

  Scenario Outline: "left" <does> match <hash>
    When "left" is held against the hash "<hash>"
    Then it <does> match

    Examples:
      | does     | hash                                                                    |
      | does     | sha256:360f84035942243c6a36537ae2f8673485e6c04455a0a85a0db19690f2541480 |
      | does     | sha256-Ng+EA1lCJDxqNlN64vhnNIXmwERVoKhaDbGWkPJUFIA=                     |
      | does not | sha256:aa                                                               |
      | does not | sha1-ZCBbmuvzV0a5yBCV7mDtCVyy6RA=                                       |
      | does not | left                                                                    |

  Scenario: The fake answers from its lists
    When the fake registries are asked for "left" 1.3.0, knowing it with the bytes "its bytes"
    Then the bytes are "its bytes"
    And the fake knows no other release or archive
