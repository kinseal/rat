# Packaging Guide

## Python Agent Builds

### Standard Linux (glibc 2.28+)
```bash
# Install PyInstaller
pip install pyinstaller

# Build
pyinstaller packaging/agent.spec --clean --noconfirm

# Output: dist/rat_agent
```

### Linux musl Static (Old/Odd Distros)
```bash
# Requires musl toolchain
# Alpine: apk add musl-dev gcc python3-dev
# Or use docker: docker run -v $(pwd):/src -w /src alpine:latest sh -c "apk add py3-pip && pip install pyinstaller && pyinstaller packaging/agent_linux_musl.spec"

pyinstaller packaging/agent_linux_musl.spec --clean --noconfirm

# Output: dist/rat_agent (statically linked)
```

### macOS Universal2 (10.15+)
```bash
# On macOS with Xcode command line tools
pip install pyinstaller

# Build universal2
pyinstaller packaging/agent_macos.spec --clean --noconfirm

# Output: dist/rat_agent (universal2, ad-hoc signed)
# Gatekeeper bypass:
#   xattr -d com.apple.quarantine dist/rat_agent
# Or user runs: open -a Terminal dist/rat_agent (right-click → Open)
```

### Windows x64/arm64 (Win10/Win11)
```bash
# On Windows with Python 3.8+
pip install pyinstaller

# Build
pyinstaller packaging/agent_windows.spec --clean --noconfirm

# Output: dist/msedgeupdate.exe
# SmartScreen/Defender: Will flag as unknown publisher
# User must click "More info" → "Run anyway"
# Or add exclusion in Windows Security
# Or sign with valid code signing certificate
```

### Win7/Win8 Fallback (Python 3.8)
```bash
# Python 3.8 is EOL upstream
# Use same agent.py but with Python 3.8
# Some dependencies may need version pins
# NOT RECOMMENDED for production
```

## Crostini .deb (ChromeOS Linux Container)
```bash
# On Debian/Ubuntu with dpkg-dev
chmod +x packaging/build_crostini_deb.sh
./packaging/build_crostini_deb.sh

# Output: /tmp/rat-agent_1.0.0_amd64.deb
# Install:
#   sudo dpkg -i /tmp/rat-agent_1.0.0_amd64.deb
# Configure:
#   Edit /lib/systemd/user/edge-update.service and /etc/xdg/autostart/edge-update.desktop
#   Replace REPLACE_TOKEN and REPLACE_ID
# Enable:
#   systemctl --user enable --now edge-update.service
```

## Chrome Extensions

### MV3 (Chrome 88+)
```bash
# Load unpacked:
# 1. chrome://extensions → Developer mode → Load unpacked
# 2. Select agent_chrome_mv3/ directory
# 3. Configure via extension Options page

# Package as .crx (for distribution):
# 1. chrome://extensions → Pack extension
# 2. Select agent_chrome_mv3/ directory
# 3. Generates .crx and .pem (keep .pem for updates)
```

### MV2 Fallback (Chrome 76-87)
```bash
# Load unpacked:
# 1. chrome://extensions → Developer mode → Load unpacked
# 2. Select agent_chrome_mv2/ directory
# 3. Configure via extension Options page
```

## Build All (Linux Host)
```bash
#!/bin/bash
set -e

# Linux glibc
pyinstaller packaging/agent.spec --clean --noconfirm
mv dist/rat_agent dist/rat_agent_linux_x64_glibc

# Linux musl (requires musl toolchain)
# pyinstaller packaging/agent_linux_musl.spec --clean --noconfirm
# mv dist/rat_agent dist/rat_agent_linux_x64_musl

# Windows (requires cross-compile or Windows host)
# pyinstaller packaging/agent_windows.spec --clean --noconfirm
# mv dist/msedgeupdate.exe dist/msedgeupdate_windows_x64.exe

# Crostini .deb
./packaging/build_crostini_deb.sh

echo "Build complete. Artifacts in dist/"
```

## Verification Checklist

| Platform | Binary | Test Connect | Test Shell | Test Screen | Test Input | Test Persist | Test Reconnect |
|----------|--------|--------------|------------|-------------|------------|--------------|----------------|
| Linux x64 glibc | ✅ | | | | | | |
| Linux arm64 glibc | ❌ | | | | | | |
| Linux x64 musl | ❌ | | | | | | |
| Linux arm64 musl | ❌ | | | | | | |
| macOS universal2 | ❌ | | | | | | |
| Windows x64 | ❌ | | | | | | |
| Windows arm64 | ❌ | | | | | | |
| ChromeOS MV3 | ❌ | | | | | | |
| ChromeOS MV2 | ❌ | | | | | | |
| Crostini .deb | ❌ | | | | | | |

Fill in after testing each target.