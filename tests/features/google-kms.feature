Feature: google.kms signs a release's mu with the approver's release key, and nothing else
  The engine's release Job has pubsign prepare a request, which carries mu
  and never the message. ReleaseSigner signs mu with release-<package>-<login>
  in the key ring release-keys, through Workload Identity as
  convergence-release-signer, and checks KMS's CRC32Cs both ways. pubsign
  then attaches the signature only once it verifies.

  Background:
    Given the release credential, its pod token "pod-token"
    And Google trades it for the access token "access-1"
    And the mu is 64 bytes of 17

  Scenario: mu goes as digest.externalMu with its CRC32C, and the signature comes back
    Given KMS signs it with "release-pubsign-schryer"
    When I sign the mu for "pubsign", approved by "schryer"
    Then the result is "the signature KMS made"
    And the "cloudkms.googleapis.com" service was asked "POST /v1/projects/a-project/locations/europe-north1/keyRings/release-keys/cryptoKeys/release-pubsign-schryer/cryptoKeyVersions/1:asymmetricSign" with the header "Authorization" set to "Bearer access-1"
    And the "cloudkms.googleapis.com" service was sent:
      """
      {"digest": {"externalMu": "EREREREREREREREREREREREREREREREREREREREREREREREREREREREREREREREREREREREREREREREREREREQ=="}, "digestCrc32c": "2889675166"}
      """
    And the "iamcredentials.googleapis.com" service was asked "POST /v1/projects/-/serviceAccounts/convergence-release-signer@a-project.iam.gserviceaccount.com:generateAccessToken"
    And the calls recorded are:
      | plugin     | operation | status |
      | google.kms | sign      | 200    |
      | google.kms | sign      | 200    |
      | google.kms | sign      | 200    |

  Scenario: A login is in lower case in the key's name, as Terraform names it
    Given KMS signs it with "release-pubsign-schryer"
    When I sign the mu for "pubsign", approved by "Schryer"
    Then the result is "the signature KMS made"

  Scenario Outline: A package or login that is not one is refused before any call
    Given a fake "cloudkms.googleapis.com" service
    When I sign the mu for "<package>", approved by "<login>"
    Then the refusal is a "BadKey"
    And it is refused, saying "<says>"


    Examples:
      | package                                    | login        | says                     |
      | pubsign/../x                               | schryer      | is not a package name    |
      | pubsign                                    | a/b          | is not a GitHub login    |
      | Pubsign                                    | schryer      | is not a package name    |
      | pubsign                                    | -schryer     | is not a GitHub login    |
      | pubsign                                    | schryer:sign | is not a GitHub login    |
      | a-package-name-long-enough-to-pass-the-limit | schryer-1234 | longer than a KMS key's  |

  Scenario: A key nobody made is KeyNotFound, and says where keys are made
    Given KMS has no key "release-pubbase-schryer"
    When I sign the mu for "pubbase", approved by "schryer"
    Then the refusal is a "KeyNotFound"
    And it is refused, saying "infra/release-keys.json"

  Scenario: A key the signer may not use, as Google says of one nobody made, is KeyNotFound
    Given KMS refuses "release-pubbase-schryer" with 403 "PERMISSION_DENIED", saying "Permission 'cloudkms.cryptoKeyVersions.useToSign' denied on resource 'projects/a-project/locations/europe-north1/keyRings/release-keys/cryptoKeys/release-pubbase-schryer/cryptoKeyVersions/1' (or it may not exist)."
    When I sign the mu for "pubbase", approved by "schryer"
    Then the refusal is a "KeyNotFound"
    And the refusal's "status" is "403"
    And it is refused, saying "infra/release-keys.json"

  Scenario: KMS refusing is a refusal, with Google's status, and says where keys are granted
    Given KMS refuses "release-pubsign-schryer" with 403 "PERMISSION_DENIED"
    When I sign the mu for "pubsign", approved by "schryer"
    Then the refusal is a "KmsRefused"
    And the refusal is not a KeyNotFound
    And the refusal's "error" is "PERMISSION_DENIED"
    And it is refused, saying "infra/release-keys.json"

  Scenario Outline: An answer that fails a check is refused, and nothing in it is used
    Given KMS signs it with "release-pubsign-schryer", but <fault>
    When I sign the mu for "pubsign", approved by "schryer"
    Then the refusal is a "IntegrityError"
    And it is refused, saying "<says>"

    Examples:
      | fault                                     | says                                        |
      | does not say it verified the mu's CRC32C  | did not verify the CRC32C of the mu         |
      | the signature changed on the way          | does not match its CRC32C                   |
      | answers for another key version           | KMS answered for                            |
      | the signature is short                    | not 4627                                    |

  Scenario: KMS not answering is Unavailable
    Given "cloudkms.googleapis.com" does not answer
    When I sign the mu for "pubsign", approved by "schryer"
    Then the refusal is a "Unavailable"

  Scenario Outline: Only the release account, through Workload Identity, signs
    When I make a release signer with <credential>
    Then it is refused, saying "<says>"

    Examples:
      | credential                          | says                                     |
      | a service account key               | never a key file                         |
      | the "read" provider's credential    | only as convergence-release-signer       |

  Scenario: mu is 64 bytes
    When I sign 32 bytes for "pubsign", approved by "schryer"
    Then it is refused, saying "mu is 64 bytes"

  Scenario: The fake signs with the keys it is given, and keeps what it was asked
    Given a fake release signer with the key "release-pubsign-schryer"
    When the fake signs the mu for "pubsign", approved by "schryer"
    And the fake signs the mu for "pubbase", approved by "schryer"
    Then the refusal is a "KeyNotFound"
    And the fake signed 1 mu

  Scenario: The hand-made recording of a release signature (fake Google, see its README) replays, with no network
    When I sign the mu for "pubsign", approved by "schryer", replaying "tests/cassettes/google-kms/sign.json"
    Then the result is "the signature KMS made"


  Scenario: The public key is read as NIST_PQC, its CRC32C checked
    Given KMS holds the public key of "release-pubsign-schryer"
    When I read the public key for "pubsign", held by "schryer"
    Then the result is "the public key KMS holds"
    And the "cloudkms.googleapis.com" service was asked "GET /v1/projects/a-project/locations/europe-north1/keyRings/release-keys/cryptoKeys/release-pubsign-schryer/cryptoKeyVersions/1/publicKey?publicKeyFormat=NIST_PQC" with the header "Authorization" set to "Bearer access-1"

  Scenario Outline: A public key that fails a check is refused, and nothing in it is used
    Given KMS holds the public key of "release-pubsign-schryer", but <fault>
    When I read the public key for "pubsign", held by "schryer"
    Then the refusal is a "IntegrityError"
    And it is refused, saying "<says>"

    Examples:
      | fault                                  | says                                   |
      | the key changed on the way             | does not match its CRC32C              |
      | it answers for another key version     | KMS answered for                       |
      | the key is not an external-mu ML-DSA-87 key | not PQ_SIGN_ML_DSA_87_EXTERNAL_MU |
      | the key is short                       | not 2592                               |
      | the answer has no public key           | cannot be read                         |

  Scenario: The public key of a key nobody made is KeyNotFound
    Given KMS has no public key "release-pubbase-schryer"
    When I read the public key for "pubbase", held by "schryer"
    Then the refusal is a "KeyNotFound"
    And it is refused, saying "infra/release-keys.json"

  Scenario: KMS refusing the public key read is a refusal, not KeyNotFound
    Given KMS refuses the public key of "release-pubsign-schryer" with 400 "FAILED_PRECONDITION"
    When I read the public key for "pubsign", held by "schryer"
    Then the refusal is a "KmsRefused"
    And the refusal is not a KeyNotFound

  Scenario: The fake gives the public keys it is given
    Given a fake release signer with the key "release-pubsign-schryer"
    When the fake reads the public key for "pubsign", held by "schryer"
    Then the result is "the fake's public key"
    When the fake reads the public key for "pubbase", held by "schryer"
    Then the refusal is a "KeyNotFound"
