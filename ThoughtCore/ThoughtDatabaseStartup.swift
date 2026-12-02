import Foundation

/// Opens the canonical store only after pending restore handling has completed.
/// Call on a background executor. Failure never falls back to an empty/in-memory store.
public enum ThoughtDatabaseStartup {
    public static func open(databaseURL: URL, applicationSupportDirectory: URL,
                            fileManager: FileManager = .default) throws -> SQLiteThoughtRepository {
        _ = try RestoreCoordinator.applyPendingRestoreIfNeeded(databaseURL: databaseURL,
            applicationSupportDirectory: applicationSupportDirectory, fileManager: fileManager)
        let repository = try SQLiteThoughtRepository(databaseURL: databaseURL, fileManager: fileManager)
        _ = try repository.backfillHistoricalAITagsIfNeeded()
        return repository
    }
}
