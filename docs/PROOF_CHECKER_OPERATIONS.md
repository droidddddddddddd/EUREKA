# Proof checker activation

Use a dedicated disposable operator-controlled Docker host, not the Render web service. Do not enable paid resources. Audit and preload a digest-pinned Lean 4.19.0 image; verify the actual compiler version before activation. Run only the restricted starter checker. Never mount credentials or Docker sockets into the proof container.

Configure distinct random secrets of at least 32 bytes for PROOF_CHECKER_HMAC_KEY and PROOF_CHECKER_READ_TOKEN on server and trusted client, plus the approved 40-character PROOF_CHECKER_REVISION. Configure PROOF_CHECKER_IMAGE on the client only. Do not commit secrets or print them. Run the client from the approved revision using python proof_checker_client.py. Start with a single batch. Check actual receipts and negative controls before enabling periodic execution. A receipt is awaiting audit, not verified XP.

If no trusted free host or audited image is available, leave intake disabled. Quarantine inspection and retry are operator-only via checker_recovery.py on an authorized database host. No proof deletion. Confirm lease and receipt tests before activating credentials.

## Independent replay activation
Use a separate trusted disposable host and independently controlled operator. Configure PROOF_AUDITOR_HMAC_KEY, PROOF_AUDITOR_READ_TOKEN, PROOF_AUDITOR_ID and PROOF_AUDITOR_REVISION on server and auditor; use distinct credentials from the checker. Set PROOF_AUDITOR_IMAGE only on the auditor host. Verify the checked-out revision and audited image before running python proof_auditor_client.py. Run one batch first. Matching authenticated replay is not proof of operator independence or certification.

## Free CI boundary
The existing Lean smoke workflow uses public-repository GitHub-hosted runners for reviewed fixtures only, without production credentials. Do not introduce a recurring production workflow until free eligibility, runner isolation, image provenance and independent operator control are established. Verify the eleven legacy artifacts, negative controls, actual receipt storage and dispute handling before enabling XP. Stop on any discrepancy. No paid runner or inference resources.
