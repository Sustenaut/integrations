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
      {"info": {"name": "Left", "version": "1.3.0"}, "urls": [
        {"filename": "left-1.3.tar.gz", "url": "https://files.pythonhosted.org/p/left-1.3.tar.gz", "size": 9, "digests": {"sha256": "aa"}},
        {"filename": "left-1.3-py3-none-any.whl", "url": "https://files.pythonhosted.org/p/left.whl", "size": 7, "digests": {"sha256": "bb"}}]}
      """
    When the release "1.3" of "left" is asked for on "pypi"
    Then its files are:
      | name                      | url                                              | hashes    | size |
      | left-1.3.tar.gz           | https://files.pythonhosted.org/p/left-1.3.tar.gz | sha256:aa | 9    |
      | left-1.3-py3-none-any.whl | https://files.pythonhosted.org/p/left.whl        | sha256:bb | 7    |

  Scenario: A release on crates.io
    Given the "crates.io" service answers "GET /api/v1/crates/left-own/1.3.0" with 200 and:
      """
      {"version": {"crate": "left_own", "num": "1.3.0", "checksum": "cc", "crate_size": 8}}
      """
    When the release "1.3.0" of "left-own" is asked for on "crates"
    Then its files are:
      | name                 | url                                                           | hashes    | size |
      | left_own-1.3.0.crate | https://static.crates.io/crates/left_own/left_own-1.3.0.crate | sha256:cc | 8    |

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
      | an answer that is no release | 200    | its answer for left 1.3.0 is no release: KeyError |
      | a no                         | 403    | it answered 403 for left 1.3.0        |
      | a busy registry              | 503    | HTTP 503                              |

  Scenario Outline: An answer about another release is refused: <answer>
    Given the "registry.npmjs.org" service answers "GET /left/<asked>" with 200 and:
      """
      {<answer>, "dist": {"tarball": "https://registry.npmjs.org/left/-/left.tgz"}}
      """
    When the release "<asked>" of "left" is asked for on "npm"
    Then it is refused, saying "asked for left <asked>, it answered with"

    Examples:
      | asked  | answer                               |
      | 1.3.0  | "name": "other", "version": "1.3.0"  |
      | 1.3.0  | "name": "left", "version": "9.9.9"   |
      | latest | "name": "left", "version": "1.3.0"   |

  Scenario Outline: PyPI spells a version its own way: <asked> is <own>
    Given the "pypi.org" service answers "GET /pypi/left-own/<asked>/json" with 200 and:
      """
      {"info": {"name": "left.own", "version": "<own>"}, "urls": []}
      """
    When the release "<asked>" of "Left_Own" is asked for on "pypi"
    Then the result's "version" is "<own>"

    Examples:
      | asked      | own        |
      | 1.16       | 1.16.0     |
      | 1.0-beta.2 | 1.0b2      |
      | 1.0c1      | 1.0rc1     |
      | 1.0.dev    | 1.0.0.dev0 |
      | 1.0-rev3   | 1.0.post3  |

  Scenario Outline: Another version on PyPI is refused: <own> for <asked>
    Given the "pypi.org" service answers "GET /pypi/left/<asked>/json" with 200 and:
      """
      {"info": {"name": "left", "version": "<own>"}, "urls": []}
      """
    When the release "<asked>" of "left" is asked for on "pypi"
    Then it is refused, saying "asked for left <asked>, it answered with left <own>"

    Examples:
      | asked | own    |
      | 1.1   | 1.10   |
      | 1.0   | 1.0rc1 |
      | 1.0a1 | 1.0b1  |

  Scenario: JSON nested without end is no release
    Given the "registry.npmjs.org" service answers "GET /left/1.3.0" with JSON nested 200000 deep
    When the release "1.3.0" of "left" is asked for on "npm"
    Then it is refused, saying "its answer for left 1.3.0 is no release: RecursionError"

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
    When the archive "https://files.pythonhosted.org/p/left.whl" is read from "pypi", with the hash of "its bytes"
    Then the bytes are "its bytes"
    And the calls recorded are:
      | plugin       | operation | outcome |
      | pypi.publish | archive   | ok      |

  Scenario Outline: Where <ecosystem> says a file was built from, in <form>
    Given "<ecosystem>" keeps provenance of "its bytes" in the form "<form>", from "https://github.com/left/pad" at "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    When the provenance of "its bytes" is asked for on "<ecosystem>"
    Then the result's "repository" is "https://github.com/left/pad"
    And the result's "commit" is "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"

    Examples:
      | ecosystem | form            |
      | npm       | SLSA 1          |
      | npm       | SLSA 0.2        |
      | pypi      | the certificate |

  Scenario Outline: Provenance that isn't about the file is refused: <what>
    Given "<ecosystem>" keeps provenance of "<bytes>" in the form "<form>", from "https://github.com/left/pad" at "<commit>"
    When the provenance of "its bytes" is asked for on "<ecosystem>"
    Then it is refused, saying "is no provenance"

    Examples:
      | what                  | ecosystem | bytes     | form            | commit                                   |
      | other bytes, npm      | npm       | other     | SLSA 1          | aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa |
      | other bytes, PyPI     | pypi      | other     | the certificate | aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa |
      | a branch, no commit   | npm       | its bytes | SLSA 1          | main                                     |
      | none of what we know  | npm       | its bytes | another         | main                                     |

  Scenario: Without cryptography PyPI's can't be read
    Given "pypi" keeps provenance of "its bytes" in the form "the certificate", from "https://github.com/left/pad" at "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    And cryptography isn't installed
    When the provenance of "its bytes" is asked for on "pypi"
    Then it is refused, saying "install pubint[evidence]"

  Scenario Outline: A file with no provenance has none, on <ecosystem>
    When the provenance of "its bytes" is asked for on "<ecosystem>"
    Then the result is empty

    Examples:
      | ecosystem |
      | npm       |
      | pypi      |
      | crates    |

  Scenario Outline: An archive <what> is refused
    Given the "files.pythonhosted.org" service answers "GET /p/left.whl" with 200 and:
      """
      its bytes
      """
    When the archive "https://files.pythonhosted.org/p/left.whl" is read from "pypi", <how>
    Then it is refused, saying "<says>"

    Examples:
      | what                  | how                          | says                      |
      | with another hash     | with the hash of "other"     | has none of the hashes given |
      | with no hash to check | with no hash                 | has none of the hashes given |

  Scenario: An archive that is not there is refused
    Given the "static.crates.io" service answers "GET /crates/left/left-1.crate" with 403
    When the archive "https://static.crates.io/crates/left/left-1.crate" is read from "crates", with the hash of "its bytes"
    Then it is refused, saying "it answered 403"

  Scenario Outline: An archive elsewhere is refused before asking: <url>
    When the archive "<url>" is read from "npm", with the hash of "its bytes"
    Then it is refused, saying "is not on registry.npmjs.org"
    And no call was recorded

    Examples:
      | url                                              |
      | https://example.org/left.tgz                     |
      | http://registry.npmjs.org/left.tgz               |
      | https://registry.npmjs.org@example.org/left.tgz  |
      | https://registry.npmjs.org:8080/left.tgz         |
      | https://registry.npmjs.org/left 1.tgz            |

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
      | does not | sha256:360f84035942243c6a36537ae2f8673485e6c04455a0a85a0db19690f2541480 sha512:aa |
      | does     | sha256:360f84035942243c6a36537ae2f8673485e6c04455a0a85a0db19690f2541480 sha256:aa |

  Scenario: The fake answers from its lists
    When the fake registries are asked for "left" 1.3.0, knowing it with the bytes "its bytes"
    Then the bytes are "its bytes"
    And the fake refuses another release, archive, hash or a larger file
