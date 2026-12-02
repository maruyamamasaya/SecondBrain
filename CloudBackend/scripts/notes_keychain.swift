// 更新トークンは標準入力／メモリだけで受け渡す。引数・ログ・平文ファイルへ出さない。
import Foundation
import Security

let arguments = CommandLine.arguments
func fail() -> Never { exit(1) }
guard arguments.count == 3 else { fail() }
let query: [String: Any] = [kSecClass as String: kSecClassGenericPassword,
    kSecAttrService as String: "SecondBrain.NotesOAuth", kSecAttrAccount as String: arguments[2]]
switch arguments[1] {
case "save":
    let data = FileHandle.standardInput.readDataToEndOfFile()
    guard !data.isEmpty else { fail() }
    let attributes: [String: Any] = [kSecValueData as String: data, kSecAttrAccessible as String: kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly]
    let status = SecItemUpdate(query as CFDictionary, attributes as CFDictionary)
    if status == errSecItemNotFound {
        guard SecItemAdd(query.merging(attributes) { _, new in new } as CFDictionary, nil) == errSecSuccess else { fail() }
    } else if status != errSecSuccess { fail() }
case "get":
    var read = query
    read[kSecReturnData as String] = true; read[kSecMatchLimit as String] = kSecMatchLimitOne
    var result: AnyObject?
    guard SecItemCopyMatching(read as CFDictionary, &result) == errSecSuccess, let data = result as? Data else { fail() }
    FileHandle.standardOutput.write(data)
case "delete":
    let status = SecItemDelete(query as CFDictionary)
    guard status == errSecSuccess || status == errSecItemNotFound else { fail() }
default: fail()
}
