"""第3章: FMPy で BouncingBall FMU (FMI 3.0) を実行する。

事前にリポジトリのルートで `uv sync` を済ませておくこと。
実行: uv run python examples/ch03_bouncing_ball/run.py

FMU は Modelica Association の Reference FMUs (v0.0.42) から
初回実行時に自動でダウンロードする。FMU 自体はリポジトリに含めない。
"""

import io
import urllib.request
import zipfile
from pathlib import Path

from fmpy import simulate_fmu

HERE = Path(__file__).resolve().parent
FMU_PATH = HERE / "fmu" / "BouncingBall.fmu"
REFERENCE_FMUS_URL = (
    "https://github.com/modelica/Reference-FMUs/"
    "releases/download/v0.0.42/Reference-FMUs.zip"
)


def fetch_fmu() -> Path:
    """Reference FMUs のアーカイブから BouncingBall.fmu (FMI 3.0) を取り出す。"""
    if FMU_PATH.exists():
        return FMU_PATH
    print("Downloading Reference FMUs ...")
    with urllib.request.urlopen(REFERENCE_FMUS_URL, timeout=120) as r:
        archive = zipfile.ZipFile(io.BytesIO(r.read()))
    FMU_PATH.parent.mkdir(parents=True, exist_ok=True)
    with archive.open("3.0/BouncingBall.fmu") as src, FMU_PATH.open("wb") as dst:
        dst.write(src.read())
    print(f"FMU saved: {FMU_PATH}")
    return FMU_PATH


def main() -> None:
    fmu = fetch_fmu()

    # シミュレーション (0〜3秒, 高さ h と速度 v を出力)
    res = simulate_fmu(
        str(fmu),
        start_time=0.0,
        stop_time=3.0,
        output=["h", "v"],
    )
    t, h, v = res["time"], res["h"], res["v"]
    print(f"steps: {len(t)}, t: {t[0]}..{t[-1]}")
    print(f"h: max={h.max():.3f} min={h.min():.3f}, "
          f"final h={h[-1]:.4f}, v={v[-1]:.4f}")

    # 高さのグラフを保存
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.figure(figsize=(7, 3.5))
    plt.plot(t, h)
    plt.xlabel("time [s]")
    plt.ylabel("height h [m]")
    plt.title("BouncingBall FMU (FMI 3.0, FMPy)")
    plt.grid(True)
    plt.tight_layout()
    out = HERE / "result.png"
    plt.savefig(out, dpi=150)
    print(f"plot saved: {out}")


if __name__ == "__main__":
    main()
