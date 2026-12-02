#!/bin/zsh
set -eu
project_dir="${0:A:h}"
build_dir="${TMPDIR:-/tmp}/secondbrain-persona-studio-build"
swift build --package-path "$project_dir" --scratch-path "$build_dir" -c release
binary_dir=$(swift build --package-path "$project_dir" --scratch-path "$build_dir" -c release --show-bin-path)
app_dir="$project_dir/../artifacts/PersonaStudio.app"
mkdir -p "$app_dir/Contents/MacOS"
cp "$binary_dir/PersonaStudio" "$app_dir/Contents/MacOS/PersonaStudio"
cat > "$app_dir/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>local.SecondBrain.PersonaStudio</string>
<key>CFBundleName</key><string>PersonaStudio</string>
<key>CFBundleDisplayName</key><string>SecondBrain ペルソナ管理</string>
<key>CFBundleExecutable</key><string>PersonaStudio</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>1.0</string>
<key>CFBundleVersion</key><string>1</string>
<key>LSMinimumSystemVersion</key><string>13.0</string>
<key>NSHighResolutionCapable</key><true/>
<key>NSPrincipalClass</key><string>NSApplication</string>
<key>CFBundleDocumentTypes</key><array><dict>
<key>CFBundleTypeName</key><string>SecondBrain ペルソナJSON</string>
<key>CFBundleTypeRole</key><string>Editor</string>
<key>LSHandlerRank</key><string>Alternate</string>
<key>LSItemContentTypes</key><array><string>public.json</string></array>
</dict></array>
</dict></plist>
PLIST
codesign --force --sign - "$app_dir"
print "$app_dir"
