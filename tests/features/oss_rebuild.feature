Feature: integrations.clients.oss_rebuild says what OSS Rebuild built a release from
  Its statement is believed only when its key signed it and it is about these bytes of
  this release. The statements here are signed with a key made for the test.

  Background:
    Given OSS Rebuild has a signed statement of "left-1.3.0.tgz" of npm's "left" 1.3.0

  Scenario: A release that was rebuilt names its repository and commit
    When OSS Rebuild is asked about the archive
    Then the result's "repository" is "https://github.com/left/left"
    And the result's "commit" is "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    And it covers "package/index.js"

  Scenario: A PyPI name is asked for in PyPI's one spelling
    Given OSS Rebuild has a signed statement of "Left_Pad-1.0.tar.gz" of pypi's "left-pad" 1.0
    When OSS Rebuild is asked about the archive as "Left_Pad"
    Then the result's "repository" is "https://github.com/left/left"

  Scenario: What is set aside in every package isn't covered
    When OSS Rebuild is asked about the archive
    Then of the files "a-1.dist-info/RECORD a-1.dist-info/sboms/a.json a-1.dist-info/METADATA a-1/.cargo_vcs_info.json a-1/Cargo.toml" it covers "a-1.dist-info/METADATA a-1/Cargo.toml"

  Scenario: One it has no statement of
    Given OSS Rebuild has no statement
    When OSS Rebuild is asked about the archive
    Then the result is empty

  Scenario Outline: A statement that can't be believed is refused: <what>
    Given in the statement <change>
    When OSS Rebuild is asked about the archive
    Then it is refused, saying "<says>"

    Examples:
      | what                            | change                                      | says                                |
      | not signed with the key         | the signatures are another key's            | isn't signed with OSS Rebuild's key |
      | changed after it was signed     | the payload is changed after it was signed  | isn't signed with OSS Rebuild's key |
      | not an envelope                 | a line is no envelope                       | is no signed envelope               |
      | about other bytes               | the archive has another digest              | is not about these bytes            |
      | another package's build         | the rebuilt package is "right"              | is not about these bytes            |
      | the two don't belong together   | the rebuilt file has another digest         | is not about these bytes            |
      | only the first of the two       | the second statement is missing             | is not about these bytes            |
      | no commit                       | the source is at "v1.3.0"                   | names no repository and commit      |
      | not what we know                | the source is missing                       | names no repository and commit      |
      | a shape we don't know           | the second statement has no parameters      | can't be read: KeyError             |

  Scenario Outline: What a definition set aside isn't covered: <aside>
    Given in the statement a definition sets aside <aside>
    When OSS Rebuild is asked about the archive
    Then of the files "package/AUTHORS package/lib/a.js package/lib/deep/b.js" it covers "<covered>"

    Examples:
      | aside                                                                      | covered                                                     |
      | {"Config": {"ExcludePath": {"Paths": ["*/AUTHORS"]}, "ReplacePattern": null}} | package/lib/a.js package/lib/deep/b.js                  |
      | {"exclude_path": {"paths": ["package/lib/*"]}}                             | package/AUTHORS package/lib/deep/b.js                       |
      | {"replace_pattern": {"paths": ["**/*.js"], "pattern": "x", "replace": ""}} | package/AUTHORS                                             |
      | {"exclude_path": {"paths": ["package/[a-l]*"]}}                            |                                                             |
      | {"something_new": {}}                                                      |                                                             |

  Scenario: The fake answers by archive
    When a fake that has rebuilt "left-1.3.0.tgz" is asked about it and another
    Then the result is the first's only
