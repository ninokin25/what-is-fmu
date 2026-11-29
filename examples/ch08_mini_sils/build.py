"""モータプラント FMU をビルドする。

実行: uv run --with pythonfmu python examples/ch08_mini_sils/build.py
"""

from pathlib import Path

from pythonfmu import FmuBuilder

HERE = Path(__file__).resolve().parent


def main() -> None:
    dest = HERE / "fmu"
    dest.mkdir(parents=True, exist_ok=True)
    FmuBuilder.build_FMU(HERE / "motor_plant.py", dest=dest)
    print(f"built: {dest / 'MotorPlant.fmu'}")


if __name__ == "__main__":
    main()
