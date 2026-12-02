import XCTest
import ThoughtCore
@testable import PersonaStudio

final class PersonaDocumentTests: XCTestCase {
    func testEditSaveAndReloadRetainsIdentityAndSettings() throws {
        var document = PersonaDocument()
        let id = document.personas[0].id
        document.personas[0].persona.displayName = "栞"
        document.personas[0].persona.handle = "shiori_dev"
        document.personas[0].persona.iconData = Data([0xff, 0xd8, 0xff, 0xd9])
        document.personas[0].persona.iconMIMEType = "image/jpeg"
        document.personas[0].configuration.role = "開発の記録係"
        document.personas[0].configuration.instructions = "記録の日付を確認する"
        document.personas[0].configuration.characterParameters = [.init(name: "口調", value: "落ち着いた敬体")]
        document.personas[0].brain.enabled = true
        document.personas[0].newsTopics = "Swift"
        document.personas[0].topicMode = .continueTopic
        let data = try document.jsonData()
        let restored = try PersonaDocument(data: data)
        let entry = try AIPersonaArchive.read(data).personas[0]
        XCTAssertEqual(restored.personas[0].id, id)
        XCTAssertEqual(entry.persona.displayName, "栞")
        XCTAssertEqual(entry.persona.iconData, document.personas[0].persona.iconData)
        XCTAssertEqual(entry.configuration?.instructions, "記録の日付を確認する")
        XCTAssertEqual(entry.configuration?.characterParameters?.first?.value, "落ち着いた敬体")
        XCTAssertTrue(entry.externalBrain.enabled)
        XCTAssertEqual(entry.automaticPostTopicMode, .continueTopic)
    }

    func testInvalidHandleCannotBeSaved() {
        var document = PersonaDocument()
        document.personas[0].persona.handle = "日本語"
        XCTAssertThrowsError(try document.jsonData())
    }

    func testDuplicateHandlesCannotBeSaved() {
        var document = PersonaDocument()
        var other = PersonaDraft.new()
        other.persona.handle = document.personas[0].persona.handle
        document.personas.append(other)
        XCTAssertThrowsError(try document.jsonData())
    }

    func testInvalidCharacterDetailsCannotBeSaved() {
        var document = PersonaDocument()
        document.personas[0].configuration.characterParameters = [.init(name: "", value: "")]
        XCTAssertThrowsError(try document.jsonData())
    }

    func testNewPersonaCanBeSavedAndReopened() throws {
        let document = PersonaDocument()
        let restored = try PersonaDocument(data: document.jsonData())
        XCTAssertEqual(restored.personas.count, 1)
        XCTAssertEqual(restored.personas[0].id, document.personas[0].id)
    }
}
