Feature: Which programs a file starts
  pubdep's cublets record asks this of each file: a package that runs another as a
  program depends on it, as one that imports it does. The scan's own rule is narrower
  (scan.feature), so what only this reader finds never fails a scan.

  Scenario Outline: A program is found where the file names it: <what>
    When I read which programs this "<suffix>" text starts:
      """
      <text>
      """
    Then the result is "<starts>"

    Examples: The call says it
      | what              | suffix | text                                                | starts  |
      | a list            | .py    | import subprocess; subprocess.run(["git", "x"])     | ['git'] |
      | Rust              | .rs    | fn f() { Command::new("git"); }                     | ['git'] |
      | JavaScript        | .mjs   | import "node:child_process"; spawnSync("git", [])   | ['git'] |

    Examples: Something else in the file says it
      | what                       | suffix | text                                                                                          | starts          |
      | a Caller's argv            | .py    | caller.run("local.tools", "git-local", ["git", "x"])                                          | ['git']         |
      | a Caller's plugin by name  | .py    | P = "local.tools"; caller.run(P, "git-local", argv=["git"])                                   | ['git']         |
      | another function's argv    | .py    | import subprocess\ndef _run(argv): subprocess.run(argv)\n_run(["pubrel"])\n_run(argv=["git"]) | ['pubrel', 'git'] |
      | a method's argv            | .py    | import subprocess\nclass A:\n  def _run(self, *, argv): subprocess.run(argv)\n  def b(self): self._run(argv=["git"]) | ['git'] |
      | the environment's default  | .py    | import os, subprocess; subprocess.run([os.environ.get("PUBREL", "pubrel")])                   | ['pubrel']      |
      | a module of Python         | .py    | import subprocess, sys; subprocess.run([sys.executable, "-m", "pubdep.cli"])                  | ['pubdep']      |
      | a list inside a list       | .py    | import subprocess; tool = ["pubdep"]; subprocess.run([*tool, "x"])                            | ['pubdep']      |
      | one of two                 | .py    | import subprocess; subprocess.run(["git"] if x else ["gh"])                                   | ['git', 'gh']   |

    Examples: The file doesn't, in all or in part
      | what                         | suffix | text                                                                             | starts          |
      | an argv from elsewhere       | .py    | import subprocess; subprocess.run(argv)                                          | [None]          |
      | a function others may call   | .py    | import subprocess\ndef run(argv): subprocess.run(argv)\nrun(["git"])             | ['git', None]   |
      | a function that nothing calls | .py   | import subprocess\ndef _run(argv): subprocess.run(argv)                          | [None]          |
      | Rust, by a variable          | .rs    | fn f(p: &str) { Command::new(p); }                                               | [None]          |

    Examples: Nothing is started
      | what                         | suffix | text                                          | starts |
      | another object's run         | .py    | self.run("git-local", path, "init")           | []     |
      | a comment                    | .rs    | // Command::new("git")                        | []     |
      | a program's name             | .py    | import subprocess; tool = "pubrel"            | []     |
