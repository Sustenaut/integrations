Feature: The defaults pubrules.json gives the pods' variables are the code's
  pubrules.json's variables block (version 2) gives INGEST_SWEEP_SECONDS,
  INGEST_REPORT_SECONDS and INGEST_BATCH_GAP_SECONDS a default each, so the deploy
  walk finds them ready unset. A default says what the code does when the variable
  is unset, so it must be the code's own constant: the one main.py falls back to. And
  as deploy.yml renders an unset variable as "", the code must read "" as unset too.
  CALL_LOG_METRIC_SECONDS's is null: without it the app writes no heartbeat metric. So is
  CALL_LOG_DEADLINE_SECONDS': without it the app's call log keeps its two-minute files.
  STAGING_INTEGRATIONS_ORIGINS' and STAGING_INTEGRATIONS_EDIT_PR_REPOS' are null too: the
  staging copy offers edit-pr to no origin and no repository.

  Scenario: Each default is the constant the code falls back to, unset or empty
    When I read the defaults pubrules.json gives and what the code does without the variables
    Then the result is:
      """
      {"INGEST_SWEEP_SECONDS": {"default": "120", "is the constant": true, "unset gives": 120, "empty gives": 120, "deploy.yml renders it": true},
       "INGEST_REPORT_SECONDS": {"default": "120", "is the constant": true, "unset gives": 120, "empty gives": 120, "deploy.yml renders it": true},
       "INGEST_BATCH_GAP_SECONDS": {"default": "120", "is the constant": true, "unset gives": 120, "empty gives": 120, "deploy.yml renders it": true}}
      """

  Scenario: Without CALL_LOG_METRIC_SECONDS there is no heartbeat, unset or empty
    When I read the default of CALL_LOG_METRIC_SECONDS and what the code does without it
    Then the result is:
      """
      {"declared": true, "default": null, "unset gives": null, "empty gives": null, "deploy.yml renders it": true}
      """

  Scenario: Without CALL_LOG_DEADLINE_SECONDS the call log keeps its cycle, unset or empty
    When I read the default of CALL_LOG_DEADLINE_SECONDS and what the code does without it
    Then the result is:
      """
      {"declared": true, "default": null, "unset gives": null, "empty gives": null, "deploy.yml renders it": true}
      """

  Scenario: The block is version 2, and defaults only those seven
    When I read pubrules.json's variables block
    Then the result is:
      """
      {"version": 2, "defaulted": ["CALL_LOG_DEADLINE_SECONDS", "CALL_LOG_METRIC_SECONDS", "INGEST_BATCH_GAP_SECONDS", "INGEST_REPORT_SECONDS", "INGEST_SWEEP_SECONDS",
                     "STAGING_INTEGRATIONS_EDIT_PR_REPOS", "STAGING_INTEGRATIONS_ORIGINS"],
       "every defaulted name is declared": true, "problems": []}
      """
