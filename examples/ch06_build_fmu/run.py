"""第6章: 自作 FMU をビルドし、FMPy で実行して解析解と照合する。

実行: uv run --with pythonfmu python examples/ch06_build_fmu/run.py

ステップ入力 u=1 に対する一次遅れ系の応答は y(t) = 1 - exp(-t/T)。
FMU の出力がこの解析解と一致することを確認する。
"""

import subprocess
import sys
from pathlib import Path

import numpy as np
from fmpy import simulate_fmu

HERE = Path(__file__).resolve().parent
FMU_PATH = HERE / "fmu" / "FirstOrderLag.fmu"
T_CONST = 0.5


def ensure_fmu() -> Path:
    if FMU_PATH.exists():
        return FMU_PATH
    print("FMU not found; building ...")
    subprocess.run([sys.executable, str(HERE / "build.py")], check=True)
    return FMU_PATH


def main() -> None:
    fmu = ensure_fmu()
    t = np.arange(0.0, 3.0 + 1e-9, 0.01)
    inp = np.zeros(len(t), dtype=[("time", np.float64), ("u", np.float64)])
    inp["time"] = t
    inp["u"] = 1.0  # ステップ入力
    res = simulate_fmu(str(fmu), fmi_type="CoSimulation",
                       start_time=0.0, stop_time=3.0, step_size=0.01,
                       input=inp, output=["y"])
    analytic = 1.0 - np.exp(-res["time"] / T_CONST)
    err = np.abs(res["y"] - analytic)
    print(f"rows={len(res)}")
    print(f"y(3s) = {res['y'][-1]:.4f} (analytic: {analytic[-1]:.4f})")
    print(f"max |y - analytic| = {err.max():.2e}")

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.figure(figsize=(7, 3.5))
    plt.plot(res["time"], res["y"], label="FMU output y")
    plt.plot(res["time"], analytic, "--", label="analytic 1 - exp(-t/T)")
    plt.xlabel("time [s]")
    plt.ylabel("y")
    plt.title("FirstOrderLag FMU: step response (T = 0.5 s)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    out = HERE / "result.png"
    plt.savefig(out, dpi=150)
    print(f"plot saved: {out}")


if __name__ == "__main__":
    main()
