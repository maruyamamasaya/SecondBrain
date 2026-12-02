import SwiftUI
import AppKit
import ThoughtCore

@main
struct PersonaStudioApp: App {
    var body: some Scene {
        DocumentGroup(newDocument: PersonaDocument()) { file in
            PersonaWorkspace(document: file.$document)
                .frame(minWidth: 880, minHeight: 680)
        }
    }
}

struct PersonaWorkspace: View {
    @Binding var document: PersonaDocument
    @State private var selection: UUID?
    @State private var query = ""

    var body: some View {
        NavigationSplitView {
            List(selection: $selection) {
                ForEach(document.personas.filter {
                    query.isEmpty || $0.persona.displayName.localizedCaseInsensitiveContains(query)
                        || $0.persona.handle.localizedCaseInsensitiveContains(query)
                }) { draft in
                    HStack(spacing: 10) {
                        PersonaPortrait(data: draft.persona.iconData, size: 40)
                        VStack(alignment: .leading, spacing: 3) {
                            Text(draft.persona.displayName).font(.headline)
                            Text("@\(draft.persona.handle)").font(.caption).foregroundStyle(.secondary)
                        }
                        Spacer()
                        if draft.persona.deletedAt != nil {
                            Image(systemName: "pause.circle").accessibilityLabel("無効")
                        }
                    }
                    .padding(.vertical, 4)
                    .tag(draft.id)
                }
            }
            .searchable(text: $query, prompt: "名前・@IDで検索")
            .navigationTitle("AI")
            .toolbar {
                Button {
                    let draft = PersonaDraft.new()
                    document.personas.append(draft)
                    query = ""
                    selection = draft.id
                } label: {
                    Label("AIを追加", systemImage: "plus")
                }
            }
        } detail: {
            if let index = document.personas.firstIndex(where: { $0.id == selection }) {
                PersonaEditor(draft: $document.personas[index])
                    .id(document.personas[index].id)
            } else {
                VStack(spacing: 12) {
                    Image(systemName: "person.crop.rectangle.stack").font(.system(size: 42))
                    Text("AIを選んでください").font(.title2)
                    Text("「ファイル → 開く」で既存のJSONを編集できます。")
                        .foregroundStyle(.secondary)
                }
            }
        }
        .toolbar {
            ToolbarItemGroup(placement: .primaryAction) {
                Button {
                    NSDocumentController.shared.openDocument(nil)
                } label: {
                    Label("JSONを開く", systemImage: "folder")
                }
                Button {
                    NSApp.sendAction(#selector(NSDocument.save(_:)), to: nil, from: nil)
                } label: {
                    Label("JSONを保存", systemImage: "square.and.arrow.down")
                }
            }
        }
        .onAppear { selection = document.personas.first?.id }
    }
}

struct PersonaPortrait: View {
    let data: Data?
    let size: CGFloat

    var body: some View {
        Group {
            if let data, let image = NSImage(data: data) {
                Image(nsImage: image).resizable().scaledToFill()
            } else {
                Image(systemName: "person.fill")
                    .resizable().scaledToFit().padding(size * 0.22)
                    .foregroundStyle(.secondary).background(Color.secondary.opacity(0.1))
            }
        }
        .frame(width: size, height: size)
        .clipShape(Circle())
    }
}

struct PersonaEditor: View {
    @Binding var draft: PersonaDraft
    @State private var error: String?

    var body: some View {
        Form {
            Section("プロフィール") {
                HStack(spacing: 18) {
                    PersonaPortrait(data: draft.persona.iconData, size: 100)
                    VStack(alignment: .leading) {
                        Button("アイコンを選ぶ…", action: chooseIcon)
                        if draft.persona.iconData != nil {
                            Button("アイコンを外す") {
                                draft.persona.iconData = nil
                                draft.persona.iconMIMEType = nil
                            }
                        }
                    }
                }
                TextField("表示名", text: $draft.persona.displayName)
                TextField("@ID", text: $draft.persona.handle)
                Text("半角英小文字・数字・_で3〜30文字。iPhoneの同じUUIDのAIを更新できます。")
                    .font(.caption).foregroundStyle(.secondary)
                Toggle("有効", isOn: Binding(
                    get: { draft.persona.deletedAt == nil },
                    set: { draft.persona.deletedAt = $0 ? nil : Date() }
                ))
            }
            Section("役割と指示") {
                TextField("役割", text: $draft.configuration.role, axis: .vertical)
                TextEditor(text: $draft.configuration.instructions)
                    .font(.body).frame(minHeight: 150)
                    .accessibilityLabel("生成時の指示")
            }
            Section("キャラクターの詳細") {
                ForEach(draft.configuration.characterParameters?.indices.map { $0 } ?? [], id: \.self) { index in
                    HStack(alignment: .top) {
                        TextField("項目名", text: parameterBinding(index, name: true)).frame(width: 125)
                        TextField("内容", text: parameterBinding(index, name: false), axis: .vertical)
                        Button {
                            draft.configuration.characterParameters?.remove(at: index)
                        } label: {
                            Image(systemName: "minus.circle")
                        }
                        .accessibilityLabel("詳細項目を削除")
                    }
                }
                Button("詳細項目を追加") {
                    if draft.configuration.characterParameters == nil {
                        draft.configuration.characterParameters = []
                    }
                    draft.configuration.characterParameters?.append(.init(name: "", value: ""))
                }
                .disabled((draft.configuration.characterParameters?.count ?? 0) >= 16)
            }
            Section("資料の参照") {
                Toggle("iCloud資料を参照", isOn: $draft.brain.enabled)
                Stepper("参照する抜粋は最大\(draft.brain.maxRetrievedChunks)件",
                        value: $draft.brain.maxRetrievedChunks, in: 1...5)
                Text("資料フォルダのアクセス許可はiPhone側で選択します。")
                    .font(.caption).foregroundStyle(.secondary)
            }
            Section("ニュースの関心分野") {
                TextField("関心分野", text: $draft.newsTopics, axis: .vertical)
                Picker("話題の選び方", selection: Binding(
                    get: { draft.topicMode ?? .newTopic },
                    set: { draft.topicMode = $0 }
                )) {
                    ForEach(AutomaticPostTopicMode.allCases, id: \.self) { mode in
                        Text(mode.title).tag(mode)
                    }
                }
                Text("自動投稿の全体スイッチはiPhone側で設定します。")
                    .font(.caption).foregroundStyle(.secondary)
            }
        }
        .formStyle(.grouped)
        .navigationTitle(draft.persona.displayName)
        .alert("アイコンを読み込めませんでした", isPresented: Binding(
            get: { error != nil }, set: { if !$0 { error = nil } }
        )) {
            Button("OK") { error = nil }
        } message: {
            Text(error ?? "")
        }
    }

    private func parameterBinding(_ index: Int, name: Bool) -> Binding<String> {
        Binding {
            guard let values = draft.configuration.characterParameters, values.indices.contains(index) else { return "" }
            return name ? values[index].name : values[index].value
        } set: { value in
            guard var values = draft.configuration.characterParameters, values.indices.contains(index) else { return }
            if name { values[index].name = value } else { values[index].value = value }
            draft.configuration.characterParameters = values
        }
    }

    private func chooseIcon() {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [.image]
        panel.allowsMultipleSelection = false
        guard panel.runModal() == .OK, let url = panel.url else { return }
        do {
            let data = try Data(contentsOf: url)
            guard let source = NSImage(data: data), source.size.width > 0, source.size.height > 0 else {
                throw CocoaError(.fileReadCorruptFile)
            }
            let size = NSSize(width: 512, height: 512)
            let image = NSImage(size: size)
            image.lockFocus()
            NSColor.white.setFill()
            NSRect(origin: .zero, size: size).fill()
            let scale = max(512 / source.size.width, 512 / source.size.height)
            let targetSize = NSSize(width: source.size.width * scale, height: source.size.height * scale)
            source.draw(in: NSRect(x: (512 - targetSize.width) / 2, y: (512 - targetSize.height) / 2,
                                   width: targetSize.width, height: targetSize.height))
            image.unlockFocus()
            guard let tiff = image.tiffRepresentation, let bitmap = NSBitmapImageRep(data: tiff),
                  let jpeg = bitmap.representation(using: .jpeg, properties: [.compressionFactor: 0.85]) else {
                throw CocoaError(.fileReadCorruptFile)
            }
            draft.persona.iconData = jpeg
            draft.persona.iconMIMEType = "image/jpeg"
        } catch {
            self.error = "対応する画像ファイルを選んでください。"
        }
    }
}
