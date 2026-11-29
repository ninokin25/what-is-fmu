"""第4章: 同じ FMU を Model Exchange と Co-Simulation で実行して比較する。

実行: uv run python examples/ch04_me_vs_cs/run.py

BouncingBall.fmu (FMI 3.0) は ME / CS の両方に対応している。
- ME: ソルバは呼び出し側 (FMPy) が持ち、ステップ幅はソルバが適応的に決める
- CS: ソルバは FMU 内蔵で、呼び出し側は一定の通信ステップで進める
"""

import io
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
from fmpy import simulate_fmu

HERE = Path(__file__).resolve().parent
FMU_PATH = HERE / "fmu" / "BouncingBall.fmu"
REFERENCE_FMUS_URL = (
    "https://github.com/modelica/Reference-FMUs/"
    "releases/download/v0.0.42/Reference-FMUs.zip"
)


def fetch_fmu() -> Path:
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

    # Co-Simulation: 通信ステップ 0.01s で 3 秒
    cs = simulate_fmu(str(fmu), fmi_type="CoSimulation",
                      start_time=0.0, stop_time=3.0,
                      step_size=0.01, output=["h"])
    # Model Exchange: ソルバ (FMPy 側) がステップを決める。出力間隔は 0.01s
    me = simulate_fmu(str(fmu), fmi_type="ModelExchange",
                      start_time=0.0, stop_time=3.0,
                      output_interval=0.01, output=["h"])

    print(f"CS: rows={len(cs)} (communication step = 0.01 s)")
    print(f"ME: rows={len(me)} (solver = CVode, adaptive steps; output every 0.01 s)")

    # 同じ時刻グリッドで高さ h を比べる
    h_cs = np.interp(me["time"], cs["time"], cs["h"])
    diff = np.abs(me["h"] - h_cs)
    print(f"h difference ME vs CS: max={diff.max():.6f} m at t={me['time'][diff.argmax()]:.2f} s")

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.figure(figsize=(7, 3.5))
    plt.plot(cs["time"], cs["h"], label="Co-Simulation (step=0.01s)")
    plt.plot(me["time"], me["h"], "--", label="Model Exchange (adaptive)")
    plt.xlabel("time [s]")
    plt.ylabel("height h [m]")
    plt.title("BouncingBall: ME vs CS")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    out = HERE / "result.png"
    plt.savefig(out, dpi=150)
    print(f"plot saved: {out}")


if __name__ == "__main__":
    main()
