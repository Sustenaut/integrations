# google.kms cassettes: hand-made, not recorded against Google

`sign.json` is **hand-made**. The integrations Recorder wrote it, but the
calls went to pubtest's fake Google services (STS, IAM Credentials,
Cloud KMS), never to Google. Its `consumer` field says so. The signature in it
is a stand-in of ML-DSA-87's length (bytes `i % 251`), not a real signature,
and the account is `convergence-release-signer@a-project…`. Use it to replay
the shape of the call: the STS exchange, the impersonation, and asymmetricSign
with `digest.externalMu` and both CRC32Cs. It proves nothing about what Google
answers.

## Why it is not a real recording

Only the engine's release Job signs with a release key. The Workload Identity
provider `release` admits only `system:serviceaccount:convergence:app`, so no
laptop can sign through the path this client takes. A person's own Google
account may hold `useToSign` on their release key, but a signature made that
way is a real release signature made outside the engine. It is not made here
without the key holder saying so.

## Recording it for real

Make the real recording from inside the cluster, as the engine runs. Use a
throwaway message, so no release is ever signed:

1. Run a pod as `convergence:app` with the `release` provider's credential
   projected, the way the release Job will be.
2. In the pod, prepare a request with pubsign for a throwaway message, against
   `release-<package>-<login>` version 1. Its mu is the input.
3. Sign through a `Recorder` around the live transport:

   ```python
   from integrations.calls import Caller, Network
   from integrations.transports import Recorder
   from integrations.clients.google_kms import ReleaseSigner

   recorder = Recorder(Network(), "tests/cassettes/google-kms/sign.json",
                       scenario="google-kms: a release signature, as the engine's Job makes it",
                       consumer="recorded in convergence:app against Cloud KMS")
   signer = ReleaseSigner(Caller("convergence-engine", transport=recorder), credential)
   signature = signer.sign_mu(package, login, mu)
   recorder.save()
   ```

4. Check the signature with `pubsign attach` before keeping the cassette. The
   record rules in `plugins/google.kms.json` drop the pod token, the federated
   and access tokens, and `expireTime`. Read the file before committing it all
   the same.
5. Change the replay scenario in `tests/features/google-kms.feature` to the
   real project, key and signature, and update this note.
