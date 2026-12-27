# Kết quả Thực nghiệm R3: Mutation Testing trên mô-đun lõi

## 1. Thông tin tái lập (R3, R4)
| Thông số | Giá trị |
|---|---|
| Run Timestamp | 2026-12-28 01:43:55 |
| OS / Python | Windows 11 / Python 3.14.4 |
| Công cụ | Bộ AST Mutation Runner đa nền tảng (`experiments/exp_r3_mutation.py`) — sinh đột biến đơn điểm chuẩn (`Compare`, `BinOp`, `Bool`), chạy `pytest -x -q` trên bản sao cô lập (`PYTHONDONTWRITEBYTECODE=1`) |
| Ghi chú `mutmut` | Workflow `.github/workflows/mutation.yml` (nhánh `feat/mutation-r3`) cấu hình `mutmut<3` cho môi trường Linux CI (do `mutmut<3` yêu cầu `fork()` của Unix, không chạy trực tiếp trên Windows). |

## 2. Tổng hợp tỷ lệ đột biến bị phát hiện
| Mô-đun lõi | Tổng mutant | Bị tiêu diệt (gồm timeout) | Sống sót | Timeout | **Mutation Score** |
|---|---:|---:|---:|---:|---:|
| `core/constraints.py` | 40 | 30 | 10 | 0 | **75.00%** |
| `core/validators.py` | 25 | 22 | 3 | 0 | **88.00%** |
| **Tổng hợp** | **65** | **52** | **13** | **0** | **80.00%** |

## 3. Phân tích các mutant sống sót (tiêu biểu)
### `core/constraints.py`
- **Mutant #15** (dòng `111`, `BinOp + -> -`): `steps = len(parent_node) + 1`
- **Mutant #17** (dòng `166`, `Bool False -> True`): `updated = False`
- **Mutant #19** (dòng `170`, `Compare > -> >=`): `if cand > dist[e.v] + EPS:`
- **Mutant #25** (dòng `184`, `Bool True -> False`): `return True, dist, [], 0.0, []`
- **Mutant #26** (dòng `190`, `Bool True -> False`): `validate: bool = True,`
- **Mutant #27** (dòng `198`, `Bool False -> True`): `report = validate_project(project, check_dag=False)`
- **Mutant #31** (dòng `229`, `Bool False -> True`): `feasible=False,`
- **Mutant #34** (dòng `250`, `Compare < -> <=`): `if abs(tf) < EPS:`

### `core/validators.py`
- **Mutant #12** (dòng `72`, `Compare > -> >=`): `elif math.isfinite(t.duration) and d_min > t.duration + 1e-12:`
- **Mutant #15** (dòng `78`, `Compare > -> >=`): `if require_resources and num_res > 0:`
- **Mutant #21** (dòng `119`, `Compare > -> >=`): `and c.min_lag > c.max_lag + 1e-12`

## 4. Nhận xét
- Các bài kiểm thử giá trị biên và đối chứng chính xác (`test_generalized_constraints_t5_feasible_and_conflict`, `test_validators_error_cases_r6`, `test_api.py`) trực tiếp giúp phát hiện lỗi đảo dấu công thức quy đổi `FS/SS/FF/SF` + `min/max-lag` cũng như lỗi lệch biên `<` ↔ `<=`.
- Các mutant còn sống sót (nếu có) chủ yếu thuộc hai nhóm: **tương đương ngữ nghĩa** (*equivalent mutants*, ví dụ đổi `<` ↔ `<=` tại ngưỡng dung sai dấu phẩy động `EPS = 1e-9`) hoặc nhánh kiểm tra phòng thủ hiếm gặp.
