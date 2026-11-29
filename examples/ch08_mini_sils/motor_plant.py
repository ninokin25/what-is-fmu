"""DCモータのプラントモデル定義。

dω/dt = (Kt * u - b * ω - d) / J
dθ/dt = ω

u: 印加電圧 [V] (入力), d: 外乱トルク [N・m] (入力)
ω: 角速度 [rad/s] (出力), θ: 回転角 [rad] (出力)
J: 慣性モーメント, b: 粘性摩擦係数, Kt: トルク定数 (パラメータ)

PythonFMU を使って Co-Simulation 用 FMU (FMI 2.0) として書き出す。
"""

import math

from pythonfmu import Fmi2Causality, Fmi2Slave, Fmi2Variability, Real


class MotorPlant(Fmi2Slave):
    author = "what-is-fmu"
    description = "DC motor plant: dω/dt = (Kt*u - b*ω - d)/J, dθ/dt = ω"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.u = 0.0
        self.d = 0.0
        self.omega = 0.0
        self.theta = 0.0
        self.J = 0.02
        self.b = 0.05
        self.Kt = 0.05
        self.register_variable(Real("u", causality=Fmi2Causality.input))
        self.register_variable(Real("d", causality=Fmi2Causality.input))
        self.register_variable(Real("omega", causality=Fmi2Causality.output))
        self.register_variable(Real("theta", causality=Fmi2Causality.output))
        for name in ("J", "b", "Kt"):
            self.register_variable(
                Real(name, causality=Fmi2Causality.parameter,
                     variability=Fmi2Variability.tunable)
            )

    def do_step(self, current_time: float, step_size: float) -> bool:
        # ω は厳密解で更新 (入力一定の前提)、θ は台形則で積分する
        omega_ss = (self.Kt * self.u - self.d) / self.b
        tau = self.J / self.b
        omega_new = omega_ss + (self.omega - omega_ss) * math.exp(-step_size / tau)
        self.theta += 0.5 * (self.omega + omega_new) * step_size
        self.omega = omega_new
        return True
