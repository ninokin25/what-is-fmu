"""第8章: モータ制御 SILS — プラントFMU + PI制御ソフトウェア + テストハーネス。

実行: uv run --with pythonfmu python examples/ch08_mini_sils/run.py

構成 (第7章の連成を、SILS の形にしたもの):
- プラント: MotorPlant FMU (第6章と同じ PythonFMU 製)
- 制御ソフトウェア: 100 Hz 周期で動く PI 制御器 (素の Python コード = テスト対象の ECU ソフト)
- テストハーネス: シナリオを実行し、判定基準に対する合否をレポートする

シナリオ:
  A. ステップ応答: 目標角速度 10 rad/s へ立ち上げる
  B. 外乱応答: 1.5 s で外乱トルク 0.1 N・m を加え、復帰を見る
"""

import subprocess
import sys
from pathlib import Path

import numpy as np
from fmpy import extract, read_model_description
from fmpy.fmi2 import FMU2Slave

HERE = Path(__file__).resolve().parent
FMU_PATH = HERE / "fmu" / "MotorPlant.fmu"

DT = 0.01          # 制御周期 = 通信ステップ [s] (100 Hz)
U_MAX = 12.0       # 電圧飽和 [V]
KP, KI = 3.0, 8.0  # PI ゲイン
TARGET = 10.0      # 目標角速度 [rad/s]
STOP = 3.0


class PIController:
    """テスト対象の制御ソフトウェア (100 Hz タスクを想定)。"""

    def __init__(self, kp: float, ki: float, dt: float):
        self.kp, self.ki, self.dt = kp, ki, dt
        self.integral = 0.0

    def step(self, target: float, omega: float) -> float:
        error = target - omega
        self.integral += error * self.dt
        # アンチワインドアップ: 積分項を出力飽和の範囲に収める
        self.integral = float(np.clip(self.integral, -U_MAX / self.ki, U_MAX / self.ki))
        u = self.kp * error + self.ki * self.integral
        return float(np.clip(u, -U_MAX, U_MAX))


def ensure_fmu() -> None:
    if FMU_PATH.exists():
        return
    print("FMU not found; building ...")
    subprocess.run([sys.executable, str(HERE / "build.py")], check=True)


def run_scenario(disturbance_at: float | None) -> dict:
    md = read_model_description(str(FMU_PATH))
    unzipdir = extract(str(FMU_PATH))
    fmu = FMU2Slave(guid=md.guid, unzipDirectory=unzipdir,
                    modelIdentifier=md.coSimulation.modelIdentifier,
                    instanceName="motor")
    vrs = {v.name: v.valueReference for v in md.modelVariables}
    fmu.instantiate()
    fmu.setupExperiment(startTime=0.0)
    fmu.enterInitializationMode()
    fmu.exitInitializationMode()

    ctrl = PIController(KP, KI, DT)
    n = int(round(STOP / DT))
    times = np.zeros(n + 1)
    omegas = np.zeros(n + 1)
    us = np.zeros(n + 1)
    omega = 0.0
    for i in range(n):
        t = i * DT
        u = ctrl.step(TARGET, omega)
        d = 0.1 if (disturbance_at is not None and t >= disturbance_at) else 0.0
        fmu.setReal([vrs["u"], vrs["d"]], [u, d])
        fmu.doStep(t, DT)
        omega = fmu.getReal([vrs["omega"]])[0]
        times[i + 1] = t + DT
        omegas[i + 1] = omega
        us[i + 1] = u
    fmu.terminate()
    fmu.freeInstance()
    return {"time": times, "omega": omegas, "u": us}


def judge(name: str, res: dict, disturbance_at: float | None) -> list[tuple[str, bool, str]]:
    t, w = res["time"], res["omega"]
    checks = []
    if disturbance_at is None:
        settled = np.where(np.abs(w - TARGET) <= 0.02 * TARGET)[0]
        # 2% 以内に入ってから出なくなる時刻を整定時間とする
        settling = None
        for idx in settled:
            if np.all(np.abs(w[idx:] - TARGET) <= 0.02 * TARGET):
                settling = t[idx]
                break
        overshoot = (w.max() - TARGET) / TARGET * 100
        ss_err = abs(w[-1] - TARGET) / TARGET * 100
        checks.append(("settling time < 1.5 s", settling is not None and settling < 1.5,
                       f"{settling:.2f} s" if settling else "never"))
        checks.append(("overshoot < 10 %", overshoot < 10, f"{overshoot:.1f} %"))
        checks.append(("steady-state error < 2 %", ss_err < 2, f"{ss_err:.2f} %"))
    else:
        i0 = np.searchsorted(t, disturbance_at)
        dip = np.abs(w[i0:] - TARGET).max()
        rec = None
        for idx in range(i0, len(t)):
            if np.all(np.abs(w[idx:] - TARGET) <= 0.02 * TARGET):
                rec = t[idx] - disturbance_at
                break
        checks.append(("max deviation after disturbance < 1.0 rad/s", dip < 1.0,
                       f"{dip:.2f} rad/s"))
        checks.append(("recovery to ±2 % within 1.0 s", rec is not None and rec < 1.0,
                       f"{rec:.2f} s" if rec is not None else "never"))
    print(f"== {name} ==")
    for label, ok, value in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {label}: {value}")
    return checks


def main() -> None:
    ensure_fmu()
    results = {}
    all_checks = []
    res_a = run_scenario(disturbance_at=None)
    all_checks += judge("Scenario A: step response (target 10 rad/s)", res_a, None)
    res_b = run_scenario(disturbance_at=1.5)
    all_checks += judge("Scenario B: disturbance 0.1 N·m at 1.5 s", res_b, 1.5)
    results["A"] = res_a
    results["B"] = res_b
    passed = sum(1 for _, ok, _ in all_checks if ok)
    print(f"\n{passed}/{len(all_checks)} checks passed")

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.5))
    for ax, key, title in ((axes[0], "A", "A: step response"),
                           (axes[1], "B", "B: disturbance at 1.5 s")):
        res = results[key]
        ax.plot(res["time"], res["omega"], label="omega [rad/s]")
        ax.axhline(TARGET, color="gray", ls="--", label="target 10 rad/s")
        ax.set_title(title)
        ax.set_xlabel("time [s]")
        ax.legend()
        ax.grid(True)
    fig.tight_layout()
    out = HERE / "result.png"
    fig.savefig(out, dpi=150)
    print(f"plot saved: {out}")


if __name__ == "__main__":
    main()
