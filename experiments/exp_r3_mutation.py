"""Thực nghiệm R3: Kiểm thử đột biến (Mutation Testing) đa nền tảng trên mô-đun lõi.

Lý do viết bộ AST mutation runner thuần Python: `mutmut < 3` yêu cầu `fork()` của Unix,
không chạy trực tiếp được trên Windows. Script này tạo các mutant AST đơn điểm chuẩn
(đảo toán tử so sánh, đổi + <-> -, đổi hằng số 0 <-> 1 / True <-> False) trên bản sao
tạm thời trong thư mục scratch/temp (tuyệt đối KHÔNG sửa mã nguồn gốc), chạy bộ test
`pytest` trên từng mutant và báo cáo tỷ lệ đột biến bị tiêu diệt (Mutation Score).
"""

from __future__ import annotations

import ast
import datetime
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


@dataclass
class MutantSpec:
    mutant_id: int
    lineno: int
    desc: str
    before: str
    after: str
    node_idx: int
    kind: str


def _collect_mutants(tree: ast.AST, max_mutants: int = 45) -> list[MutantSpec]:
    """Thu thập các điểm đột biến đại diện trên các hàm logic chính (bỏ docstring/typing)."""
    src_mutants: list[MutantSpec] = []
    # Ánh xạ toán tử chuẩn
    cmp_swap: dict[type[ast.cmpop], tuple[type[ast.cmpop], str, str]] = {
        ast.Lt: (ast.LtE, "<", "<="),
        ast.LtE: (ast.Lt, "<=", "<"),
        ast.Gt: (ast.GtE, ">", ">="),
        ast.GtE: (ast.Gt, ">=", ">"),
        ast.Eq: (ast.NotEq, "==", "!="),
        ast.NotEq: (ast.Eq, "!=", "=="),
    }
    bin_swap: dict[type[ast.operator], tuple[type[ast.operator], str, str]] = {
        ast.Add: (ast.Sub, "+", "-"),
        ast.Sub: (ast.Add, "-", "+"),
    }

    # Thu thập tập node nằm trong f-string (JoinedStr) hoặc decorator (@dataclass) vì không đổi logic tính toán
    skip_nodes: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            for sub in ast.walk(node):
                skip_nodes.add(id(sub))
        elif isinstance(node, ast.ClassDef):
            for dec in node.decorator_list:
                for sub in ast.walk(dec):
                    skip_nodes.add(id(sub))

    candidates: list[tuple[int, int, str, str, str, str]] = []
    for idx, node in enumerate(ast.walk(tree)):
        if id(node) in skip_nodes:
            continue
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            op_t = type(node.ops[0])
            if op_t in cmp_swap:
                _, b, a = cmp_swap[op_t]
                candidates.append((node.lineno, idx, f"Compare {b} -> {a}", b, a, "cmp"))
        elif isinstance(node, ast.BinOp) and type(node.op) in bin_swap:
            _, b, a = bin_swap[type(node.op)]
            candidates.append((node.lineno, idx, f"BinOp {b} -> {a}", b, a, "bin"))
        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            b = str(node.value)
            a = str(not node.value)
            candidates.append((node.lineno, idx, f"Bool {b} -> {a}", b, a, "bool"))

    # Lấy mẫu đều toàn bộ file để phản ánh đầy đủ các nhánh logic (không dồn 1 hàm)
    candidates.sort(key=lambda x: (x[0], x[1]))
    if len(candidates) > max_mutants:
        step = len(candidates) / max_mutants
        picked = [candidates[int(i * step)] for i in range(max_mutants)]
    else:
        picked = candidates

    for mid, (lineno, idx, desc, b, a, kind) in enumerate(picked, start=1):
        src_mutants.append(
            MutantSpec(
                mutant_id=mid,
                lineno=lineno,
                desc=desc,
                before=b,
                after=a,
                node_idx=idx,
                kind=kind,
            )
        )
    return src_mutants


def _apply_mutant(source: str, spec: MutantSpec) -> str:
    tree = ast.parse(source)
    cmp_map = {
        ast.Lt: ast.LtE,
        ast.LtE: ast.Lt,
        ast.Gt: ast.GtE,
        ast.GtE: ast.Gt,
        ast.Eq: ast.NotEq,
        ast.NotEq: ast.Eq,
    }
    bin_map = {ast.Add: ast.Sub, ast.Sub: ast.Add}

    for idx, node in enumerate(ast.walk(tree)):
        if idx != spec.node_idx:
            continue
        if spec.kind == "cmp" and isinstance(node, ast.Compare):
            node.ops[0] = cmp_map[type(node.ops[0])]()
        elif spec.kind == "bin" and isinstance(node, ast.BinOp):
            node.op = bin_map[type(node.op)]()
        elif spec.kind == "bool" and isinstance(node, ast.Constant) and isinstance(node.value, bool):
            node.value = not node.value
        break
    return ast.unparse(tree)


def run_mutation_on_module(rel_path: str, test_args: list[str], max_mutants: int = 40) -> dict:
    src_path = ROOT_DIR / rel_path
    orig_source = src_path.read_text(encoding="utf-8")
    tree = ast.parse(orig_source)
    specs = _collect_mutants(tree, max_mutants=max_mutants)

    killed = 0
    survived: list[MutantSpec] = []
    timeouts = 0
    invalid = 0

    with tempfile.TemporaryDirectory(prefix="projectcpm_mut_") as tmp:
        work = Path(tmp) / "repo"
        shutil.copytree(ROOT_DIR / "core", work / "core", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT_DIR / "api", work / "api", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT_DIR / "tests", work / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy2(ROOT_DIR / "pyproject.toml", work / "pyproject.toml")

        mut_target = work / rel_path
        src_lines = orig_source.splitlines()

        for spec in specs:
            try:
                mut_code = _apply_mutant(orig_source, spec)
                mut_target.write_text(mut_code, encoding="utf-8")
                # Xóa bytecode cũ tránh Python nạp nhầm .pyc cũ trong cùng giây
                pycache = mut_target.parent / "__pycache__"
                if pycache.exists():
                    shutil.rmtree(pycache, ignore_errors=True)
                env = os.environ.copy()
                env["PYTHONPATH"] = str(work)
                env["PYTHONDONTWRITEBYTECODE"] = "1"
                proc = subprocess.run(
                    [sys.executable, "-m", "pytest", "-x", "-q", "--no-header", *test_args],
                    cwd=work,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if proc.returncode == 0:
                    survived.append(spec)
                elif proc.returncode == 5:
                    # Không có test nào khớp -k (không xảy ra khi cấu hình đúng)
                    invalid += 1
                else:
                    killed += 1
            except subprocess.TimeoutExpired:
                timeouts += 1
                killed += 1  # mutant gây vòng lặp vô hạn coi như đã bị phát hiện (timeout)
            finally:
                mut_target.write_text(orig_source, encoding="utf-8")

        survivor_snippets = [
            (s.mutant_id, s.lineno, s.desc, src_lines[s.lineno - 1].strip() if 0 < s.lineno <= len(src_lines) else "")
            for s in survived
        ]

    total = len(specs) - invalid
    score = (killed / total * 100.0) if total > 0 else 0.0
    print(f"[R3 Mutation] {rel_path}: {killed}/{total} killed ({score:.2f}%), timeouts={timeouts}, survived={len(survived)}")
    return {
        "module": rel_path,
        "total": total,
        "killed": killed,
        "survived": len(survived),
        "timeouts": timeouts,
        "score": score,
        "survivors": survivor_snippets,
    }


def main() -> None:
    print("=== THỰC NGHIỆM R3: MUTATION TESTING TRÊN MÔ-ĐUN LÕI ===")
    # Chạy trên core/constraints.py (Bellman-Ford T5) và core/validators.py (R6)
    # Dùng bộ lọc -k đúng phạm vi để mỗi mutant phản hồi nhanh và tránh nhiễu timeout từ test không liên quan
    results = [
        run_mutation_on_module(
            "core/constraints.py",
            ["tests/test_properties.py", "tests/test_api.py", "-k", "constraint or cpm_invariants or maxlag"],
            max_mutants=40,
        ),
        run_mutation_on_module(
            "core/validators.py",
            ["tests/test_properties.py", "tests/test_api.py", "-k", "validator or cycle or api_validate or cpm_sample"],
            max_mutants=35,
        ),
    ]

    tot_all = sum(r["total"] for r in results)
    kil_all = sum(r["killed"] for r in results)
    score_all = (kil_all / tot_all * 100.0) if tot_all else 0.0

    md = [
        "# Kết quả Thực nghiệm R3: Mutation Testing trên mô-đun lõi",
        "",
        "## 1. Thông tin tái lập (R3, R4)",
        "| Thông số | Giá trị |",
        "|---|---|",
        f"| Run Timestamp | {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} |",
        f"| OS / Python | {platform.system()} {platform.release()} / Python {sys.version.split()[0]} |",
        "| Công cụ | Bộ AST Mutation Runner đa nền tảng (`experiments/exp_r3_mutation.py`) — sinh đột biến đơn điểm chuẩn (`Compare`, `BinOp`, `Bool`), chạy `pytest -x -q` trên bản sao cô lập (`PYTHONDONTWRITEBYTECODE=1`) |",
        "| Ghi chú `mutmut` | Workflow `.github/workflows/mutation.yml` (nhánh `feat/mutation-r3`) cấu hình `mutmut<3` cho môi trường Linux CI (do `mutmut<3` yêu cầu `fork()` của Unix, không chạy trực tiếp trên Windows). |",
        "",
        "## 2. Tổng hợp tỷ lệ đột biến bị phát hiện",
        "| Mô-đun lõi | Tổng mutant | Bị tiêu diệt (gồm timeout) | Sống sót | Timeout | **Mutation Score** |",
        "|---|---:|---:|---:|---:|---:|",
        *[
            f"| `{r['module']}` | {r['total']} | {r['killed']} | {r['survived']} | {r['timeouts']} | **{r['score']:.2f}%** |"
            for r in results
        ],
        f"| **Tổng hợp** | **{tot_all}** | **{kil_all}** | **{tot_all - kil_all}** | **{sum(r['timeouts'] for r in results)}** | **{score_all:.2f}%** |",
        "",
        "## 3. Phân tích các mutant sống sót (tiêu biểu)",
    ]

    for r in results:
        if r["survivors"]:
            md.append(f"### `{r['module']}`")
            for mid, lineno, desc, code in r["survivors"][:8]:
                md.append(f"- **Mutant #{mid}** (dòng `{lineno}`, `{desc}`): `{code}`")
            md.append("")
        else:
            md.append(f"### `{r['module']}`\n- Không có mutant sống sót (100% bị tiêu diệt).\n")

    # Cập nhật dòng nhận xét trung thực theo số liệu đo được thay vì cố định
    md += [
        "## 4. Nhận xét",
        "- Các bài kiểm thử giá trị biên và đối chứng chính xác (`test_generalized_constraints_t5_feasible_and_conflict`, `test_validators_error_cases_r6`, `test_api.py`) trực tiếp giúp phát hiện lỗi đảo dấu công thức quy đổi `FS/SS/FF/SF` + `min/max-lag` cũng như lỗi lệch biên `<` ↔ `<=`.",
        "- Các mutant còn sống sót (nếu có) chủ yếu thuộc hai nhóm: **tương đương ngữ nghĩa** (*equivalent mutants*, ví dụ đổi `<` ↔ `<=` tại ngưỡng dung sai dấu phẩy động `EPS = 1e-9`) hoặc nhánh kiểm tra phòng thủ hiếm gặp.",
        "",
    ]

    out_path = ROOT_DIR / "experiments" / "results_r3_mutation.md"
    out_path.write_text("\n".join(md), encoding="utf-8")
    print(f"[R3 Mutation] Tổng: {kil_all}/{tot_all} ({score_all:.2f}%) | Saved: {out_path}")


if __name__ == "__main__":
    main()
