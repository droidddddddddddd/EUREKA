# Proof checker activation

Use a dedicated disposable operator-controlled Docker host, not the Render web service. Do not enable paid resources. Audit and preload a digest-pinned Lean 4.19.0 image; verify the actual compiler version before activation. Run only the restricted starter checker. Never mount credentials or Docker sockets into the proof container.

Configure distinct random secrets of at least 32 bytes for PROOF_CHECKER_HMAC_KEY and PROOF_CHECKER_READ_TOKEN on server and trusted client, plus the approved 40-character PROOF_CHECKER_REVISION. Configure PROOF_CHECKER_IMAGE on the client only. Do not commit secrets or print them. Run the client from the approved revision using python proof_checker_client.py. Start with a single batch. Check actual receipts and negative controls before enabling periodic execution. A receipt is awaiting audit, not verified XP.

If no trusted free host or audited image is available, leave intake disabled. Quarantine inspection and retry are operator-only via checker_recovery.py on an authorized database host. No proof deletion. Confirm lease and receipt tests before activating credentials.
