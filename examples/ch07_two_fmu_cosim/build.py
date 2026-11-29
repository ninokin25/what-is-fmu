"""連成に使う2つの FMU をビルドする。

- PController.fmu: このフォルダの p_controller.py から
- FirstOrderLag.fmu: 第6章のモデル定義 (../ch06_build_fmu/first_order_lag.py) を再利用

実行: uv run --with pythonfmu python examples/ch07_two_fmu_cosim/build.py
"""

from pathlib import Path

from pythonfmu import FmuBuilder

HERE = Path(__file__).resolve().parent


def main() -> None:
    dest = HERE / "fmu"
    dest.mkdir(parents=True, exist_ok=True)
    FmuBuilder.build_FMU(HERE / "p_controller.py", dest=dest)
    print(f"built: {dest / 'PController.fmu'}")
    plant_model = HERE.parent / "ch06_build_fmu" / "first_order_lag.py"
    FmuBuilder.build_FMU(plant_model, dest=dest)
    print(f"built: {dest / 'FirstOrderLag.fmu'}")


if __name__ == "__main__":
    main()
