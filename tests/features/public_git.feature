Feature: integrations.clients.public_git reads public repositories without a sign-in
  A package names its own repository, so the address is a stranger's. Only a plain
  https one on a host we know is taken, and git gets nothing of this machine's.

  Scenario Outline: The ways a package writes its repository: <said>
    When the address "<said>" is read
    Then the result is "<address>"

    Examples:
      | said                                                 | address                      |
      | git+https://github.com/left/pad.git                  | https://github.com/left/pad  |
      | git://github.com/left/pad.git#main                   | https://github.com/left/pad  |
      | git@github.com:left/pad.git                          | https://github.com/left/pad  |
      | git+ssh://git@github.com/left/pad.git                | https://github.com/left/pad  |
      | github:left/pad                                      | https://github.com/left/pad  |
      | left/pad                                             | https://github.com/left/pad  |
      | https://www.github.com/left/pad/tree/main/packages/a | https://github.com/left/pad  |
      | https://gitlab.com/a/b/pad/-/tree/main               | https://gitlab.com/a/b/pad   |

  Scenario Outline: An address that is anything else is refused: <said>
    When the address "<said>" is read
    Then it is refused, saying "is no public repository on"

    Examples:
      | said                                  |
      | https://example.com/left/pad          |
      | https://github.com@example.com/a/b    |
      | https://me:secret@github.com/a/b      |
      | https://github.com:444/a/b            |
      | https://github.com/left               |
      | https://github.com/../pad             |
      | file:///etc/passwd                    |
      | ext::sh -c id                         |
      | --upload-pack=id                      |

  Rule: A commit is the project's when a branch or a tag has it

    Background:
      Given the repository "https://github.com/left/pad" with the history:
        | commit | parent | file       | text    | ref               |
        | first  |        | index.js   | one     |                   |
        | second | first  | index.js   | two     | refs/tags/v2.0.0  |
        | third  | second | lib/a b.js | three   | refs/heads/main   |
        | side   | first  | index.js   | side    | refs/heads/next   |
        | pull   | first  | index.js   | evil    | refs/pull/7/head  |

    Scenario Outline: The commit "<commit>" is on <refs>
      When the refs that have the commit "<commit>" are asked for
      Then the result is <refs>

      Examples:
        | commit  | refs                                                       |
        | third   | ["refs/heads/main"]                                        |
        | second  | ["refs/tags/v2.0.0"]                                       |
        | first   | ["refs/heads/main", "refs/heads/next", "refs/tags/v2.0.0"] |
        | side    | ["refs/heads/next"]                                        |
        | pull    | []                                                         |
        | missing | []                                                         |

    Scenario: A commit's files, by path and blob id
      When the files of the commit "third" are asked for
      Then the files are index.js "two" and lib/a b.js "three"

    Scenario Outline: One file's bytes: <path>
      When "<path>" is read at the commit "third"
      Then its bytes are <bytes>

      Examples:
        | path       | bytes   |
        | lib/a b.js | "three" |
        | other.js   | null    |

    Scenario: Even a commit that isn't the project's can be read
      When the files of the commit "pull" are asked for
      Then the files are index.js "evil"

    Scenario: A repository that isn't there is refused
      When the repository "https://github.com/left/nonesuch" is opened
      Then it is refused, saying "git-ls-remote"

    Scenario Outline: What the caller's environment says to git doesn't reach it: <what>
      Given another repository, and <what>
      When the refs that have the commit "first" are asked for
      Then the result is ["refs/heads/main", "refs/heads/next", "refs/tags/v2.0.0"]
      And the other repository is as it was

      Examples:
        | what                                                          |
        | the caller is a hook that git runs in it                      |
        | the caller's git was given a setting that sends it elsewhere  |

    Scenario: git gets no credential, no configuration and no protocol but https
      When the files of the commit "third" are asked for
      Then every git run had an empty credential helper, no hooks and no configuration of this machine
      And every git run allowed only https
      And every git run had the client's folder as its home

  Rule: A repository that moved says where it is

    Scenario Outline: One that moved to <to> <ends>
      Given the repository "https://github.com/left/pad" answers from "<to>"
      When the repository "https://github.com/left/pad" is opened
      Then it <ends>

      Examples:
        | to                              | ends                                              |
        | https://github.com/new/pad.git/ | is at "https://github.com/new/pad"                |
        | https://example.com/new/pad/    | is refused, saying "is no public repository on"        |

  Scenario: The fake answers as the client does
    Given a fake repository "https://github.com/left/pad" with a commit on "refs/tags/v1.0.0"
    When the fake is asked for its refs, files and one file
    Then the fake answers as git would, and knows no other repository or commit
