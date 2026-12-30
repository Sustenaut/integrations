Feature: The experiments that unplug a part of staging
  Each file in `experiments/` names a Deployment, a host and two addresses.
  pubdeploy runs them and knows none of these, so a name that no longer fits what
  the service uses would cut nothing, and the experiment would pass.

  Scenario: Each host that is cut is one the Deployment's code calls
    When the experiments, their workflow and their identity are read
    Then each experiment that cuts a host cuts one of these:
      | deployment | host                    | named in                                    |
      | ingest     | bigquery.googleapis.com | src/integrations/ingest/bigquery.py         |
      | ingest     | storage.sustenaut.eu    | k8s/ingest.yaml                             |
      | app        | storage.sustenaut.eu    | k8s/app.yaml                                |
      | app        | api.github.com          | src/integrations/clients/github_edit_pr.py  |

  Scenario: Only the staging copy is unplugged, while live is watched
    When the experiments, their workflow and their identity are read
    Then each experiment watches "https://integrations.sustenaut.eu/healthz" as live
    And each experiment watches "https://integrations-staging.sustenaut.eu/healthz" as staging
    And the workflow unplug runs them on "integrations-staging"

  Scenario: The workflow offers every experiment
    When the experiments, their workflow and their identity are read
    Then the workflow unplug offers exactly the files in experiments

  Scenario: What runs an experiment may change the Deployments that are cut, in staging alone
    When the experiments, their workflow and their identity are read
    Then the identity "unplug" is of the namespace "integrations-staging" alone
    And it may patch exactly the Deployments the experiments name

  Scenario: A person approves the experiment and its traffic
    When the experiments, their workflow and their identity are read
    Then every job of the workflow unplug waits for approval in "unplug"
    And pubrules.json gives the environment "unplug" reviewers, and the branch "main" alone

  Scenario: No experiment sends GitHub many made-up tokens
    When the experiments, their workflow and their identity are read
    Then each experiment that sends requests sends at most 5

  Scenario Outline: The app answers as an experiment on it expects
    Given the service answers for "SustenautTest/staging-traffic", and GitHub <github>
    When it is asked what the experiment "<experiment>" asks
    Then it answers as "<experiment>" expects

    Examples:
      | github                | experiment          |
      | refuses the token     | app-storage-silent  |
      | refuses the token     | app-storage-refused |
      | can't be reached      | app-github-silent   |
      | can't be reached      | app-github-refused  |
