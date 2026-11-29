"""first_order_lag.py から FirstOrderLag.fmu をビルドする。

実行: uv run --with pythonfmu python examples/ch06_build_fmu/build.py
生成先: examples/ch06_build_fmu/fmu/FirstOrderLag.fmu (FMI 2.0, Co-Simulation)
"""

from pathlib import Path

from pythonfmu import FmuBuilder

HERE = Path(__file__).resolve().parent


def main() -> None:
    dest = HERE / "fmu"
    dest.mkdir(parents=True, exist_ok=True)
    FmuBuilder.build_FMU(HERE / "first_order_lag.py", dest=dest)
    print(f"built: {dest / 'FirstOrderLag.fmu'}")


if __name__ == "__main__":
    main()
