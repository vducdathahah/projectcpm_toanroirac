"""Tập lệnh tái lập toàn bộ thực nghiệm của ProjectCPM (yêu cầu R4).

Mặc định chạy các thực nghiệm không cần tải PSPLIB trước (`N2`, `N3`, `R8`, `R3`, `SRCPSP`).
Nếu truyền `--psplib-dir <path>` (chứa j30/, j120/, j30opt.sm, j120lb.sm, j120hrs.sm) sẽ
chạy thêm thực nghiệm chính thức `N1` trên PSPLIB J30 & J120.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


def _run(script: str, extra: list[str] | None = None) -> None:
    cmd = [sys.executable, str(ROOT_DIR / "experiments" / script), *(extra or [])]
    print(f"\n>>> Đang chạy: {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, cwd=ROOT_DIR, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy lại toàn bộ thực nghiệm ProjectCPM (R4)")
    parser.add_argument(
        "--psplib-dir",
        type=Path,
        default=None,
        help="Thư mục dữ liệu PSPLIB để chạy thêm thực nghiệm N1",
    )
    parser.add_argument("--j30-per-group", type=int, default=2, help="0 = toàn bộ 480 thực thể J30")
    parser.add_argument("--j120-per-group", type=int, default=1, help="0 = toàn bộ 600 thực thể J120")
    parser.add_argument("--skip-mutation", action="store_true", help="Bỏ qua mutation testing (R3)")
    args = parser.parse_args()

    _run("exp_n2_cpm_check.py")
    _run("exp_n3_benchmark_crashing.py")
    _run("exp_r8_profile.py")

    srcpsp_args = ["--psplib-dir", str(args.psplib_dir)] if args.psplib_dir else []
    _run("exp_ext_srcpsp.py", srcpsp_args)

    if not args.skip_mutation:
        _run("exp_r3_mutation.py")

    if args.psplib_dir is not None:
        _run(
            "exp_n1_psplib.py",
            [
                "--psplib-dir",
                str(args.psplib_dir),
                "--j30-per-group",
                str(args.j30_per_group),
                "--j120-per-group",
                str(args.j120_per_group),
            ],
        )

    print("\n=== HOÀN TẤT TOÀN BỘ THỰC NGHIỆM ===")


if __name__ == "__main__":
    main()
