# 用語集

| 用語 | 意味 |
|---|---|
| FMI | Functional Mock-up Interface。モデルをツール間でやり取りするための標準規格 |
| FMU | Functional Mock-up Unit。FMI 規格に従ってパッケージ化されたモデル（.fmu ファイル） |
| modelDescription.xml | FMU に同梱される仕様書。変数一覧や FMI の型が記述される |
| Model Exchange（ME） | ソルバを呼び出し側が持つ FMI の型。FMU は微分方程式の右辺を提供する |
| Co-Simulation（CS） | FMU がソルバを内蔵する FMI の型。呼び出し側は一定間隔で入出力を交換する |
| マスタ（マスタアルゴリズム） | CS で複数の FMU のステップ進行と入出力の受け渡しを管理する側のプログラム |
| causality | 変数の役割（input / output / parameter / local / independent） |
| variability | 変数の値が変わる頻度（continuous / discrete / constant など） |
| valueReference | XML とバイナリの間で変数を識別するための ID |
| MILS | Model-in-the-Loop Simulation。モデル同士を組み合わせた検証 |
| SILS | Software-in-the-Loop Simulation。実ソフトウェアを PC 上で動かす検証 |
| HILS | Hardware-in-the-Loop Simulation。実機ハードウェアを組み込んだ検証 |
| プラントモデル | 制御対象（エンジン、モータ、車両など）を模擬するモデル |
| FMPy | Python から FMU を実行するためのオープンソースライブラリ |
| Reference FMUs | Modelica Association が公開する、FMI のリファレンス実装 FMU 群 |
