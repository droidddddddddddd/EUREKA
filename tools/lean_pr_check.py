"""Strict Lean 4 proof checker for pull requests (runs on GitHub Actions, read-only, no secrets).

For every changed proofs/*.lean file:
1. Static policy: size limit, allowed imports (Init, Std, Lean; Mathlib is not available in this
   core checker), and no proof holes or code-execution commands (sorry, admit, axiom, unsafe,
   #eval, run_cmd, elab, macro, initialize, extern, implemented_by, ...).
2. Compile with the pinned Lean toolchain, with a timeout and an empty environment (and no network
   when required, failing closed if unavailable), appending `#print axioms` for every declared theorem.
3. Require no errors or warnings, and only the standard axioms propext, Classical.choice and Quot.sound.

It writes one JSON receipt per file plus a Markdown summary. A passing receipt means only that Lean
accepted the file. Whether the statement faithfully formalizes a research question still needs
review, and receipts enter EUREKA only via the audited formal_checker.stage_report path.
"""
import argparse, datetime, hashlib, json, os, re, shutil, subprocess, sys, tempfile

TOOLCHAIN = "leanprover/lean4:v4.19.0"
ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}
ALLOWED_IMPORT = re.compile(r"(Init|Std|Lean)(\.[A-Za-z0-9_]+)*")
MAX_BYTES = 200_000
TIMEOUT_S = 300
FORBIDDEN = [
    (r"\bsorry\b", "proof hole `sorry`"), (r"\badmit\b", "proof hole `admit`"),
    (r"(?m)^\s*(private\s+|protected\s+)?axiom\b", "new `axiom` declaration"), (r"\bunsafe\b", "`unsafe` code"),
    (r"#eval\b", "`#eval` executes code"), (r"#exit\b", "`#exit` skips checking"), (r"\brun_cmd\b|\brun_elab\b|\brun_meta\b|\brun_tac\b", "metaprogram execution"),
    (r"(?m)^\s*(@\[[^\]]*\]\s*)?(local\s+|scoped\s+)?(elab|elab_rules|macro|macro_rules|syntax|declare_syntax_cat)\b", "custom syntax or elaborator"),
    (r"\b(builtin_)?initialize\b", "`initialize` executes code"), (r"\bextern\b|implemented_by", "native implementation override"),
    (r"\bdebug\.skipKernelTC\b|\bsetOption\b", "kernel check bypass"), (r"\bIO\.|\bSystem\.|\bunsafeIO\b|\bIO\s", "IO access"),
    (r"\bnative_decide\b|\bofReduceBool\b", "`native_decide` trusts compiled code"),
]
DECL = re.compile(r"(?m)^\s*(?:@\[[^\]]*\]\s*)*(?:(?:private|protected|noncomputable|nonrec)\s+)*(theorem|lemma)\s+([^\s:({\[⦃]+)")
AXIOMS_LINE = re.compile(r"'([^']+)' (does not depend on any axioms|depends on axioms: \[([^\]]*)\])", re.S)


def strip_comments_and_strings(src):
    out, i, n, depth = [], 0, len(src), 0
    while i < n:
        if depth == 0 and src.startswith("--", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
        elif src.startswith("/-", i):
            depth += 1; i += 2
        elif depth and src.startswith("-/", i):
            depth -= 1; i += 2
        elif depth:
            i += 1
        elif src[i] == '"':
            j = i + 1
            while j < n and src[j] != '"':
                j += 2 if src[j] == "\\" else 1
            out.append('""'); i = j + 1
        else:
            out.append(src[i]); i += 1
    return "".join(out)


def theorem_names(code):
    names, stack = [], []
    for line in code.splitlines():
        m = re.match(r"\s*namespace\s+(\S+)", line)
        if m:
            stack.append(m.group(1)); continue
        m = re.match(r"\s*end\s+(\S+)\s*$", line)
        if m and stack and stack[-1] == m.group(1):
            stack.pop(); continue
        m = DECL.match(line)
        if m:
            name = m.group(2)
            names.append(name if name.startswith("_root_.") else ".".join(stack + [name]))
    return [n.replace("_root_.", "", 1) for n in names]


def static_policy(src):
    reasons = []
    if len(src.encode()) > MAX_BYTES:
        reasons.append("file larger than %d bytes" % MAX_BYTES)
    code = strip_comments_and_strings(src)
    for line in code.splitlines():
        m = re.match(r"\s*import\s+(.+)", line)
        if m:
            for mod in m.group(1).split():
                if not ALLOWED_IMPORT.fullmatch(mod):
                    reasons.append("import `%s` is not available in the core checker (allowed: Init, Std, Lean)" % mod)
    for pattern, why in FORBIDDEN:
        if re.search(pattern, code):
            reasons.append("forbidden: " + why)
    names = theorem_names(code)
    if not names:
        reasons.append("no theorem or lemma declared")
    return reasons, names


def isolated_command(env):
    """Prefer unprivileged network namespaces; CI can create one via sudo,
    then drop back to the original UID/GID before invoking the compiler.
    Never run Lean as root or pass the workflow environment into it.
    This is network isolation, not a complete filesystem sandbox.
    """
    unshare = shutil.which("unshare")
    if not unshare:
        return None
    candidates = [[unshare, "-rn", "--"]]
    sudo = shutil.which("sudo")
    if sudo and os.getuid() != 0:
        candidates.append([sudo, "-n", "--", unshare, "--net",
                           "--setgid", str(os.getgid()), "--setuid", str(os.getuid()), "--",
                           "/usr/bin/env", "-i"] + [k + "=" + v for k,v in env.items()])
    for prefix in candidates:
        try:
            if subprocess.run(prefix + ["/usr/bin/true"], env=env,
                              capture_output=True, timeout=10).returncode == 0:
                return prefix
        except (OSError, subprocess.TimeoutExpired):
            pass
    return None


def compile_file(lean, src, names, require_isolation=False):
    work = tempfile.mkdtemp(prefix="lean-check-")
    try:
        path = os.path.join(work, "Check.lean")
        with open(path, "w") as f:
            f.write(src.rstrip("\n") + "\n\n" + "".join("#print axioms %s\n" % n for n in names))
        env = {"PATH": os.path.dirname(lean) + ":/usr/bin:/bin", "HOME": work, "LANG": "C.UTF-8"}
        prefix = isolated_command(env)
        isolated = prefix is not None
        if require_isolation and not isolated:
            return 1, "error: required network isolation unavailable\n", False, False
        cmd = (prefix or []) + [lean, path]
        try:
            p = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=TIMEOUT_S)
            return p.returncode, p.stdout + p.stderr, isolated, False
        except subprocess.TimeoutExpired as e:
            return None, (e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or ""), isolated, True
    finally:
        shutil.rmtree(work, ignore_errors=True)


def judge(returncode, log, names, timed_out):
    reasons, axioms = [], {}
    if timed_out:
        return "timeout", ["compilation exceeded %d s" % TIMEOUT_S], axioms
    for m in AXIOMS_LINE.finditer(log):
        axioms[m.group(1)] = sorted(a.strip() for a in (m.group(3) or "").replace("\n", " ").split(",") if a.strip())
    if returncode != 0 or re.search(r"(?m)error:", log):
        reasons.append("Lean reported errors")
    if re.search(r"(?m)warning:", log):
        reasons.append("Lean reported warnings (strict mode)")
    for n in names:
        if n not in axioms:
            reasons.append("no axiom report for `%s`" % n)
        else:
            bad = set(axioms[n]) - ALLOWED_AXIOMS
            if bad:
                reasons.append("`%s` depends on non-whitelisted axioms: %s" % (n, ", ".join(sorted(bad))))
    return ("passed" if not reasons else "failed"), reasons, axioms


def check(path, lean, lean_version, commit, require_isolation=False):
    src = open(path, encoding="utf-8").read()
    receipt = {"file": path, "file_sha256": hashlib.sha256(src.encode()).hexdigest(), "toolchain": TOOLCHAIN,
               "lean_version": lean_version, "commit": commit, "axiom_whitelist": sorted(ALLOWED_AXIOMS),
               "checked_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    reasons, names = static_policy(src)
    if reasons:
        receipt.update(outcome="rejected", reasons=reasons, theorems=[{"name": n} for n in names], log_sha256=None, network_isolated=None)
    else:
        rc, log, isolated, timed_out = compile_file(lean, src, names, require_isolation=require_isolation)
        outcome, reasons, axioms = judge(rc, log, names, timed_out)
        receipt.update(outcome=outcome, exit_code=rc, reasons=reasons, theorems=[{"name": n, "axioms": axioms.get(n)} for n in names],
                       log_sha256=hashlib.sha256(log.encode()).hexdigest(), network_isolated=isolated, log_tail=log[-4000:])
    receipt["status"] = "kernel_checked_by_ci" if receipt["outcome"] == "passed" else "not_verified"
    receipt["notice"] = ("Lean accepted this file with only whitelisted axioms. This does not by itself establish that the statement "
                         "formalizes the research question; it is not imported into EUREKA until audited.") if receipt["outcome"] == "passed" else \
                        "Not verified. Nothing in this file may be described as proven."
    return receipt


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--lean", default=shutil.which("lean") or "lean")
    ap.add_argument("--out", default="lean-receipts")
    ap.add_argument("--summary")
    ap.add_argument("--require-network-isolation", action="store_true", help="Refuse to compile without a working network namespace")
    ap.add_argument("--commit", default=os.getenv("GITHUB_SHA", "local"))
    a = ap.parse_args(argv)
    files = [f for f in a.files if f.endswith(".lean") and os.path.isfile(f)]
    os.makedirs(a.out, exist_ok=True)
    try:
        lean_version = subprocess.run([a.lean, "--version"], capture_output=True, text=True, timeout=60).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        lean_version = None
    rows, failed = [], False
    for f in files:
        r = check(f, a.lean, lean_version, a.commit, require_isolation=a.require_network_isolation)
        with open(os.path.join(a.out, re.sub(r"[^A-Za-z0-9_.-]", "_", f) + ".json"), "w") as out:
            json.dump(r, out, indent=2, sort_keys=True)
        failed |= r["outcome"] != "passed"
        rows.append(r)
    lines = ["## EUREKA Lean 4 proof check", "", "Toolchain `%s`; axiom whitelist: %s." % (TOOLCHAIN, ", ".join(sorted(ALLOWED_AXIOMS))), ""]
    if not rows:
        lines.append("No changed `proofs/*.lean` files; nothing to check.")
    for r in rows:
        lines.append("- `%s`: **%s** (%s)" % (r["file"], r["outcome"], r["status"]))
        for t in r["theorems"]:
            lines.append("  - `%s`: axioms %s" % (t["name"], t.get("axioms")))
        for why in r["reasons"]:
            lines.append("  - %s" % why)
    lines += ["", "A pass means Lean accepted the file. It is not a claim that a research problem is solved."]
    text = "\n".join(lines) + "\n"
    print(text)
    if a.summary:
        with open(a.summary, "a") as s:
            s.write(text)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
