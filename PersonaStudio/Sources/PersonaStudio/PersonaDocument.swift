import SwiftUI
import UniformTypeIdentifiers
import ThoughtCore

struct PersonaDraft: Identifiable {
    var id: UUID { persona.id }
    var persona: Persona
    var configuration: AIPersonaConfiguration
    var brain: PersonaExternalBrainConfiguration
    var legacyAutomaticPostEnabled: Bool
    var newsTopics: String
    var topicMode: AutomaticPostTopicMode?

    init(entry: AIPersonaArchive.Entry) {
        persona = entry.persona
        configuration = entry.configuration ?? .init(personaID: entry.persona.id, role: "", instructions: "")
        brain = entry.externalBrain
        legacyAutomaticPostEnabled = entry.automaticPostEnabled
        newsTopics = entry.automaticNewsTopics
        topicMode = entry.automaticPostTopicMode
    }

    static func new() -> Self {
        let persona = Persona(displayName: "新しいペルソナ", kind: .ai)
        return Self(entry: .init(
            persona: persona,
            configuration: .init(personaID: persona.id, role: "", instructions: "", provider: .openAI),
            externalBrain: .init(personaID: persona.id)
        ))
    }

    var entry: AIPersonaArchive.Entry {
        var savedPersona = persona
        savedPersona.updatedAt = Date()
        var savedConfiguration = configuration
        savedConfiguration.updatedAt = savedPersona.updatedAt
        return .init(persona: savedPersona, configuration: savedConfiguration, externalBrain: brain,
              automaticPostEnabled: legacyAutomaticPostEnabled,
              automaticNewsTopics: newsTopics, automaticPostTopicMode: topicMode)
    }
}

struct PersonaDocument: FileDocument {
    static var readableContentTypes: [UTType] { [.json] }
    var personas: [PersonaDraft]

    init() {
        personas = [.new()]
    }

    init(configuration: ReadConfiguration) throws {
        guard let data = configuration.file.regularFileContents else {
            throw CocoaError(.fileReadCorruptFile)
        }
        try self.init(data: data)
    }

    init(data: Data) throws {
        personas = try AIPersonaArchive.read(data).personas.map(PersonaDraft.init)
    }

    func fileWrapper(configuration: WriteConfiguration) throws -> FileWrapper {
        FileWrapper(regularFileWithContents: try jsonData())
    }

    func jsonData() throws -> Data {
        let archive = AIPersonaArchive(personas: personas.map(\.entry))
        let data = try archive.jsonData()
        // iPhoneと同じ検証で、不正な@IDや重複を保存前に検出する。
        _ = try AIPersonaArchive.read(data)
        return data
    }
}
