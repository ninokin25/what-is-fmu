"""BEV プラント FMU の事前検証（FMPy マスタで単体実行する）。

SIL Kit に載せる前に、FMU 単体の振る舞いが期待通りかを確認するための
スクリプト。ここで得た値が、SIL Kit 上での再現チェックの期待値になる。

シナリオ（トルク要求の時系列）:
  A  0- 8 s : +250 Nm（加速）
  B  8-18 s :  +15 Nm（巡航相当）
  C 18-23 s : -120 Nm（回生ブレーキ）
  D 23-30 s :    0 Nm（惰行）

実行: uv run --with fmpy python examples/appendix_bev_silkit/run_fmpy.py
"""

from pathlib import Path

from fmpy import extract, read_model_description

HERE = Path(__file__).resolve().parent
FMU = HERE / "fmu" / "BevPlant.fmu"

DT = 0.01  # 通信ステップ [s]（SIL Kit 側の StepSize 10 ms と合わせる）


def torque_profile(t: float) -> float:
    if t < 8.0:
        return 250.0
    if t < 18.0:
        return 15.0
    if t < 23.0:
        return -120.0
    return 0.0


def main() -> None:
    if not FMU.exists():
        raise SystemExit("BevPlant.fmu がありません。先に build.py を実行してください")

    md = read_model_description(FMU)
    unzip_dir = extract(FMU)
    from fmpy.fmi2 import FMU2Slave

    fmu = FMU2Slave(
        guid=md.guid,
        unzipDirectory=unzip_dir,
        modelIdentifier=md.coSimulation.modelIdentifier,
        instanceName="bev",
    )
    fmu.instantiate()
    fmu.setupExperiment(startTime=0.0)
    fmu.enterInitializationMode()
    fmu.exitInitializationMode()

    vr = {v.name: v.valueReference for v in md.modelVariables}
    rows = []
    t = 0.0
    soc_at = {}
    while t < 30.0 - 1e-9:
        fmu.setReal([vr["torque_req"]], [torque_profile(t)])
        fmu.doStep(currentCommunicationPoint=t, communicationStepSize=DT)
        t += DT
        v, soc, dist = fmu.getReal(
            [vr["vehicle_speed"], vr["soc"], vr["distance"]]
        )
        rows.append((t, v, soc, dist))
        for mark in (8.0, 18.0, 23.0, 30.0):
            if abs(t - mark) < DT / 2:
                soc_at[mark] = (v, soc, dist)
    fmu.terminate()
    fmu.freeInstance()

    print(f"{'時刻':>6} {'車速[km/h]':>10} {'SOC[%]':>8} {'距離[m]':>9}")
    for mark in (8.0, 18.0, 23.0, 30.0):
        v, soc, dist = soc_at[mark]
        print(f"{mark:5.0f}s {v * 3.6:10.1f} {soc:8.2f} {dist:9.0f}")

    v_max = max(r[1] for r in rows)
    print(f"\n最高車速: {v_max * 3.6:.1f} km/h")
    print(f"SOC 変化: 80.00 -> {rows[-1][2]:.2f} %（正味 {- (rows[-1][2] - 80.0):.2f} ポイント消費）")
    print(f"回生フェーズ C の SOC 回復: {soc_at[23.0][1] - soc_at[18.0][1]:+.2f} ポイント")


if __name__ == "__main__":
    main()
