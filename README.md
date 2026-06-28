# YapperPy

> A feature-rich PySide6 GUI wrapper for **[llama.cpp](https://github.com/ggml-org/llama.cpp)**'s `llama-server`

[![Python](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/PySide6-6.5%2B-38bdf8.svg)](https://doc.qt.io/qtforpython-6/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## ✨ What is YapperPy?

YapperPy is a **desktop GUI application** that makes running and configuring [llama.cpp](https://github.com/ggml-org/llama.cpp)'s `llama-server` dead simple. No more wrestling with command-line flags — just a beautiful, organized interface with real-time command preview, preset management, live logs, and one-click server start/stop.

It also **auto-installs** the latest pre-built `llama-server` binary for your platform (Windows, macOS, Linux) so you can get up and running in seconds.

---

## 📸 Features

| Feature | Description |
|---|---|
| 🖥️ **Full GUI Configurator** | Every `llama-server` flag exposed through organized, searchable form controls |
| 🔍 **Live Command Preview** | See the exact CLI command being generated in real-time (editable if you want) |
| 📦 **One-Click Install** | Auto-detects your platform and downloads the latest pre-built `llama-server` binary |
| 🔄 **Update Detection** | Alerts you when a newer version of llama.cpp is available |
| 💾 **5 Presets** | Save, load, and clear named configuration presets for quick switching |
| 🔎 **Search & Filter** | Instantly filter hundreds of configuration options by name or description |
| 📋 **Real-Time Logs** | Watch server output live in the Logs tab |
| 🌐 **One-Click Chat** | Launches the built-in llama.cpp Web UI in your browser |
| 🧠 **GPU / CPU / RAM Controls** | Full access to GPU offloading, thread management, KV cache tuning, and more |
| 🎯 **Preset Models** | Built-in presets for popular models (Gemma, Qwen, GPT-OSS, Vision, etc.) |
| 🔒 **Clean Shutdown** | Gracefully terminates the server process on window close |
| 🪟 **Window State Persistence** | Your window size, position, and settings are saved between sessions |

---

## 🚀 Quick Start

### Prerequisites

- **Python 3.9+**
- **Git** (for cloning)

### Installation

```bash
# Clone the repository
git clone https://github.com/Tomobobo710/YapperPy.git
cd YapperPy

# Run the startup script (creates a venv automatically)
# Windows:
start.bat

# Linux / macOS:
./start.sh
```

The first time you run it, YapperPy will:

1. Create a Python virtual environment
2. Install `PySide6` from `requirements.txt`
3. Launch the GUI

### First Launch

1. Click **"Install/Check llama-server"** to download the latest pre-built binary for your platform
2. Select a **Model** (or enable a preset checkbox like `Vision-Gemma-4B` or `Fim-Qwen-7B`)
3. Adjust any configuration options you need
4. Hit **"Start Server"** — your terminal will show the generated command
5. Click **"Open Chat"** to open the Web UI in your browser

---

## 📂 Project Structure

```
YapperPy/
├── main.py                    # Main PySide6 GUI application
├── install.py                 # Auto-install module for llama-server binaries
├── requirements.txt           # Python dependencies (PySide6)
├── start.bat                  # Windows startup script
├── start.sh                   # Linux/macOS startup script
├── config/
│   └── llama-flags.json       # All llama-server flags defined as form controls
├── presets/                   # Saved preset configs (auto-created)
├── config.json                # Saved settings & window state
└── llama.cpp/                 # Auto-created after install (llama-server binary)
```

---

## ⚙️ Configuration

### llama-flags.json

The `config/llama-flags.json` file defines every configurable flag. Each entry specifies:

- **`type`** — `boolean`, `number`, `text`, `file`, or `select`
- **`default`** — The default value
- **`section`** — Which UI section the flag belongs to (e.g., `gpu`, `sampling`, `server`)
- **`description`** — Help text shown in the UI
- **`options`** — Available choices for `select`-type flags

You can extend this file to add new flags without modifying the Python code.

### Presets

Presets are saved as individual JSON files in the `presets/` directory. Each file contains a snapshot of your configuration. Use the **Preset 1–5** dropdown and **Load / Save / Clear** buttons to manage them.

---

## 🖥️ Supported Platforms

| Platform | Architecture | Support |
|---|---|---|
| **Windows** | x64, ARM64 | ✅ Full (auto-install + startup script) |
| **macOS** | x64 (Intel), ARM64 (Apple Silicon) | ✅ Full (auto-install) |
| **Linux** | x64 (Ubuntu) | ✅ Full (auto-install) |

The auto-installer detects your platform and downloads the matching pre-built binary from the [official llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases).

---

## 🛠️ Building from Source

If you want to modify or contribute to YapperPy:

```bash
# Clone
git clone https://github.com/Tomobobo710/YapperPy.git
cd YapperPy

# Create and activate virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run
python main.py
```

---

## 🤝 Contributing

Contributions are welcome! Here are some ideas:

- Add new flags to `config/llama-flags.json`
- Improve the UI styling or layout
- Add more model presets
- Support additional Linux distributions in the installer
- Bug fixes and performance improvements

Just fork the repo and open a pull request.

---

## 📜 License

This project is licensed under the [MIT License](LICENSE).

---

## 🔗 Links

- **[llama.cpp](https://github.com/ggml-org/llama.cpp)** — The core inference engine
- **[llama.cpp Releases](https://github.com/ggml-org/llama.cpp/releases)** — Pre-built binaries
- **[PySide6](https://doc.qt.io/qtforpython-6/)** — Python bindings for Qt

---

*Made with ❤️ for anyone who wants to run local LLMs without the command-line headache.*
