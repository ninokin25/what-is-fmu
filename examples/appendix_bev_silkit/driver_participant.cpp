// BEV サンプル用ドライバ Participant の骨格（抜粋）
//
// 役割: トルク要求シナリオを TorqueRequest Topic に publish し、
//       VehicleSpeed / BatterySoc / TripDistance を subscribe して表示する。
//       SIL Kit では「制御ソフト（ネイティブ Participant）」の最小形にあたる。
//
// これは骨格の抜粋であり、そのままではビルドできません。
// SIL Kit の C++ API（SilKit::）の使い方の型を示すためのものです。
// シリアライズは double をそのままバイト列として送る前提の簡略版です。
// 実務では PubSub の DataSpec / メディアタイプをプロジェクトで統一してください。

#include <chrono>
#include <cstring>
#include <iostream>

#include "silkit/SilKit.hpp"
#include "silkit/config/all.hpp"
#include "silkit/services/pubsub/all.hpp"
#include "silkit/services/orchestration/all.hpp"

using namespace std::chrono_literals;

// run_fmpy.py と同じトルクシナリオ [Nm]
double TorqueProfile(std::chrono::nanoseconds now)
{
    const double t = std::chrono::duration<double>(now).count();
    if (t < 8.0)  return 250.0;
    if (t < 18.0) return 15.0;
    if (t < 23.0) return -120.0;
    return 0.0;
}

int main()
{
    auto participantConfig =
        SilKit::Config::ParticipantConfigurationFromString("");
    auto participant = SilKit::CreateParticipant(
        participantConfig, "Driver", "silkit://localhost:8500");

    SilKit::Services::PubSub::DataSpec spec{};
    auto torquePub = participant->CreateDataPublisher("TorqueRequest", spec);
    // 出力の購読（受信したら最新値を表示する）
    participant->CreateDataSubscriber(
        "VehicleSpeed", spec,
        [](auto* /*subscriber*/, const SilKit::Services::PubSub::DataMessageEvent& event) {
            double v;
            std::memcpy(&v, event.data.data(), sizeof(double));
            std::cout << "VehicleSpeed: " << v * 3.6 << " km/h" << std::endl;
        });
    // BatterySoc / TripDistance も同様に CreateDataSubscriber する（省略）

    auto lifecycleService = participant->CreateLifecycleService(
        SilKit::Services::Orchestration::OperationMode::O_MFsim);
    auto timeSyncService = participant->CreateTimeSyncService();

    // 仮想時刻のステップごとに呼ばれる（周期は FMU Importer の StepSize と揃える）
    timeSyncService->SetSimulationStepHandler(
        [torquePub](std::chrono::nanoseconds now, std::chrono::nanoseconds /*duration*/) {
            const double tq = TorqueProfile(now);
            std::vector<uint8_t> bytes(sizeof(double));
            std::memcpy(bytes.data(), &tq, sizeof(double));
            torquePub->Publish(bytes);
        },
        10ms);

    lifecycleService->SetCommunicationReadyHandler(
        [timeSyncService]() { timeSyncService->CompleteCommunicationReady(); });
    auto workflow = lifecycleService->StartLifecycle();
    workflow.wait();
    return 0;
}
