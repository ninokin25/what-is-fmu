# 付録サンプル：簡易 BEV プラントを SIL Kit FMU Importer で動かす

付録「1つのECUソフトを複数プラットフォームで評価する設計」第7節のサンプル一式です。
手順と結果の見方は付録本文を参照してください。

**検証済み**：SIL Kit 5.0.8 ＋ FMU Importer 1.8.1（.NET 10）の実機環境で仮想時間 30 秒を走らせ、FMPy の期待値とほぼ一致することを確認済み（2026-11-30）。詳細は付録本文の「SIL Kit 実機での検証結果」を参照。

## ファイル

| ファイル | 内容 |
|---|---|
| `bev_plant.py` | BEV プラント FMU のモデル定義（PythonFMU、FMI 2.0 CS） |
| `build.py` | FMU のビルド（`fmu/BevPlant.fmu` を生成） |
| `run_fmpy.py` | FMU 単体の事前検証（FMPy マスタ、期待値の実測用） |
| `bev_importer.yaml` | SIL Kit FMU Importer の設定（Topic 対応付け、StepSize、パラメータ） |
| `Config.silkit.yaml` | SIL Kit 側の設定（Logging） |
| `driver_participant.cpp` | Driver Participant の骨格（抜粋、そのままではビルド不可） |

## 手順の要約

```bash
# 1. FMU をビルドして単体検証（期待値と一致すること）
uv run --with pythonfmu python examples/appendix_bev_silkit/build.py
uv run --with fmpy python examples/appendix_bev_silkit/run_fmpy.py

# 2. SIL Kit 側（Registry → Importer → Driver → System Controller の順）
./sil-kit-registry --listen-uri 'silkit://0.0.0.0:8500'
./FmuImporter -f ./fmu/BevPlant.fmu -c ./bev_importer.yaml -s ./Config.silkit.yaml -p BevPlant
# Driver Participant を起動（別途ビルドしたもの）
./sil-kit-system-controller "BevPlant" "Driver"
```

生成された `fmu/` ディレクトリは .gitignore 対象で、リポジトリには含まれません。
