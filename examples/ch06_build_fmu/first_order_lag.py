"""一次遅れ系 (First-Order Lag) のモデル定義。

伝達関数: Y(s)/U(s) = 1 / (T s + 1)   状態方程式: dy/dt = (u - y) / T

PythonFMU を使って Co-Simulation 用 FMU (FMI 2.0) として書き出すための定義。
ビルドは build.py、実行と検証は run.py を参照。
"""

import math

from pythonfmu import Fmi2Causality, Fmi2Slave, Fmi2Variability, Real


class FirstOrderLag(Fmi2Slave):
    """入力 u に一次遅れで追従する出力 y を持つモデル。"""

    author = "what-is-fmu"
    description = "First-order lag system: dy/dt = (u - y) / T"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.u = 0.0  # 入力
        self.y = 0.0  # 出力 (状態)
        self.T = 0.5  # 時定数 [s] (パラメータ)
        self.register_variable(Real("u", causality=Fmi2Causality.input))
        self.register_variable(Real("y", causality=Fmi2Causality.output))
        self.register_variable(
            Real("T", causality=Fmi2Causality.parameter,
                 variability=Fmi2Variability.tunable)
        )

    def do_step(self, current_time: float, step_size: float) -> bool:
        # 入力 u がステップの間一定 (ゼロ次ホールド) とした厳密解で状態を更新する
        self.y = self.u + (self.y - self.u) * math.exp(-step_size / self.T)
        return True
