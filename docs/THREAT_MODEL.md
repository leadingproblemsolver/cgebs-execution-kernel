# Threat Model

Protect execution history, proof, imported JSON and credentials. Threats include
malicious oversized input, forged proof, database tampering, secret leakage and treating
untrusted model text as commands. SQL is parameterized and no generated command is run.
Input limits and tamper evidence remain future controls.
