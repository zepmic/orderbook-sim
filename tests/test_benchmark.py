import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "benchmarks" / "bench_book.py"


def load_bench():
    spec = importlib.util.spec_from_file_location("bench_book", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_benchmark_run_is_reproducible_for_a_seed():
    bench = load_bench()
    first = bench.run(500, seed=3)
    second = bench.run(500, seed=3)
    assert first["orders"] == 500
    assert first["cancels"] == second["cancels"]
    assert first["events"] == second["events"]
