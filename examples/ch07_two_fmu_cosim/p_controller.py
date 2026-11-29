"""P 制御コントローラのモデル定義。

u = Kp * (r - y)   (r: 目標値, y: 測定値, u: 操作量)
状態を持たない代数式だけの FMU。
"""

from pythonfmu import Fmi2Causality, Fmi2Slave, Fmi2Variability, Real


class PController(Fmi2Slave):
    author = "what-is-fmu"
    description = "Proportional controller: u = Kp * (r - y)"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.r = 0.0
        self.y = 0.0
        self.u = 0.0
        self.Kp = 2.0
        self.register_variable(Real("r", causality=Fmi2Causality.input))
        self.register_variable(Real("y", causality=Fmi2Causality.input))
        self.register_variable(Real("u", causality=Fmi2Causality.output))
        self.register_variable(
            Real("Kp", causality=Fmi2Causality.parameter,
                 variability=Fmi2Variability.tunable)
        )

    def do_step(self, current_time: float, step_size: float) -> bool:
        self.u = self.Kp * (self.r - self.y)
        return True
