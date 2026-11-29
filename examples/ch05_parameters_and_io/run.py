"""第5章: パラメータ変更・入力信号・通信ステップの影響を体験する。

実行: uv run python examples/ch05_parameters_and_io/run.py

1. パラメータ: BouncingBall の反発係数 e を変えると跳ね返りが変わる
2. 入力信号: Feedthrough FMU に正弦波を入力し、そのまま出力されることを確認
3. 通信ステップ: CS の通信ステップは「積分ステップ」ではない。
   軌道は変わらないが、入力信号の渡し方 (ゼロ次ホールド) には効いてくる
"""

import io
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
from fmpy import simulate_fmu

HERE = Path(__file__).resolve().parent
FMU_DIR = HERE / "fmu"
REFERENCE_FMUS_URL = (
    "https://github.com/modelica/Reference-FMUs/"
    "releases/download/v0.0.42/Reference-FMUs.zip"
)


def fetch_fmu(name: str) -> Path:
    path = FMU_DIR / f"{name}.fmu"
    if path.exists():
        return path
    print(f"Downloading Reference FMUs ({name}) ...")
    with urllib.request.urlopen(REFERENCE_FMUS_URL, timeout=120) as r:
        archive = zipfile.ZipFile(io.BytesIO(r.read()))
    FMU_DIR.mkdir(parents=True, exist_ok=True)
    with archive.open(f"3.0/{name}.fmu") as src, path.open("wb") as dst:
        dst.write(src.read())
    return path


def part1_parameters(bb: Path) -> dict:
    print("== 1. Parameter: coefficient of restitution e ==")
    results = {}
    for e in (0.9, 0.5):
        res = simulate_fmu(str(bb), start_time=0.0, stop_time=3.0,
                           start_values={"e": e}, output=["h"])
        # 最初の落下 (t<0.6) を除いた最大値 = 1回目の跳ね返りの頂点
        peak = res["h"][res["time"] > 0.6].max()
        results[e] = res
        print(f"  e={e}: first bounce peak h = {peak:.3f} m (theory: e^2 = {e*e:.2f} m)")
    return results


def run_feedthrough(ft: Path, dt: float):
    """正弦波をサンプリング間隔 dt で Feedthrough に入力する。"""
    t = np.arange(0.0, 1.0 + 1e-9, dt)
    inp = np.zeros(len(t), dtype=[("time", np.float64),
                                  ("Float64_continuous_input", np.float64)])
    inp["time"] = t
    inp["Float64_continuous_input"] = np.sin(2 * np.pi * t)
    return simulate_fmu(str(ft), fmi_type="CoSimulation",
                        start_time=0.0, stop_time=1.0, step_size=dt,
                        output_interval=0.005,
                        input=inp, output=["Float64_continuous_output"])


def part2_input(ft: Path) -> None:
    print("== 2. Input signal: Feedthrough (dt = 0.01 s) ==")
    res = run_feedthrough(ft, dt=0.01)
    err = np.abs(res["Float64_continuous_output"] - np.sin(2 * np.pi * res["time"]))
    print(f"  rows={len(res)}, max |output - sin(2*pi*t)| = {err.max():.2e}")


def part3_step_size(bb: Path, ft: Path):
    print("== 3. Communication step size ==")
    # (a) CS の軌道は通信ステップでは変わらない (内部ソルバが刻むため)
    coarse = simulate_fmu(str(bb), fmi_type="CoSimulation",
                          start_time=0.0, stop_time=3.0, step_size=0.1,
                          output_interval=0.005, output=["h"])
    fine = simulate_fmu(str(bb), fmi_type="CoSimulation",
                        start_time=0.0, stop_time=3.0, step_size=0.001,
                        output_interval=0.005, output=["h"])
    diff = np.abs(coarse["h"] - fine["h"]).max()
    print(f"  (a) BouncingBall CS: max |h(step=0.1) - h(step=0.001)| = {diff:.2e}")
    # (b) 入力は通信ステップの間ホールドされるので、粗いと信号が歪む
    print("  (b) Feedthrough input sampling vs true sine:")
    results = {}
    for dt in (0.2, 0.05, 0.01):
        res = run_feedthrough(ft, dt=dt)
        err = np.abs(res["Float64_continuous_output"]
                     - np.sin(2 * np.pi * res["time"])).max()
        results[dt] = res
        print(f"      dt={dt:<5}: max error = {err:.4f}")
    return results


def main() -> None:
    bb = fetch_fmu("BouncingBall")
    ft = fetch_fmu("Feedthrough")
    param_results = part1_parameters(bb)
    part2_input(ft)
    feed_results = part3_step_size(bb, ft)

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.5))
    for e, res in param_results.items():
        axes[0].plot(res["time"], res["h"], label=f"e = {e}")
    axes[0].set_title("Parameter: restitution e")
    axes[0].set_xlabel("time [s]")
    axes[0].set_ylabel("height h [m]")
    axes[0].legend()
    axes[0].grid(True)
    t_fine = np.linspace(0, 1, 500)
    axes[1].plot(t_fine, np.sin(2 * np.pi * t_fine), label="true sine", alpha=0.6)
    res = feed_results[0.2]
    axes[1].plot(res["time"], res["Float64_continuous_output"],
                 drawstyle="steps-post", label="FMU output (dt = 0.2 s)")
    axes[1].set_title("Input held between communication steps")
    axes[1].set_xlabel("time [s]")
    axes[1].set_ylabel("Float64 output")
    axes[1].legend()
    axes[1].grid(True)
    fig.tight_layout()
    out = HERE / "result.png"
    fig.savefig(out, dpi=150)
    print(f"plot saved: {out}")


if __name__ == "__main__":
    main()
