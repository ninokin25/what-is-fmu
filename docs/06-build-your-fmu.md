# 第6章: 自作FMUを作る

ここからは「使う側」から「作る側」へ。この章では PythonFMU を使って、一次遅れ系のモデルを FMU 化し、作った FMU を FMPy で実行して解析解と照合します。

## この章で学ぶこと

- モデルのコードと FMU の構造の対応（変数登録 = modelDescription.xml、do_step = 1ステップの計算）
- PythonFMU による FMU のビルド手順
- 作った FMU の検証方法（解析解との比較）
- PythonFMU の制約（FMI 2.0 / CS のみ、実行環境に Python が必要）と、C 言語で作る場合の入口

## 作るモデル: 一次遅れ系

モータやアクチュエータの応答の基本形である一次遅れ系を作ります。

- 状態方程式: dy/dt = (u − y) / T
- 入力 `u`、出力 `y`、パラメータ `T`（時定数 [s]、既定値 0.5）
- ステップ入力 u=1 に対する応答は y(t) = 1 − exp(−t/T) と解析的に分かるため、検証に使えます

モデルの定義は `examples/ch06_build_fmu/first_order_lag.py` です。骨格はこれだけです。

```python
class FirstOrderLag(Fmi2Slave):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.u = 0.0
        self.y = 0.0
        self.T = 0.5
        self.register_variable(Real("u", causality=Fmi2Causality.input))
        self.register_variable(Real("y", causality=Fmi2Causality.output))
        self.register_variable(Real("T", causality=Fmi2Causality.parameter,
                                    variability=Fmi2Variability.tunable))

    def do_step(self, current_time, step_size):
        self.y = self.u + (self.y - self.u) * math.exp(-step_size / self.T)
        return True
```

[第2章](02-anatomy-of-fmu.md)で読んだ FMU の構造と対応づけると:

- `register_variable` で登録した変数が、そのまま `modelDescription.xml` の `<ScalarVariable>` になる
- `do_step` が Co-Simulation の `fmi2DoStep` に対応し、「通信ステップ1つ分の計算」を担う
- ここでは入力がステップの間一定（ゼロ次ホールド）とした厳密解で状態を更新している。[第5章](05-parameters-and-io.md)で見たホールドの前提と、作る側の計算がつながる

## ビルドと実行

```bash
# ビルド + 実行 + 検証をまとめて
uv run --with pythonfmu python examples/ch06_build_fmu/run.py
```

`run.py` は FMU がなければ `build.py`（`FmuBuilder.build_FMU`）でビルドしてから、FMPy で実行します。実行結果:

```
rows=601
y(3s) = 0.9975 (analytic: 0.9975)
max |y - analytic| = 1.89e-15
```

解析解との差は計算機イプシロン（≒ 2e-16）の桁、つまり厳密解で更新しているので当然の結果です。**「作った FMU は、答えの分かる問題で先に検証する」**——この習慣が、後の章で自作モデルを組み合わせるときの土台になります。

生成された `FirstOrderLag.fmu` の中身も確認してみましょう（ZIP を展開するだけです）。

- `modelDescription.xml`: `fmiVersion="2.0"`、`<CoSimulation>` のみの対応
- `binaries/linux64/FirstOrderLag.so` と `win64` の DLL: FMI の入口関数を持つネイティブライブラリ
- `resources/first_order_lag.py`: モデルの Python コード本体

## PythonFMU の制約と、C で作る場合

PythonFMU は手軽ですが、制約も知っておく必要があります。

- **FMI 2.0 の Co-Simulation のみ**対応（このリポジトリの主軸である FMI 3.0 や ME は作れない）
- 生成 FMU の `modelDescription.xml` には `needsExecutionTool="true"` とあり、**実行環境に Python が必要**。納品先の環境を選ぶ
- 実行速度はネイティブ実装に劣る

実務で「配布できる FMU」を作る場合は、C 言語で FMI の C API を実装するのが標準です。入口としては:

- FMI 仕様書に同梱されるヘッダ (`fmi2Functions.h` / `fmi3Functions.h`) に対して、状態保持と `DoStep` 相当の関数を実装する
- 雛形としては FMU SDK（Modelon）のサンプルや、Reference FMUs の C ソースが参考になる
- 作業の骨格は PythonFMU と同じで、「変数の定義（XML）」「初期化」「ステップ計算」「値の get/set」を揃えることに変わりはない

このチュートリアルでは、まず PythonFMU で「FMU を作って回す」全体像を掴むことを優先し、C 実装は発展課題とします。

## 演習

1. 時定数 T を 0.1 と 2.0 に変えて実行し（`start_values` で渡す）、応答の違いと解析解との一致を確認してみましょう。T は tunable なので初期化時の指定で変更できます。
2. `do_step` の更新式を前進オイラー法 `y += step_size * (u - y) / T` に置き換え、通信ステップ 0.01 / 0.1 / 0.5 で解析解との最大誤差がどう変わるか比べてみましょう。

<details>
<summary>演習2のヒント</summary>

オイラー法では誤差がステップ幅に比例して大きくなり、ステップが時定数に対して大きすぎると不安定化します。厳密解の更新ではこの問題が起きません。「CS の FMU の中では、内蔵ソルバの選択と安定性が作る側の責任になる」ことが体感できれば十分です。

</details>

---
次へ: [第7章: 複数FMUの連成](07-two-fmu-cosim.md)
