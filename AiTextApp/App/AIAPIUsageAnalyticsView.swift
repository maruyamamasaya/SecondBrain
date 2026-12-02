import SwiftUI

struct AIAPIUsageAnalyticsView: View {
    @ObservedObject var store: ThoughtStore
    @State private var period: AIAPIUsagePeriod = .thirtyDays

    var body: some View {
        Form {
            Picker("期間", selection: $period) {
                ForEach(AIAPIUsagePeriod.allCases, id: \.rawValue) { Text($0.displayName).tag($0) }
            }
            .pickerStyle(.segmented)

            if let value = store.aiUsageAnalytics, value.period == period {
                Section("概要") {
                    LabeledContent("今日のAPI呼び出し", value: value.todayCallCount.formatted())
                    LabeledContent("今週のAPI呼び出し", value: value.sevenDayCallCount.formatted())
                    LabeledContent("今月のAPI呼び出し", value: value.monthCallCount.formatted())
                    LabeledContent("API呼び出し", value: value.callCount.formatted())
                    LabeledContent("成功率", value: value.successRate.formatted(.percent.precision(.fractionLength(1))))
                    if let input = value.inputTokens, let output = value.outputTokens, value.tokenizedCallCount == value.callCount {
                        LabeledContent("入力（実測）", value: "\(input.formatted()) トークン")
                        LabeledContent("出力（実測）", value: "\(output.formatted()) トークン")
                    } else {
                        LabeledContent("入力文字数", value: value.inputCharacters.formatted())
                        LabeledContent("出力文字数", value: value.outputCharacters.formatted())
                        if value.tokenizedCallCount > 0 { Text("Token実測値は一部のCallだけのため、合計には混在させていません。").font(.caption).foregroundStyle(.secondary) }
                    }
                    LabeledContent("平均応答時間", value: value.averageLatencyMilliseconds.map { String(format: "%.1f秒", Double($0) / 1_000) } ?? "利用不可")
                }
                Section("OpenAIの利用と概算料金") {
                    LabeledContent("呼び出し", value: "\(value.openAICallCount.formatted()) / \(value.callCount.formatted()) 回")
                    LabeledContent("全AI呼び出しに占める割合", value: value.openAICallShare?.formatted(.percent.precision(.fractionLength(1))) ?? "—")
                    if let estimate = value.openAIEstimatedUSD {
                        LabeledContent("概算料金", value: estimate.formatted(.currency(code: "USD").precision(.fractionLength(2...6))))
                        Text("算出対象はOpenAIの \(value.openAIPricedCallCount.formatted()) / \(value.openAICallCount.formatted()) 回です。実測トークンに通常単価を適用し、キャッシュ割引やAPIクレジット適用前の金額を表示します。")
                            .font(.footnote)
                            .foregroundStyle(.secondary)
                    } else {
                        Text("概算料金は、対応モデルの実測トークンが記録されると表示します。")
                            .font(.footnote)
                            .foregroundStyle(.secondary)
                    }
                    Link("OpenAIで実際の使用量を確認", destination: URL(string: "https://platform.openai.com/usage")!)
                    Link("クレジット残高を確認", destination: URL(string: "https://platform.openai.com/settings/organization/billing/overview")!)
                }
                countSection("機能別", values: value.byFeature)
                if !value.byPersona.isEmpty { countSection("AI別", values: value.byPersona) }
                countSection("プロバイダー／モデル別", values: value.byModel)
                Section("参照資料の利用") {
                    LabeledContent("使用", value: "\(value.externalBrainCallCount) / \(value.callCount) 回")
                    LabeledContent("使用率", value: value.externalBrainRate.formatted(.percent.precision(.fractionLength(1))))
                    LabeledContent("平均取得", value: value.averageRetrievedChunkCount.map { String(format: "%.1f 件", $0) } ?? "利用なし")
                }
                if !value.byError.isEmpty { countSection("エラー", values: value.byError) }
                if !value.daily.isEmpty {
                    Section("日別推移") {
                        ForEach(value.daily) { day in
                            VStack(alignment: .leading, spacing: 4) {
                                LabeledContent(day.day.formatted(date: .abbreviated, time: .omitted), value: "\(day.calls) calls")
                                Text("入力 \(day.inputCharacters.formatted())文字 / 出力 \(day.outputCharacters.formatted())文字").font(.caption).foregroundStyle(.secondary)
                            }
                        }
                    }
                }
            } else if store.isLoadingAIUsageAnalytics { ProgressView() }
            else {
                VStack(alignment: .leading, spacing: 8) {
                    Label("この期間の使用状況を表示できません。", systemImage: "waveform.path.ecg")
                        .foregroundStyle(.secondary)
                    Button("再取得") { store.loadAIUsageAnalytics(period: period) }
                }
            }
        }
        .navigationTitle("AI使用状況")
        .navigationBarTitleDisplayMode(.inline)
        .onAppear { store.loadAIUsageAnalytics(period: period) }
        .onChange(of: period) { store.loadAIUsageAnalytics(period: $0) }
        .alert("AI使用状況", isPresented: Binding(get: { store.aiUsageAnalyticsError != nil }, set: { if !$0 { store.aiUsageAnalyticsError = nil } })) { Button("OK") { store.aiUsageAnalyticsError = nil } } message: { Text(store.aiUsageAnalyticsError ?? "") }
    }

    @ViewBuilder private func countSection(_ title: String, values: [AIAPIUsageCount]) -> some View {
        Section(title) {
            ForEach(values) { item in
                VStack(alignment: .leading, spacing: 3) {
                    LabeledContent(item.name, value: "\(item.calls) 回")
                    if item.failures > 0 { Text("成功 \(item.successes) / 失敗 \(item.failures)").font(.caption).foregroundStyle(.secondary) }
                }
            }
        }
    }
}
