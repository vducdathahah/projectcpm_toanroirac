import cProfile
import pstats
import io
import random
from benchmark_psplib import parse_psplib_sm
from rcpsp_core import solve_ga_fbi

def profile_instance(filepath: str):
    inst = parse_psplib_sm(filepath)
    pr = cProfile.Profile()
    pr.enable()
    solve_ga_fbi(inst, pop_size=30, generations=30)
    pr.disable()

    s = io.StringIO()
    ps = pstats.Stats(pr, stream=s).sort_stats("cumtime")
    ps.print_stats(15)
    print(s.getvalue())

if __name__ == "__main__":
    # Thay bằng đường dẫn file thực tế khi chạy
    profile_instance("data/j1201_1.sm")
