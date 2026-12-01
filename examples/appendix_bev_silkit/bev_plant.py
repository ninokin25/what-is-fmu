"""簡易 BEV（電気自動車）プラント FMU。

付録「SIL Kit FMU Importer で環境を作る」のサンプル。
縦方向の運動方程式と、バッテリ SOC の収支だけを持つ最小モデル。

- 入力: torque_req [Nm] … モータへのトルク要求（負値は回生ブレーキ）
- 出力: vehicle_speed [m/s], soc [%], distance [m]
- パラメータ: mass [kg], capacity_kwh [kWh], soc_init [%]

実行環境に Python が必要な PythonFMU 製 FMU（FMI 2.0 / Co-Simulation）。
"""

import math

from pythonfmu import Fmi2Causality, Fmi2Slave, Fmi2Variability, Real

G = 9.81


class BevPlant(Fmi2Slave):

    author = "what-is-fmu"
    description = "Simple BEV plant: longitudinal dynamics + battery SOC"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        # 状態
        self.vehicle_speed = 0.0  # [m/s]
        self.soc = 80.0           # [%]（soc_init で初期化される）
        self.distance = 0.0       # [m]

        # 入力
        self.torque_req = 0.0     # [Nm]

        # パラメータ（FMU のパラメータとして公開するもの）
        self.mass = 1500.0          # [kg]
        self.capacity_kwh = 40.0    # [kWh]
        self.soc_init = 80.0        # [%]

        # 固定の係数（モデル内部の定数）
        self.gear_ratio = 8.0       # 減速比
        self.wheel_radius = 0.32    # [m]
        self.c_rr = 0.01            # 転がり抵抗係数
        self.k_air = 0.40           # 空気抵抗係数 0.5 * rho * Cd * A [kg/m]
        self.eta_drive = 0.90       # 駆動時の効率
        self.eta_regen = 0.70       # 回生時の効率

        self.register_variable(Real("torque_req", causality=Fmi2Causality.input))
        self.register_variable(Real("vehicle_speed", causality=Fmi2Causality.output))
        self.register_variable(Real("soc", causality=Fmi2Causality.output))
        self.register_variable(Real("distance", causality=Fmi2Causality.output))
        for name in ("mass", "capacity_kwh", "soc_init"):
            self.register_variable(
                Real(name, causality=Fmi2Causality.parameter,
                     variability=Fmi2Variability.tunable)
            )

    def enter_initialization_mode(self):
        # パラメータ soc_init が確定したあとで SOC の初期値を反映する
        self.soc = self.soc_init
        return super().enter_initialization_mode()

    def do_step(self, current_time: float, step_size: float) -> bool:
        # 通信ステップを 10 ms 以下に刻んで積分し、ステップ幅への依存を小さくする
        n = max(1, math.ceil(step_size / 0.01))
        h = step_size / n
        for _ in range(n):
            v = self.vehicle_speed
            f_trac = self.torque_req * self.gear_ratio / self.wheel_radius
            f_roll = self.c_rr * self.mass * G if v > 0.0 else 0.0
            f_air = self.k_air * v * abs(v)
            accel = (f_trac - f_roll - f_air) / self.mass
            v_new = v + accel * h
            if v_new < 0.0:
                v_new = 0.0  # 停止したら後退しない（簡易モデル）
            # 電力収支はステップ開始時点の速度で評価する
            p_mech = f_trac * v  # [W]
            if p_mech >= 0.0:
                p_elec = p_mech / self.eta_drive
            else:
                p_elec = p_mech * self.eta_regen  # 負値 = 充電（回生）
            e_total_j = self.capacity_kwh * 1000.0 * 3600.0  # [J]
            self.soc -= p_elec * h / e_total_j * 100.0
            self.soc = min(100.0, max(0.0, self.soc))
            self.distance += v_new * h
            self.vehicle_speed = v_new
        return True
