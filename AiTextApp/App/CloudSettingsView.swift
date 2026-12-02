import SwiftUI

struct CloudSettingsView: View {
    @ObservedObject var store: ThoughtStore
    @ObservedObject var connection: CloudConnection
    @Environment(\.appTheme) private var theme
    @Environment(\.dynamicTypeSize) private var typeSize
    @State private var summary: CloudOperationalSummary?
    @State private var summaryError: String?
    @State private var loadingSummary = false
    @State private var loadingCosts = false
    @State private var costsError: String?
    @State private var refreshedCosts: CloudOperationalSummary.Costs?
    @State private var connectionExpanded = false

    private var columns: [GridItem] {
        Array(repeating: GridItem(.flexible(), alignment: .top), count: typeSize.isAccessibilitySize ? 1 : 2)
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                if connection.signedIn {
                    if let summary { activityPanel(summary) }
                    if let news = summary?.news { newsPanel(news) }
                    if let costs = refreshedCosts ?? summary?.costs { costPanel(costs) }
                    summaryRefresh
                    syncPanel
                    managementPanel
                    connectionPanel
                } else {
                    connectionPanel
                }
            }
            .padding(.horizontal, 20).padding(.top, 8).padding(.bottom, 30)
        }
        .background(theme.colors.background.ignoresSafeArea())
        .task { connectionExpanded = !connection.signedIn; await loadSummary() }
        .onChange(of: connection.signedIn) { signedIn in
            summary = nil
            refreshedCosts = nil
            costsError = nil
            summaryError = nil
            connectionExpanded = !signedIn
            if signedIn { Task { await loadSummary() } }
        }
        .navigationTitle("AWSクラウドと同期")
        .navigationBarTitleDisplayMode(.inline)
    }

    private func activityPanel(_ value: CloudOperationalSummary) -> some View {
        WorkspacePanel {
            ViewThatFits(in: .horizontal) {
                HStack { Label("自動投稿", systemImage: "clock.arrow.circlepath").font(.headline); Spacer(); activityStatus(value) }
                VStack(alignment: .leading, spacing: 10) { Label("自動投稿", systemImage: "clock.arrow.circlepath").font(.headline); activityStatus(value) }
            }
            Text("\(value.date)・日本時間").font(.footnote).foregroundStyle(.secondary)
            LazyVGrid(columns: columns, alignment: .leading, spacing: 10) {
                WorkspaceMetric(title: "今日の保存投稿", value: "\(value.posted)件", symbol: "text.bubble")
                WorkspaceMetric(title: "今日の生成試行", value: "\(value.attempts)回", symbol: "waveform.path")
                WorkspaceMetric(title: "担当AI", value: "\(value.activePersonaCount)人", symbol: "person.2")
                WorkspaceMetric(title: "AWSの資料", value: "\(value.documentCount)件", symbol: "doc.on.doc")
            }
            VStack(alignment: .leading, spacing: 8) {
                HStack {
                    Text("すべてのAI合計の試行上限")
                    Spacer()
                    Text("\(value.attempts) / \(value.dailyLimit)").monospacedDigit()
                }
                .font(.footnote).foregroundStyle(.secondary)
                ProgressView(value: Double(min(value.attempts, value.dailyLimit)), total: Double(max(1, value.dailyLimit)))
                    .accessibilityLabel("今日の生成試行")
                    .accessibilityValue("\(value.attempts)回、上限\(value.dailyLimit)回")
                Text("失敗・見送りも試行数に含まれます。")
                    .font(.footnote).foregroundStyle(.secondary)
            }
            if let job = value.lastJob {
                Label("直近の実行：" + job.title, systemImage: job.state == "failed" ? "exclamationmark.triangle" : "clock.arrow.circlepath")
                    .font(.subheadline)
                    .foregroundStyle(job.state == "failed" ? Color.red : Color.secondary)
            }
            Divider()
            DisclosureGroup("モデルと実行履歴") {
                VStack(alignment: .leading, spacing: 14) {
                    LabeledContent("モデル", value: value.model.isEmpty ? "未設定" : value.model)
                    LabeledContent("APIキー", value: value.keyConfigured ? "登録済み" : "未登録")
                    LabeledContent("登録AI", value: "\(value.personaCount)人")
                    LabeledContent("最新の保存投稿", value: CloudOperationalSummary.dateLabel(value.lastPostAt))
                    LabeledContent("資料の最終反映", value: CloudOperationalSummary.dateLabel(value.lastDocumentUpdatedAt))
                    if let job = value.lastJob {
                        LabeledContent("直近の実行", value: job.title)
                        LabeledContent("実行日時", value: CloudOperationalSummary.dateLabel(job.finishedAt ?? job.createdAt))
                        if let code = job.errorCode { Text("実行エラー: " + code).foregroundStyle(.red) }
                    } else { Text("自動実行の記録はまだありません。") }
                    Text("APIキーの登録は接続成功の保証ではありません。資料の最終反映は、Macの現在の稼働を示すものではありません。")
                        .font(.footnote).foregroundStyle(.secondary)
                }.font(.subheadline).padding(.top, 12)
            }
        }
    }

    private func activityStatus(_ value: CloudOperationalSummary) -> some View {
        WorkspaceStatus(title: value.enabled ? "稼働中" : "停止中", symbol: value.enabled ? "play.circle.fill" : "pause.circle")
    }

    private func newsPanel(_ news: CloudOperationalSummary.News) -> some View {
        WorkspacePanel {
            Text("公式ニュース").font(.headline)
            WorkspaceStatus(title: news.title, symbol: news.enabled ? "newspaper" : "pause.circle")
            Text(news.source).font(.title3.weight(.semibold)).fixedSize(horizontal: false, vertical: true)
            ViewThatFits(in: .horizontal) {
                HStack(spacing: 16) { newsMetrics(news) }
                VStack(alignment: .leading, spacing: 8) { newsMetrics(news) }
            }
            Text("最終確認 \(CloudOperationalSummary.dateLabel(news.lastCheckedAt))")
                .font(.footnote).foregroundStyle(.secondary)
        }
    }

    @ViewBuilder private func newsMetrics(_ news: CloudOperationalSummary.News) -> some View {
        Label("\(news.itemCount)件取得", systemImage: "doc.text")
        Label("\(news.intervalHours)時間ごと", systemImage: "clock")
    }

    private func costAmountLabel(_ amount: String) -> String {
        let number = Double(amount) ?? 0
        return String(format: "$%.4f", abs(number) < 0.00005 ? 0 : number)
    }

    private func costPanel(_ costs: CloudOperationalSummary.Costs) -> some View {
        WorkspacePanel {
            Text("AWSの費用").font(.headline)
            Text(costs.amountLabel).font(.title2.weight(.semibold))
            Text("\(costs.month ?? "当月")・AWSアカウント全体（他用途を含む）\n外部AI APIの料金は含みません。")
                .font(.subheadline).foregroundStyle(.secondary)
            Button(loadingCosts ? "費用を取得中" : "必要なときに費用を取得") {
                Task { await refreshCosts() }
            }.buttonStyle(.bordered).disabled(loadingCosts || !connection.signedIn)
            if let costsError { Text(costsError).font(.footnote).foregroundStyle(.red) }
            if costs.state != "ok" && costs.state != "notFetched" {
                Text("Cost Explorerの有効化・請求閲覧権限を確認してください。前回の内訳は最新値ではありません。")
                    .font(.footnote).foregroundStyle(.secondary)
            }
            DisclosureGroup("サービス別の内訳") {
                VStack(alignment: .leading, spacing: 10) {
                    ForEach(costs.services ?? [], id: \.name) { service in
                        LabeledContent(service.name, value: costAmountLabel(service.amount))
                    }
                }.font(.caption).padding(.top, 10)
            }
            Text("取得：\(CloudOperationalSummary.dateLabel(costs.checkedAt))\n請求確定額ではありません。反映には24時間以上かかる場合があります。画面表示・稼働状況の更新では保存済みの情報だけを表示します。費用取得ボタンを押したときだけ照会し、成功から24時間以内は再利用します。照会は1リクエスト$0.01です。")
                .font(.footnote).foregroundStyle(.secondary)
        }
    }

    @MainActor private func refreshCosts() async {
        guard connection.signedIn, !loadingCosts else { return }
        loadingCosts = true
        costsError = nil
        defer { loadingCosts = false }
        do {
            let value: CloudOperationalSummary.Costs = try await connection.request("/v1/app/costs/refresh", method: "PUT", data: Data("{}".utf8))
            guard connection.signedIn else { return }
            refreshedCosts = value
        } catch {
            if connection.signedIn { costsError = "費用を取得できませんでした。保存済みの取得日時を確認してください。" }
        }
    }

    private var summaryRefresh: some View {
        VStack(alignment: .leading, spacing: 10) {
            if loadingSummary { ProgressView("稼働状況を取得中") }
            if let summaryError { Text(summaryError).font(.footnote).foregroundStyle(.red) }
            HStack(alignment: .top, spacing: 12) {
                if let summary {
                    Text("取得時点の情報です\n\(CloudOperationalSummary.dateLabel(summary.checkedAt))")
                        .font(.footnote).foregroundStyle(.secondary)
                }
                Spacer(minLength: 0)
                Button { Task { await loadSummary() } } label: { Label("更新", systemImage: "arrow.clockwise") }
                    .buttonStyle(.bordered).disabled(loadingSummary)
                    .accessibilityLabel("稼働状況を更新")
            }
        }
    }

    private var syncPanel: some View {
        WorkspacePanel {
            Text("iPhoneへ同期").font(.headline)
            Text("クラウドの投稿とAIを、この端末に取り込みます。")
                .font(.subheadline).foregroundStyle(.secondary)
            Button("今すぐ同期") {
                Task {
                    await store.syncCloud()
                    await loadSummary()
                }
            }
            .buttonStyle(.borderedProminent)
            .disabled(!connection.signedIn || store.isSyncingCloud)
            .accessibilityIdentifier("cloudSyncNowButton")
            if store.isSyncingCloud { ProgressView("同期中") }
            if !store.cloudSyncMessage.isEmpty { Text(store.cloudSyncMessage).font(.footnote) }
            Text(store.lastCloudSync == .distantPast ? "この起動では未同期" : "最終同期 " + store.lastCloudSync.formatted(.dateTime.month().day().hour().minute().locale(Locale(identifier: "ja_JP"))))
                .font(.footnote).foregroundStyle(.secondary)
            if store.cloudPostingMode {
                Label("端末の自動投稿は停止・クラウドへ切替済み", systemImage: "checkmark.shield")
                    .font(.footnote).foregroundStyle(.secondary)
            }
        }
    }

    private var managementPanel: some View {
        WorkspacePanel {
            NavigationLink { CloudPersonaParametersView(connection: connection) } label: {
                WorkspaceLinkLabel(title: "AIの設定", detail: "AWSの人物像・関心・役割を確認", symbol: "person.2")
            }.buttonStyle(.plain)
            Divider()
            Link(destination: URL(string: "https://d21p2t01zzan3k.cloudfront.net/index.html")!) {
                WorkspaceLinkLabel(title: "管理ページを開く", detail: "自動投稿の停止・モデル・資料を管理", symbol: "arrow.up.right.square")
            }.buttonStyle(.plain)
        }
    }

    private var connectionPanel: some View {
        WorkspacePanel {
            DisclosureGroup("接続と引き継ぎ", isExpanded: $connectionExpanded) {
                VStack(alignment: .leading, spacing: 14) {
                    LabeledContent("ログイン", value: connection.signedIn ? "接続済み" : "未接続")
                    if connection.signedIn {
                        Button("ログアウト") { Task { await connection.signOut() } }
                            .disabled(store.isSyncingCloud || connection.busy)
                    } else {
                        Button("クラウドへログイン") { Task { await connection.signIn() } }
                            .disabled(connection.busy).buttonStyle(.borderedProminent)
                    }
                    if let message = connection.message { Text(message).font(.footnote) }
                    Text("ログインは再認証から最大365日維持し、通信時に自動更新します。AIの設定はAWSから取得します。端末から設定を上書きしません。")
                        .font(.footnote).foregroundStyle(.secondary)
                    Text("資料の無人同期はMacの起動中に15分ごとに確認します。本文・キーの管理は管理ページで行います。")
                        .font(.footnote).foregroundStyle(.secondary)
                }.padding(.top, 12)
            }
        }
    }

    @MainActor private func loadSummary() async {
        guard connection.signedIn, !loadingSummary else { return }
        loadingSummary = true
        defer { loadingSummary = false }
        do {
            let result: CloudOperationalSummary = try await connection.request("/v1/app/summary")
            guard connection.signedIn, !Task.isCancelled else { return }
            summary = result
            summaryError = nil
        } catch {
            guard connection.signedIn, !Task.isCancelled else { return }
            summaryError = "最新情報を取得できませんでした。取得日時を確認してください。" + error.localizedDescription
        }
    }
}

struct CloudPersonaParametersView: View {
    @ObservedObject var connection: CloudConnection
    @State private var personas: [CloudPersona] = []
    @State private var selectedGenre = ""
    @State private var loading = false
    @State private var message: String?
    @State private var readID = UUID()

    var body: some View {
        List {
            Section {
                Text("AWSが管理する最新の設定です。変更は管理コンソールで行います。フォローが0人のAIは自動生成を休止します。")
                    .font(.footnote)
                if loading { ProgressView("設定を取得中") }
                if let message { Text(message).foregroundStyle(.red) }
                Button("設定を更新") { Task { await load() } }.disabled(loading || !connection.signedIn)
                if !loading, message == nil, personas.isEmpty { Text("登録済みのAIはありません。") }
            }
            Section {
                Picker("ジャンル", selection: $selectedGenre) {
                    Text("すべて表示").tag("")
                    ForEach(Array(Set(personas.flatMap { personaGenreTags($0.name + " " + $0.topics) })).sorted(), id: \.self) { Text($0).tag($0) }
                }
            }
            ForEach(personas.filter { selectedGenre.isEmpty || personaGenreTags($0.name + " " + $0.topics).contains(selectedGenre) }, id: \.id) { persona in
                DisclosureGroup(persona.name) {
                    CloudPersonaFollowButton(connection: connection, personaID: persona.id)
                    LabeledContent("自動投稿の担当設定", value: persona.enabled ? "担当する" : "担当しない")
                    LabeledContent("アカウントの役割", value: persona.roleLabel)
                    if persona.newsEntities?.contains("mrs-green-apple") == true {
                        LabeledContent("追うニュース", value: "Mrs. GREEN APPLE")
                    }
                    NavigationLink("参照資料・専門分野の外部検索") { CloudPersonaSourcesView(cloud: connection, personaID: persona.id) }
                    LabeledContent("設定の版", value: String(persona.revision))
                    Text("関心・資料の検索語").font(.headline)
                    Text(persona.topics.isEmpty ? "未設定" : persona.topics).textSelection(.enabled)
                    Text("人物像・口調・パラメータ").font(.headline)
                    Text(persona.instructions).textSelection(.enabled)
                }
            }
        }
        .navigationTitle("AWSのAI設定")
        .task { await load() }
        .onChange(of: connection.signedIn) { signedIn in
            readID = UUID(); loading = false; personas = []
            message = signedIn ? nil : "ログインしてください。"
            if signedIn { Task { await load() } }
        }
    }

    @MainActor
    private func load() async {
        guard connection.signedIn else { message = "ログインしてください。"; return }
        guard !loading else { return }
        let requestID = UUID(); readID = requestID
        loading = true
        message = nil
        defer { if readID == requestID { loading = false } }
        do {
            let result: CloudPersonaList = try await connection.request("/v1/app/personas")
            guard readID == requestID, connection.signedIn, !Task.isCancelled else { return }
            personas = result.items.sorted { $0.name.localizedStandardCompare($1.name) == .orderedAscending }
            message = nil
        } catch {
            guard readID == requestID, connection.signedIn, !Task.isCancelled else { return }
            message = "設定を取得できませんでした。" + error.localizedDescription
        }
    }
}

/// サーバーの資料設定は閲覧専用。
struct CloudPersonaSourcesView: View {
    @ObservedObject var cloud: CloudConnection
    let personaID: UUID
    @State private var persona: CloudPersona?
    @State private var message: String?
    @State private var loading = false
    @State private var readID = UUID()
    var body: some View {
        Form {
            if let persona {
                Section("外部情報") {
                    LabeledContent("取得", value: persona.externalSearchEnabled == true ? "オン" : "オフ")
                    LabeledContent("取得方法", value: persona.externalSearchMode == "youtube" ? "YouTubeの新着動画" : "Web検索")
                    if persona.externalSearchMode != "youtube" {
                        LabeledContent("検索テーマ", value: persona.externalSearchTopics ?? "未設定")
                        LabeledContent("検索先", value: (persona.externalSearchDomains ?? []).isEmpty ? "Web全体" : (persona.externalSearchDomains ?? []).joined(separator: "、"))
                    }
                }
                if persona.externalSearchMode == "youtube" {
                    Section("動画の選別条件") {
                        if let youtube = persona.youtubeSettings {
                            LabeledContent("公開から", value: "\(youtube.maxAgeHours)時間以内")
                            LabeledContent("最低再生数", value: "\(youtube.minViews.formatted())回")
                            LabeledContent("タイトルに含む語", value: youtube.includeTerms.isEmpty ? "指定なし" : youtube.includeTerms.joined(separator: "、"))
                            LabeledContent("除外する語", value: youtube.excludeTerms.isEmpty ? "指定なし" : youtube.excludeTerms.joined(separator: "、"))
                            DisclosureGroup("対象チャンネル（\(youtube.channelIds.count)件）") {
                                ForEach(youtube.channelIds, id: \.self) { channel in
                                    Text(channel).font(.caption.monospaced()).textSelection(.enabled)
                                }
                            }
                        } else {
                            Text("動画の選別条件は未設定です。")
                        }
                        Text("確認済みチャンネルの新着から、再生数と公開後の経過時間で選びます。原題と動画リンクを紹介し、条件に合わなければ投稿しません。YouTube全体の急上昇ランキングではありません。")
                            .font(.footnote).foregroundStyle(.secondary)
                    }
                }
                Section("参照資料") {
                    LabeledContent("許可された資料", value: "\((persona.documentIds ?? []).count)件")
                }
            }
            if loading {
                ProgressView("設定を確認しています…")
            } else if let message {
                Text(message).foregroundStyle(.secondary)
                Button("再試行") { Task { await load() } }
            }
            Text("参照資料・外部情報の設定は管理コンソールで変更できます。")
                .font(.footnote).foregroundStyle(.secondary)
        }
        .navigationTitle("資料・外部情報")
        .task(id: personaID) { readID = UUID(); loading = false; persona = nil; await load() }
        .onChange(of: cloud.signedIn) { signedIn in
            readID = UUID(); loading = false; persona = nil
            message = signedIn ? nil : "ログインしてください。"
            if signedIn { Task { await load() } }
        }
    }

    @MainActor private func load() async {
        guard cloud.signedIn else { message = "ログインしてください。"; return }
        guard !loading else { return }
        let requestID = UUID(); readID = requestID
        loading = true
        message = nil
        defer { if readID == requestID { loading = false } }
        do {
            let value: CloudPersona = try await cloud.request("/v1/app/personas/" + personaID.uuidString.lowercased())
            guard readID == requestID, cloud.signedIn, !Task.isCancelled else { return }
            guard value.id == personaID else { throw CloudConnectionError.invalid }
            persona = value
        } catch {
            guard readID == requestID, cloud.signedIn, !Task.isCancelled else { return }
            message = error.localizedDescription
        }
    }
}

struct CloudPersonaFollowButton: View {
    @ObservedObject var connection: CloudConnection
    let personaID: UUID
    var compact = false
    var personaName = "AI"
    @State private var busy = false
    @State private var message: String?
    @State private var followRequestID = UUID()
    private var following: Bool? { connection.personaFollows[personaID] }
    private var path: String { "/v1/app/personas/" + personaID.uuidString.lowercased() + "/follow" }
    private var statusTitle: String {
        switch following {
        case true?: return "フォロー中"
        case false?: return "未フォロー"
        case nil: return busy ? "確認中" : "未確認"
        }
    }
    var body: some View {
        VStack(alignment: .leading, spacing: compact ? 4 : 8) {
            Button {
                Task { await update(toggle: true) }
            } label: {
                HStack(spacing: 5) {
                    if busy { ProgressView().controlSize(.small) }
                    Label(compact ? (following == true ? "フォロー中" : "フォロー") : (following == true ? "フォローを外す" : "フォローする"),
                          systemImage: following == true ? "checkmark" : "plus")
                }
                .frame(minHeight: 44)
            }
            .buttonStyle(.bordered)
            .buttonBorderShape(.capsule)
            .tint(following == true ? Color.secondary : Color.accentColor)
            .disabled(busy || following == nil || !connection.signedIn)
            .accessibilityLabel(personaName + (following == true ? "のフォローを解除" : "をフォロー"))
            .accessibilityIdentifier("personaFollowButton-" + personaID.uuidString.lowercased())
            if !compact {
                Text(following == true ? "フォロー中。担当設定が有効なら自動生成の対象です。" : following == false ? "フォローが0人の間は、自動投稿・ブログ・画像の生成を休止します。" : "フォロー状態を確認してください。")
                    .font(.footnote).foregroundStyle(.secondary)
            }
            if let message {
                Text(message).font(.caption).foregroundStyle(.red)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if !busy, message != nil || following == nil {
                Button(compact ? "再取得" : "フォロー状態を再取得") { Task { await update(toggle: false) } }
                    .buttonStyle(.borderless)
                    .frame(minHeight: 44)
            }
        }
        .task { await update(toggle: false) }
        .onChange(of: connection.signedIn) { _ in
            followRequestID = UUID(); busy = false; message = nil
            Task { await update(toggle: false) }
        }
    }
    @MainActor private func update(toggle: Bool) async {
        guard !busy else { return }
        guard connection.signedIn else { message = "クラウドへログインしてください。"; return }
        if toggle, following == nil { return }
        let requestID = UUID(); followRequestID = requestID
        let followVersion = connection.personaFollowVersion(for: personaID, changing: toggle)
        busy = true
        defer {
            // 送信済み結果が取消・通信断で不明になった場合も、再取得まで未確認にする。
            if toggle { connection.invalidatePersonaFollow(for: personaID, version: followVersion) }
            if followRequestID == requestID { busy = false }
        }
        do {
            let data = toggle ? try JSONEncoder().encode(CloudFollowState(following: !(following ?? false))) : nil
            let state: CloudFollowState = try await connection.request(path, method: toggle ? "PUT" : "GET", data: data)
            guard connection.signedIn, followRequestID == requestID, !Task.isCancelled else { return }
            connection.recordPersonaFollow(state.following, for: personaID, version: followVersion, changing: toggle)
            message = nil
        } catch {
            guard connection.signedIn, followRequestID == requestID, !Task.isCancelled else { return }
            message = toggle ? "変更結果を確認できませんでした。再取得して状態を確認してください。" : "状態を取得できませんでした。再取得してください。"
        }
    }
}
