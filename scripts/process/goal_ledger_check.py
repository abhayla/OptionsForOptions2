"""GC-SKILLS1 ledger checker: reads the ledger and alone decides whether the goal is complete.

Usage: python scripts/process/goal_ledger_check.py <ledger path> [--root <repo root>]

Prints `checker sha256=<hex>` on every run. Exit 0 with a last line `LEDGER COMPLETE: <counts> checker=<sha>` only when
there is no fault and no TODO or IN PROGRESS row; otherwise `LEDGER OPEN: <counts>`, one `FAULT` line per fault, exit 1.
Standard library only. Any file it cannot read or parse is a fault for that row, never a traceback.
"""
import hashlib
import json
import pathlib
import re
import subprocess
import sys

EXPECTED_IDS = (
    [f"s0{i}" for i in range(1, 6)]
    + [f"{x}{i}" for x in "cldumhqp" for i in range(1, 10)]
    + ["s40", "s50", "s51", "s61", "s60"]
)
SKILL_NAMES = {
    "c": "diagnose-failed-github-checks", "l": "run-live-market-test-day", "d": "fix-bug-and-all-similar-cases",
    "u": "audit-unmerged-branches", "m": "merge-parallel-session-branches", "h": "write-session-handover",
    "q": "owner-decision", "p": "coordinate-parallel-sessions",
}
HEADER_CELLS = ["Id", "Task", "Status", "Built by", "Proof (command -> result line)", "Evidence file", "Verified by"]
STATUS_WORDS = ("TODO", "IN PROGRESS", "DONE", "DECLINED", "N/A", "BLOCKED-OWNER")
COUNT_KEYS = ("DONE", "DECLINED", "N/A", "PARKED", "BLOCKED-OWNER", "TODO", "IN PROGRESS")
OPEN_STATUSES = ("TODO", "IN PROGRESS")
NEVER_PARKED = {f"s0{i}" for i in range(1, 6)} | {f"c{i}" for i in range(1, 10)} | {"s60", "s61"}
PARKABLE_EXTRA = {"s40", "s50", "s51"}
STEP1_DECLINABLE = {"u1", "m1", "h1"}
EV_DIR = "docs/process/skill-evals"
PROOF_DIR = f"{EV_DIR}/GC-SKILLS1-proofs"
EPS = 1e-9
BENCH_TOLERANCE = 0.01
MIN_NA_WORDS = 5
LINE_LOSS_BAR = 80
MIN_RESULT_CHARS = 8
MIN_CASES_BYTES = 200
MIN_CASES = 3
MIN_EXPECTATIONS = 3
MIN_LANES_LINES = 100
BAR_WITH = 0.80
BAR_DELTA = 0.20
P_COORD_SLACK = 0.05
CELLS = 7
VERIFIER_RE = re.compile(r"^Verifier: .+; built nothing in this task$")
PROOF_RE = re.compile(r"^\s*`([^`]+)`\s*->\s*(\S.*?)\s*$")
PARKED_RE = re.compile(r"^PARKED #\d+$")


def git_out(root, *args):
    """Run git in root and return stdout bytes; raises OSError or CalledProcessError."""
    cmd = ["git", "-C", str(root), *args]
    return subprocess.run(cmd, capture_output=True, check=True).stdout  # noqa: S603


def own_sha():
    return hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()


class Checker:
    def __init__(self, ledger, root):
        self.ledger = ledger
        self.root = root
        self.faults = []
        self.rows = {}  # id -> list of 7 cells (first occurrence)
        self.row_line = {}
        self.counts = dict.fromkeys(COUNT_KEYS, 0)
        self.tracked = None
        self.tracked_error = ""
        self.base_sha = ""

    def fault(self, where, reason):
        self.faults.append(f"FAULT {where}: {reason}")

    # ---- reading
    def load_tracked(self):
        try:
            self.tracked = set(git_out(self.root, "ls-files", "-z").decode("utf-8", "replace").split("\0"))
        except (OSError, subprocess.CalledProcessError) as e:
            self.tracked_error = f"git ls-files failed ({type(e).__name__})"

    def read_text(self, rel):
        return (self.root / rel).read_text(encoding="utf-8")

    def parse_ledger(self):
        try:
            text = self.ledger.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            self.fault("ledger", f"cannot read {self.ledger} ({type(e).__name__})")
            return
        m = re.search(r"^Base commit of origin/main at s01:\s*([0-9a-fA-F]{7,40})\s*$", text, re.MULTILINE)
        self.base_sha = m.group(1) if m else ""
        in_table = False
        for no, raw in enumerate(text.splitlines(), start=1):
            line = raw.strip()
            if not in_table:
                in_table = line.startswith("|") and self.split_cells(line) == HEADER_CELLS
            elif line.startswith("|") and not re.fullmatch(r"\|[\s:|-]+\|?", line):
                self.add_row(no, self.split_cells(line))
        if not in_table:
            self.fault("ledger", "table header not found: " + " | ".join(HEADER_CELLS))
            return
        for rid in EXPECTED_IDS:
            if rid not in self.rows:
                self.fault(rid, "missing id")

    def add_row(self, no, cells):
        if len(cells) != CELLS:
            self.fault(f"line {no}", f"malformed row ({len(cells)} cells, need {CELLS})")
            return
        rid = cells[0]
        if rid not in EXPECTED_IDS:
            self.fault(rid or f"line {no}", "unknown id (not in the expected list)")
        elif rid in self.rows:
            self.fault(rid, f"repeated id (lines {self.row_line[rid]} and {no})")
        else:
            self.rows[rid] = cells
            self.row_line[rid] = no

    @staticmethod
    def split_cells(line):
        body = line.strip()
        body = body.removeprefix("|").removesuffix("|").replace("\\|", "\x00")
        return [c.replace("\x00", "|").strip() for c in body.split("|")]

    # ---- helpers
    @staticmethod
    def skill_of(rid):
        return rid[0] if rid[0] in SKILL_NAMES and rid[1:].isdigit() else ""

    @staticmethod
    def step_of(rid):
        return int(rid[1:]) if rid[0] in SKILL_NAMES and rid[1:].isdigit() else 0

    def status_of(self, rid):
        row = self.rows.get(rid)
        return row[2] if row else ""

    def normalise_status(self, rid, status):
        """Return the status key, or '' after recording a fault."""
        if status in STATUS_WORDS:
            return status
        if status.startswith("PARKED"):
            if not PARKED_RE.match(status):
                self.fault(rid, "PARKED needs an issue number, written `PARKED #<digits>`")
                return ""
            return "PARKED"
        self.fault(rid, f"unknown status word {status!r}")
        return ""

    def allowed(self, rid, key):
        """Rule c: is the status word allowed on this row (ignoring the extra conditions)?"""
        letter, step = self.skill_of(rid), self.step_of(rid)
        if key in ("DONE", "TODO", "IN PROGRESS"):
            return True
        if key == "DECLINED":
            return rid in STEP1_DECLINABLE or (bool(letter) and step == 6)  # noqa: PLR2004
        if key == "N/A":
            return rid == "s40" or (bool(letter) and 2 <= step <= 8)  # noqa: PLR2004
        if key == "BLOCKED-OWNER":
            return rid == "s60"
        return key == "PARKED" and rid not in NEVER_PARKED and (bool(letter) or rid in PARKABLE_EXTRA)

    # ---- evidence checks
    def tracked_nonempty(self, rid, rel, what):
        """Check one repo-relative path is under skill-evals, tracked and non-empty. Returns True when it is."""
        rel = rel.strip().strip("`").strip()
        if not rel.startswith(EV_DIR + "/") or ".." in pathlib.PurePosixPath(rel).parts:
            self.fault(rid, f"{what} {rel!r} must be a path under {EV_DIR}/")
            return False
        path = self.root / rel
        if self.tracked is None:
            self.fault(rid, f"{what} {rel}: {self.tracked_error}")
            return False
        if rel not in self.tracked:
            self.fault(rid, f"{what} {rel} is not tracked by git")
            return False
        try:
            size = path.stat().st_size
        except OSError as e:
            self.fault(rid, f"{what} {rel} cannot be read ({type(e).__name__})")
            return False
        if size == 0 or not path.is_file():
            self.fault(rid, f"{what} {rel} is empty")
            return False
        return True

    def check_verify_file(self, rid):
        rel = f"{PROOF_DIR}/{rid}-verify.md"
        if not self.tracked_nonempty(rid, rel, "verify file"):
            return
        try:
            text = self.read_text(rel)
        except (OSError, UnicodeDecodeError):
            self.fault(rid, f"{rel} missing or unreadable")
            return
        first = text.lstrip("﻿").splitlines()[0].strip() if text.strip() else ""
        if not VERIFIER_RE.match(first):
            self.fault(rid, f"first line of {rel} must be `Verifier: <helper> <date and time IST>; "
                            "built nothing in this task`")

    def check_result_line(self, rid, result):
        rel = f"{PROOF_DIR}/{rid}.txt"
        if len(result) < MIN_RESULT_CHARS:
            self.fault(rid, f"result line {result!r} is shorter than {MIN_RESULT_CHARS} characters")
        if not self.tracked_nonempty(rid, rel, "proof output file"):
            return
        try:
            lines = [ln.strip() for ln in self.read_text(rel).splitlines()]
        except (OSError, UnicodeDecodeError):
            self.fault(rid, f"{rel} missing or unreadable")
            return
        if result not in lines:
            self.fault(rid, f"result line {result!r} not found in {rel} as a whole line")

    def check_done_like(self, rid, row):
        _, _, _, built, proof, evidence, verified = row
        m = PROOF_RE.match(proof)
        if not m:
            self.fault(rid, "proof cell must be `<command>` -> <result line>")
        else:
            self.check_result_line(rid, m.group(2).strip())
        paths = [p for p in re.split(r"[,\s]+", evidence.replace("`", " ")) if p]
        if not paths:
            self.fault(rid, "evidence file cell is empty")
        for p in paths:
            self.tracked_nonempty(rid, p, "evidence file")
        if not built:
            self.fault(rid, "built by is empty")
        if not verified:
            self.fault(rid, "verified by is empty")
        if built and verified and built.strip().lower() == verified.strip().lower():
            self.fault(rid, "built by and verified by are the same")
        self.check_verify_file(rid)

    def check_declined_step1(self, rid, letter, evidence):
        """DECLINED on u1, m1, h1: check_done_like has run; the evidence must also hold cases-found.md."""
        rel = f"{EV_DIR}/{SKILL_NAMES[letter]}/cases-found.md"
        paths = [p for p in re.split(r"[,\s]+", evidence.replace("`", " ")) if p]
        if rel not in paths:
            self.fault(rid, f"evidence file cell must include {rel}")
        if self.tracked_nonempty(rid, rel, "cases-found.md") and (self.root / rel).stat().st_size < MIN_CASES_BYTES:
            self.fault(rid, f"{rel} is shorter than {MIN_CASES_BYTES} bytes")

    # ---- rule f
    def check_na_blocked(self, rid, key, proof):
        if len(proof.split()) < MIN_NA_WORDS:
            self.fault(rid, f"{key} needs a reason of 5 or more words in the proof cell")
        letter, step = self.skill_of(rid), self.step_of(rid)
        if key != "N/A" or not letter:
            return
        step1 = self.status_of(f"{letter}1")
        if step == 7:  # noqa: PLR2004
            if not (self.status_of(f"{letter}6") == "DECLINED" or step1 == "DECLINED" or self.manual_only(letter)):
                self.fault(rid, "N/A on step 7 needs step 6 DECLINED, step 1 DECLINED or "
                                "disable-model-invocation: true in the draft")
        elif step1 != "DECLINED":
            self.fault(rid, f"status N/A not allowed on step {step}: step 1 of {letter} is not DECLINED")
        elif "declined at step 1" not in proof:
            self.fault(rid, 'N/A on steps 2 to 8 needs "declined at step 1" in the proof cell')

    def manual_only(self, letter):
        rel = f"docs/process/skill-drafts/{SKILL_NAMES[letter]}/SKILL.md"
        try:
            lines = self.read_text(rel).splitlines()
        except (OSError, UnicodeDecodeError):
            return False
        if not lines or lines[0].strip() != "---":
            return False
        for ln in lines[1:]:
            if ln.strip() == "---":
                return False
            if re.fullmatch(r"disable-model-invocation:\s*true\s*", ln.strip()):
                return True
        return False

    # ---- rule e
    def read_grading(self, rid, path):
        """Return the pass rate of one grading.json, or None after a fault."""
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            exps = data["expectations"]
            if not isinstance(exps, list) or len(exps) < MIN_EXPECTATIONS:
                self.fault(rid, f"{path.relative_to(self.root)}: needs at least {MIN_EXPECTATIONS} expectations "
                                "in a list")
                return None
            passed = sum(1 for e in exps if isinstance(e, dict) and e.get("passed") is True)
            return passed / len(exps)
        except (OSError, ValueError, KeyError, TypeError) as e:
            self.fault(rid, f"cannot use {path} as grading.json ({type(e).__name__})")
            return None

    def config_runs(self, rid, case_dir, cfg):
        """Pass rates of the runs of one configuration in one case; None when a fault was recorded."""
        cdir = case_dir / cfg
        if not cdir.is_dir():
            self.fault(rid, f"case {case_dir.name} has no {cfg} folder (grading.json missing)")
            return None
        runs = sorted(d for d in cdir.glob("run-*") if d.is_dir())
        targets = [r / "grading.json" for r in runs] if runs else [cdir / "grading.json"]
        rates = []
        for t in targets:
            if not t.is_file():
                self.fault(rid, f"grading.json missing for case {case_dir.name} / {cfg}: {t.relative_to(self.root)}")
                return None
            r = self.read_grading(rid, t)
            if r is None:
                return None
            rates.append(r)
        return rates

    def final_iteration(self, rid, name):
        base = self.root / EV_DIR / name
        best = None
        try:
            for d in base.iterdir():
                m = re.fullmatch(r"iteration-(\d+)", d.name)
                if m and d.is_dir() and int(m.group(1)) >= 1 and (best is None or int(m.group(1)) > best[0]):
                    best = (int(m.group(1)), d)
        except OSError:
            pass
        if best is None:
            self.fault(rid, f"no iteration-<N> folder under {EV_DIR}/{name}/")
            return None
        return best[1]

    @staticmethod
    def case_dirs(it_dir):
        search = it_dir / "runs" if (it_dir / "runs").is_dir() else it_dir
        try:
            entries = sorted(search.iterdir())
        except OSError:
            return []
        configs = ("with_skill", "without_skill", "old_skill")
        return [d for d in entries
                if d.is_dir() and ((d / "eval_metadata.json").exists() or any((d / c).is_dir() for c in configs))]

    def check_case_set(self, rid, it_dir):
        names = {d.name for d in self.case_dirs(it_dir)}
        if len(names) < MIN_CASES:
            self.fault(rid, f"final iteration holds {len(names)} case folders, needs at least {MIN_CASES} case folders")
        first = it_dir.parent / "iteration-1"
        if first.is_dir() and first != it_dir:
            dropped = sorted({d.name for d in self.case_dirs(first)} - names)
            if dropped:
                self.fault(rid, f"final iteration dropped case folders held by iteration-1: {', '.join(dropped)}")

    def load_cases(self, rid, it_dir, baseline):
        """{case: {cfg: [run rates]}} for with_skill and baseline, or None when anything is wrong."""
        cfgs = ("with_skill", baseline)
        cases = {}
        ok = True
        for d in self.case_dirs(it_dir):
            per = {}
            for cfg in cfgs:
                rates = self.config_runs(rid, d, cfg)
                if rates is None:
                    ok = False
                else:
                    per[cfg] = rates
            cases[d.name] = per
        if not cases:
            self.fault(rid, f"no case folders under {it_dir.relative_to(self.root)}")
            return None
        return cases if ok else None

    def check_benchmark(self, rid, it_dir, cases, baseline):
        bpath = it_dir / "benchmark.json"
        try:
            summary = json.loads(bpath.read_text(encoding="utf-8"))["run_summary"]
        except (OSError, ValueError, KeyError, TypeError) as e:
            self.fault(rid, f"benchmark.json missing or unreadable at {bpath.relative_to(self.root)} "
                            f"({type(e).__name__})")
            return
        for cfg in ("with_skill", baseline):
            pooled = [r for per in cases.values() for r in per[cfg]]
            mine = sum(pooled) / len(pooled)
            try:
                committed = float(summary[cfg]["pass_rate"]["mean"])
            except (KeyError, TypeError, ValueError):
                self.fault(rid, f"benchmark.json has no run_summary.{cfg}.pass_rate.mean")
                continue
            if abs(committed - mine) > BENCH_TOLERANCE + EPS:
                self.fault(rid, f"benchmark.json {cfg} pass_rate mean {committed} differs from grading.json "
                                f"files {mine:.4f} by more than {BENCH_TOLERANCE}")

    @staticmethod
    def mean(values):
        return sum(values) / len(values) if values else 0.0

    def case_rate(self, per, cfg):
        return self.mean(per[cfg])

    def pooled(self, cases, names, cfg):
        return self.mean([r for n in names for r in cases[n][cfg]])

    def line_loss(self, rid):
        if not self.base_sha:
            self.fault(rid, "ledger header line `Base commit of origin/main at s01: <sha>` missing")
            return None
        if not re.fullmatch(r"[0-9a-f]{40}", self.base_sha.lower()):
            self.fault(rid, "header sha must be a full 40-hex commit id")
            return None
        try:
            git_out(self.root, "cat-file", "-e", f"{self.base_sha}^{{commit}}")
            out = git_out(self.root, "show", f"{self.base_sha}:.claude/skills/lanes/SKILL.md")
        except (OSError, subprocess.CalledProcessError):
            self.fault(rid, f"header sha {self.base_sha} is not a commit holding .claude/skills/lanes/SKILL.md")
            return None
        draft = self.lanes_draft_lines(rid)
        return None if draft is None else len(out.decode("utf-8", "replace").splitlines()) - draft

    def lanes_draft_lines(self, rid):
        rel = "docs/process/skill-drafts/lanes/SKILL.md"
        if self.tracked is None or rel not in self.tracked:
            self.fault(rid, f"shortened lanes draft {rel} is not tracked by git")
            return None
        try:
            lines = self.read_text(rel).splitlines()
        except (OSError, UnicodeDecodeError):
            self.fault(rid, f"shortened lanes draft {rel} cannot be read")
            return None
        end = lines.index("---", 1) if lines and lines[0].strip() == "---" and "---" in lines[1:] else 0
        if not end or "name: lanes" not in [ln.strip() for ln in lines[1:end]]:
            self.fault(rid, f"shortened lanes draft {rel} needs a `---` front matter block holding `name: lanes`")
            return None
        if len(lines) < MIN_LANES_LINES:
            self.fault(rid, f"shortened lanes draft {rel} must have at least {MIN_LANES_LINES} lines")
            return None
        return len(lines)

    def bar_met(self, rid, letter, cases):
        """True/False for the skill's bar, or None after a structural fault."""
        base = "old_skill" if letter in "qp" else "without_skill"
        names = list(cases)
        with_all = self.pooled(cases, names, "with_skill")
        if letter not in "qp":
            return with_all >= BAR_WITH - EPS and with_all - self.pooled(cases, names, base) >= BAR_DELTA - EPS
        pre1, min1, pre2, min2 = (("away-", 3, "routine-", 2) if letter == "q" else ("coord-", 3, "lane-side-", 1))
        g1 = [n for n in names if n.startswith(pre1)]
        g2 = [n for n in names if n.startswith(pre2)]
        if len(g1) < min1 or len(g2) < min2:
            self.fault(rid, f"needs at least {min1} {pre1}* and {min2} {pre2}* case folders "
                            f"(found {len(g1)} and {len(g2)})")
            return None
        if letter == "q":
            away_delta = self.pooled(cases, g1, "with_skill") - self.pooled(cases, g1, base)
            routine_ok = sum(1 for n in g2 if self.case_rate(cases[n], "with_skill")
                             >= self.case_rate(cases[n], base) - EPS)
            return with_all >= BAR_WITH - EPS and away_delta >= BAR_DELTA - EPS and routine_ok >= 2  # noqa: PLR2004
        loss = self.line_loss(rid)
        if loss is None:
            return None
        coord_ok = self.pooled(cases, g1, "with_skill") >= self.pooled(cases, g1, base) - P_COORD_SLACK - EPS
        lane_ok = all(self.case_rate(cases[n], "with_skill") >= BAR_WITH - EPS for n in g2)
        return with_all >= BAR_WITH - EPS and coord_ok and lane_ok and loss >= LINE_LOSS_BAR

    def check_step6(self, rid, letter, status):
        name = SKILL_NAMES[letter]
        base = "old_skill" if letter in "qp" else "without_skill"
        it_dir = self.final_iteration(rid, name)
        if it_dir is None:
            return
        self.check_case_set(rid, it_dir)
        cases = self.load_cases(rid, it_dir, base)
        if cases is None:
            return
        self.check_benchmark(rid, it_dir, cases, base)
        met = self.bar_met(rid, letter, cases)
        if met is None:
            return
        want = "DONE" if met else "DECLINED"
        if status != want:
            self.fault(rid, f"status {status} disagrees with the bar: numbers {'meet' if met else 'miss'} it, "
                            f"so the status must be {want}")

    # ---- driver
    def check_rows(self):
        for rid in EXPECTED_IDS:
            row = self.rows.get(rid)
            if row is None:
                continue
            key = self.normalise_status(rid, row[2])
            if not key:
                continue
            self.counts[key] += 1
            if not self.allowed(rid, key):
                self.fault(rid, f"status {key} not allowed on this row")
                continue
            letter = self.skill_of(rid)
            if key in ("DONE", "DECLINED"):
                self.check_done_like(rid, row)
                if letter and self.step_of(rid) == 6:  # noqa: PLR2004
                    self.check_step6(rid, letter, key)
                elif key == "DECLINED":
                    self.check_declined_step1(rid, letter, row[5])
            elif key in ("N/A", "BLOCKED-OWNER"):
                self.check_na_blocked(rid, key, row[4])

    def counts_text(self):
        return " ".join(f"{k}={self.counts[k]}" for k in COUNT_KEYS)

    def run(self):
        self.parse_ledger()
        if self.rows or not self.faults:
            self.load_tracked()
            self.check_rows()


def git_top(folder):
    try:
        return pathlib.Path(git_out(folder, "rev-parse", "--show-toplevel").decode("utf-8").strip())
    except (OSError, subprocess.CalledProcessError):
        return None


def main(argv):
    sha = own_sha()
    print(f"checker sha256={sha}")
    args = list(argv)
    root = None
    if "--root" in args:
        i = args.index("--root")
        try:
            root = pathlib.Path(args[i + 1]).resolve()
        except IndexError:
            print("FAULT usage: --root needs a path")
            return 1
        del args[i:i + 2]
    if len(args) != 1:
        print("FAULT usage: goal_ledger_check.py <ledger path> [--root <repo root>]")
        return 1
    ledger = pathlib.Path(args[0]).resolve()
    if root is None:
        root = git_top(ledger.parent if ledger.parent.is_dir() else pathlib.Path.cwd())
    chk = Checker(ledger, root or pathlib.Path.cwd())
    if root is None:
        chk.fault("root", f"no git repository found for {ledger.parent}")
    chk.run()
    counts = chk.counts_text()
    open_rows = chk.counts["TODO"] + chk.counts["IN PROGRESS"]
    if not chk.faults and not open_rows:
        print(f"LEDGER COMPLETE: {counts} checker={sha}")
        return 0
    print(f"LEDGER OPEN: {counts} checker={sha}")
    for f in chk.faults:
        print(f)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
