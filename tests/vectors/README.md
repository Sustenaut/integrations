# Shared test vectors

Each file is one call, run by both callers: `tests/steps/test_vectors.py` for
`integrations.calls` and `clients/js/test/vectors.steps.mjs` for `clients/js/caller.js`.

- `responses` is in the old cassette format, which `Cassette` reads: answers by
  `"METHOD url"`, a list answering in turn (its last for good), `{"error": ...}` for no
  answer, `"json"` or `"text"` for the body, and `"headers"` for its ETag or Retry-After.
- `request` is what `call` is given (`body` as text), with `request_id`, `modes` and
  `refused` (`{"key", "equals"}`: refused when the body's `key` equals that) when the vector needs them.
- The caller is `repo` `a-repo`, `app` `web`, with ids `id-1`, and its sleeps are kept, in seconds.
  Its random source gives `random` (default 1.0, the top of the jitter's range, so a
  backoff's waits are exactly 2**n).
- `expect` is the answer's `status`, the error raised (`Unavailable` or `null`), how many
  requests were `sent`, the `sleeps`, and the record's fields that must match.

`sink.avro` is a file `clients/js/caller.js`'s `StorageSink` writes, and `sink.json`
what is in it; `test_vectors.py` reads it with `integrations.avrofile`. Rewrite both with
`WRITE_VECTORS=1 npm test` in `clients/js` when the sink's output changes on purpose.

## Cassettes

`cassettes/*.json` run on both transports: `tests/steps/test_vectors.py` for
`integrations.transports` and `clients/js/test/transports.steps.mjs` for
`clients/js/transports.js`. Each is steps on one transport, in order:

- `cassette` is a cassette (`integrations.cassette/1`, or the old `responses` format) the
  steps replay from; or `record` is the provider's answers in turn (each a cassette answer,
  with its `elapsed_ms`), recorded by a `Recorder` with the vector's `scenario` and
  `names` (each real name to the scenario's); `faults` wraps either in `Faulty`, whose
  clock is counted as `slept`.
- A step is `{"call": {...}}` (plugin, operation, method, url, headers, body as
  `json`/`text`/`base64`/`{"repeat", "times"}`; `{{N.key}}` in it is the value at `key` of
  result N), `save` and `promote` (the file, less `recorded`, and which of `absent`'s texts
  leaked into it), `replay` (a Cassette of what was saved), `unused`, `close`, or `rules`
  (a plugin's record rules).
- A program's step is `{"run": {...}}` (argv, input as a body, env, secret_input, timeout), or
  `{"argv": [...]}`, which only says the operation it is; a recorded program's answer is its
  `exit`, `stdout` and `stderr`, or its `error`. `close` may be given its programs' `reports`.
- `expect.results` has one entry a step: an answer (`status`, `headers` in lower case and
  the body) or `{"error": ...}`; a refusal is its class and which of the expected
  `mentions` its message holds.

## GitHub

`github/race.json` is a cassette recorded by `tests/features/github-recording.feature`'s
steps against the stand-in test org: a scenario's repository, the code under test's read of
`main`, someone else's push, and the code's update of `main` refused as not a fast
forward. Both languages replay it (`github-recording.feature` here and in `clients/js`),
with the steps calling nothing, and meet the race as it was recorded.


## Sign-in tokens

`team-realm/tokens.json` is one sign-in token of each kind, signed by a key made for the file, with
what a service answers it. `tests/steps/test_team_realm.py` runs `integrations.team_realm` on it. A
service with a check of its own copies the file and runs its check on it too.
`team-realm/make_tokens.py` writes it, with a new key and new tokens each time: run it only to add a kind.
