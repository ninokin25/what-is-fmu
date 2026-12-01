"""BEV プラント FMU をビルドする。

実行: uv run --with pythonfmu python examples/appendix_bev_silkit/build.py
"""

from pathlib import Path

from pythonfmu import FmuBuilder

HERE = Path(__file__).resolve().parent


def main() -> None:
    dest = HERE / "fmu"
    dest.mkdir(parents=True, exist_ok=True)
    FmuBuilder.build_FMU(HERE / "bev_plant.py", dest=dest)
    print(f"built: {dest / 'BevPlant.fmu'}")


if __name__ == "__main__":
    main()
