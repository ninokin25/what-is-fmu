"""第7章: 自作マスタで2つの FMU を連成させる (P制御 + 一次遅れプラント)。

実行: uv run --with pythonfmu python examples/ch07_two_fmu_cosim/run.py

simulate_fmu は1つの FMU しか回せない。複数 FMU の連成では、マスタが
各 FMU のインスタンスを持ち、通信ステップごとに
「出力の取得 -> 相手の入力へ設定 -> doStep」を繰り返す。

閉ループの理論値: 定常値 y_ss = Kp/(1+Kp) * r、時定数 T/(1+Kp)。
ただし連成ではコントローラが1ステップ前の y を使うため、
通信ステップが粗いほど解析解からのずれが大きくなる。
"""

import subprocess
import sys
from pathlib import Path

import numpy as np
from fmpy import extract, read_model_description
from fmpy.fmi2 import FMU2Slave

HERE = Path(__file__).resolve().parent
FMU_DIR = HERE / "fmu"
KP = 2.0
T_PLANT = 0.5
R_REF = 1.0
STOP = 3.0


def ensure_fmus() -> None:
    if (FMU_DIR / "PController.fmu").exists() and (FMU_DIR / "FirstOrderLag.fmu").exists():
        return
    print("FMUs not found; building ...")
    subprocess.run([sys.executable, str(HERE / "build.py")], check=True)


def instantiate(fmu_path: Path, name: str) -> tuple[FMU2Slave, dict]:
    md = read_model_description(str(fmu_path))
    unzipdir = extract(str(fmu_path))
    fmu = FMU2Slave(
        guid=md.guid,
        unzipDirectory=unzipdir,
        modelIdentifier=md.coSimulation.modelIdentifier,
        instanceName=name,
    )
    vrs = {v.name: v.valueReference for v in md.modelVariables}
    fmu.instantiate()
    fmu.setupExperiment(startTime=0.0)
    fmu.enterInitializationMode()
    return fmu, vrs


def run_cosim(dt: float) -> tuple[np.ndarray, np.ndarray]:
    ctrl, cvr = instantiate(FMU_DIR / "PController.fmu", "controller")
    plant, pvr = instantiate(FMU_DIR / "FirstOrderLag.fmu", "plant")
    ctrl.setReal([cvr["Kp"]], [KP])
    plant.setReal([pvr["T"]], [T_PLANT])
    ctrl.exitInitializationMode()
    plant.exitInitializationMode()

    n = int(round(STOP / dt))
    times = np.zeros(n + 1)
    ys = np.zeros(n + 1)
    y = 0.0
    for i in range(n):
        t = i * dt
        # 1. コントローラへ目標値と現在の測定値を渡す
        ctrl.setReal([cvr["r"], cvr["y"]], [R_REF, y])
        # 2. コントローラを進めて操作量を取り出す
        ctrl.doStep(t, dt)
        u = ctrl.getReal([cvr["u"]])[0]
        # 3. プラントへ操作量を渡して進め、新しい出力を取り出す
        plant.setReal([pvr["u"]], [u])
        plant.doStep(t, dt)
        y = plant.getReal([pvr["y"]])[0]
        times[i + 1] = t + dt
        ys[i + 1] = y
    ctrl.terminate()
    ctrl.freeInstance()
    plant.terminate()
    plant.freeInstance()
    return times, ys


def main() -> None:
    ensure_fmus()
    y_ss = KP / (1 + KP) * R_REF
    tau = T_PLANT / (1 + KP)
    results = {}
    for dt in (0.01, 0.1):
        times, ys = run_cosim(dt)
        analytic = y_ss * (1 - np.exp(-times / tau))
        err = np.abs(ys - analytic).max()
        results[dt] = (times, ys)
        print(f"dt={dt:<5}: y(3s)={ys[-1]:.4f} (steady state theory: {y_ss:.4f}), "
              f"max error vs analytic = {err:.4f}")
    print("note: the controller uses y from the previous step; "
          "coarser dt -> larger error")

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.figure(figsize=(7, 3.5))
    for dt, (times, ys) in results.items():
        plt.plot(times, ys, label=f"cosim dt = {dt} s")
    t_fine = np.linspace(0, STOP, 400)
    plt.plot(t_fine, y_ss * (1 - np.exp(-t_fine / tau)), "--", label="analytic")
    plt.xlabel("time [s]")
    plt.ylabel("y")
    plt.title(f"Closed loop: P control (Kp={KP}) + first-order lag (T={T_PLANT})")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    out = HERE / "result.png"
    plt.savefig(out, dpi=150)
    print(f"plot saved: {out}")


if __name__ == "__main__":
    main()
