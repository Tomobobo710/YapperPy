#!/usr/bin/env python3
"""
YapperPy - A PySide6 GUI for llama-server
"""

import json
import os
import subprocess
import threading
import sys
from pathlib import Path

# Auto-install dependencies from requirements.txt
def ensure_dependencies():
    """Install dependencies from requirements.txt"""
    try:
        import PySide6
    except ImportError:
        print("Installing dependencies...")
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-r', 'requirements.txt'])
        print("Dependencies installed successfully!")

ensure_dependencies()

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QPushButton, QLabel, QTabWidget, QScrollArea, QTextEdit, QLineEdit, 
    QSpinBox, QDoubleSpinBox, QCheckBox, QComboBox, QFileDialog, QMessageBox,
    QGridLayout, QFrame
)
from PySide6.QtCore import Qt, QThread, Signal, QTimer, QSize
from PySide6.QtGui import QFont, QColor, QTextCursor
from PySide6.QtWidgets import QAbstractSpinBox

# Load flag definitions
def load_flag_definitions():
    with open('config/llama-flags.json', 'r') as f:
        return json.load(f)

FLAG_DEFINITIONS = load_flag_definitions()

# Import install functionality
try:
    from install import check_llama_server, ensure_llama_server, check_for_updates, delete_llama_cpp
except ImportError:
    def check_llama_server():
        return None
    def ensure_llama_server():
        raise Exception("Install module not available")
    def check_for_updates():
        return False, None, None
    def delete_llama_cpp():
        return False


class NoWheelSpinBox(QSpinBox):
    """QSpinBox that doesn't respond to wheel events"""
    def wheelEvent(self, event):
        event.ignore()


class NoWheelDoubleSpinBox(QDoubleSpinBox):
    """QDoubleSpinBox that doesn't respond to wheel events"""
    def wheelEvent(self, event):
        event.ignore()


class NoWheelComboBox(QComboBox):
    """QComboBox that doesn't respond to wheel events"""
    def wheelEvent(self, event):
        event.ignore()


class DefaultOnBlankLineEdit(QLineEdit):
    """QLineEdit that restores its default value when left blank."""
    def __init__(self, default_value=None):
        super().__init__()
        self.default_value = default_value

    def focusOutEvent(self, event):
        if not self.text() and self.default_value is not None:
            self.setText(str(self.default_value))
        super().focusOutEvent(event)


class InstallWorker(QThread):
    """Thread to check/install llama-server"""
    success_signal = Signal(str)  # server_path
    error_signal = Signal(str)  # error message
    
    def run(self):
        try:
            server_path = ensure_llama_server()
            self.success_signal.emit(server_path)
        except Exception as e:
            self.error_signal.emit(str(e))


class ServerThread(QThread):
    """Thread to run llama-server subprocess and capture output"""
    output_signal = Signal(str)
    status_signal = Signal(str, str)  # status, color
    finished_signal = Signal(int)  # return code
    
    def __init__(self, cmd_args, server_path):
        super().__init__()
        self.cmd_args = cmd_args
        self.server_path = server_path
        self.process = None
        
    def run(self):
        try:
            # Replace placeholder with full path
            cmd_args = [self.server_path] + self.cmd_args[1:]
            
            print(f"Starting server with command: {' '.join(cmd_args)}", file=sys.stderr)
            
            self.process = subprocess.Popen(
                cmd_args,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=0,  # Unbuffered
                creationflags=0x08000000 if sys.platform == 'win32' else 0
            )
            
            # Read from both stdout and stderr
            def read_stream(stream):
                for line in iter(stream.readline, ''):
                    if line:
                        msg = line.strip()
                        self.output_signal.emit(msg)
                        print(msg)
                        
                        # Check for server ready
                        if 'listening on' in msg.lower():
                            self.status_signal.emit("RUNNING", "green")
                stream.close()
            
            # Start threads for stdout/stderr
            if self.process.stdout:
                stdout_thread = threading.Thread(target=read_stream, args=(self.process.stdout,), daemon=True)
                stdout_thread.start()
            if self.process.stderr:
                stderr_thread = threading.Thread(target=read_stream, args=(self.process.stderr,), daemon=True)
                stderr_thread.start()
            
            # Wait for process
            return_code = self.process.wait()
            self.finished_signal.emit(return_code)
            
        except Exception as e:
            self.output_signal.emit(f"ERROR: {e}")
            self.status_signal.emit(f"ERROR", "red")
            self.finished_signal.emit(-1)
    
    def stop(self):
        """Properly terminate the subprocess and wait for it to exit"""
        if self.process and self.process.poll() is None:
            try:
                self.process.terminate()
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                # Force kill if terminate didn't work
                self.process.kill()
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    pass  # Process still alive, but we did our best


class YapperPyGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("YapperPy - llama-server GUI")
        self.setGeometry(100, 100, 1400, 900)
        
        # State
        self.server_thread = None
        self.config_data = {}
        self.server_logs = []
        self.custom_command = None  # Stores manually edited command
        
        # Setup UI
        self.setup_ui()
        self.load_saved_config()
        self.restore_window_state()
        # Initialize filter to show all options
        self.filter_config_options()
        
    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)
        
        # Command preview
        cmd_group = QGroupBox("Command")
        cmd_layout = QVBoxLayout(cmd_group)
        
        # Customize checkbox
        customize_layout = QHBoxLayout()
        self.customize_checkbox = QCheckBox("Customize command")
        self.customize_checkbox.setChecked(False)
        self.customize_checkbox.stateChanged.connect(self.toggle_command_edit)
        customize_layout.addWidget(self.customize_checkbox)
        customize_layout.addStretch()
        cmd_layout.addLayout(customize_layout)
        
        # Command text area
        self.cmd_text = QTextEdit()
        self.cmd_text.setFont(QFont("Courier", 9))
        self.cmd_text.setMaximumHeight(60)
        self.cmd_text.setReadOnly(True)
        self.cmd_text.setStyleSheet("background-color: black; color: #00ff00;")
        self.cmd_text.textChanged.connect(self.on_command_text_changed)
        cmd_layout.addWidget(self.cmd_text)
        layout.addWidget(cmd_group)
        
        # Control panel - top buttons
        control_layout = QHBoxLayout()
        
        self.start_btn = QPushButton("Start Server")
        self.start_btn.clicked.connect(self.start_server)
        control_layout.addWidget(self.start_btn)
        
        self.stop_btn = QPushButton("Stop Server")
        self.stop_btn.clicked.connect(self.stop_server)
        self.stop_btn.setEnabled(False)
        control_layout.addWidget(self.stop_btn)
        
        self.chat_btn = QPushButton("Open Chat")
        self.chat_btn.clicked.connect(self.open_chat)
        self.chat_btn.setEnabled(False)
        control_layout.addWidget(self.chat_btn)
        
        control_layout.addStretch()
        
        # Preset controls (middle)
        preset_label = QLabel("Config Preset:")
        control_layout.addWidget(preset_label)
        
        self.preset_combo = QComboBox()
        self.preset_combo.addItems(['Preset 1', 'Preset 2', 'Preset 3', 'Preset 4', 'Preset 5'])
        control_layout.addWidget(self.preset_combo)
        
        self.preset_load_btn = QPushButton("Load")
        self.preset_load_btn.clicked.connect(self.load_preset)
        self.preset_load_btn.setMaximumWidth(60)
        control_layout.addWidget(self.preset_load_btn)
        
        self.preset_save_btn = QPushButton("Save")
        self.preset_save_btn.clicked.connect(self.save_preset)
        self.preset_save_btn.setMaximumWidth(60)
        control_layout.addWidget(self.preset_save_btn)
        
        self.preset_clear_btn = QPushButton("Clear")
        self.preset_clear_btn.clicked.connect(self.clear_preset)
        self.preset_clear_btn.setMaximumWidth(60)
        control_layout.addWidget(self.preset_clear_btn)
        
        control_layout.addStretch()
        
        # Reset and install buttons (right)
        self.reset_btn = QPushButton("Reset to Defaults")
        self.reset_btn.clicked.connect(self.reset_to_defaults)
        self.reset_btn.setMaximumWidth(120)
        control_layout.addWidget(self.reset_btn)
        
        self.install_btn = QPushButton("Install/Check llama-server")
        self.install_btn.clicked.connect(self.check_install)
        control_layout.addWidget(self.install_btn)
        
        self.status_label = QLabel("Status: STOPPED")
        self.status_label.setStyleSheet("color: red; font-weight: bold;")
        control_layout.addWidget(self.status_label)
        
        layout.addLayout(control_layout)
        
        # Tabs for config and logs
        tabs = QTabWidget()
        # Increase tab bar height to fit text properly
        tabs.setStyleSheet("QTabBar::tab { min-height: 30px; }")
        
        # Config tab
        config_container = QWidget()
        config_container_layout = QVBoxLayout(config_container)
        config_container_layout.setContentsMargins(0, 0, 0, 0)
        
        # Search box for filtering options
        search_layout = QHBoxLayout()
        search_label = QLabel("Search Options:")
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Type to filter options...")
        self.search_input.textChanged.connect(self.filter_config_options)
        search_layout.addWidget(search_label)
        search_layout.addWidget(self.search_input)
        config_container_layout.addLayout(search_layout)
        
        config_scroll = QScrollArea()
        config_scroll.setWidgetResizable(True)
        config_widget = QWidget()
        self.config_grid = QGridLayout(config_widget)
        self.config_grid.setSpacing(10)
        
        # Build config sections - store for filtering
        self.sections = {}
        for flag_name, flag_def in FLAG_DEFINITIONS.items():
            section = flag_def.get('section', 'other')
            if section not in self.sections:
                self.sections[section] = []
            self.sections[section].append((flag_name, flag_def))
        
        self.section_order = [
            'essential','cache','reasoning','gpu','cpu','sampling','attention','multimodal',
            'performance','memory','rope','generation','templates','constraints', 'adapters',
            'network','server','api','routing','speculative','audio', 'embeddings',
            'security','presets','model-sources','advanced','logging','info','other'
        ]
        
        # Store section widgets for filtering
        self.section_widgets = {}
        self.flag_widgets = {}  # Map flag_name -> list of widgets (label, control, description)
        
        row = 0
        for section in self.section_order:
            if section not in self.sections:
                continue
            
            # Section group
            section_group = QGroupBox(section.replace('_', ' ').title())
            section_layout = QGridLayout(section_group)
            section_layout.setSpacing(5)
            
            section_row = 0
            for flag_name, flag_def in self.sections[section]:
                self.create_flag_control(section_layout, flag_name, flag_def, section_row)
                section_row += 1
            
            self.config_grid.addWidget(section_group, row, 0)
            self.section_widgets[section] = section_group
            row += 1
        
        # Add stretch at bottom
        from PySide6.QtWidgets import QSpacerItem, QSizePolicy
        spacer = QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding)
        self.config_grid.addItem(spacer, row, 0)
        config_scroll.setWidget(config_widget)
        
        config_container_layout.addWidget(config_scroll)
        tabs.addTab(config_container, "Configuration")
        
        # Logs tab
        self.logs_text = QTextEdit()
        self.logs_text.setFont(QFont("Courier", 9))
        self.logs_text.setReadOnly(True)
        tabs.addTab(self.logs_text, "Logs")
        
        layout.addWidget(tabs, 1)
        
    def filter_config_options(self):
        """Filter config options based on search input"""
        search_text = self.search_input.text().lower().strip()
        
        # Track which sections have visible items
        section_has_visible = {s: False for s in self.section_widgets.keys()}
        
        # Determine visibility for each flag
        for flag_name, widgets_list in self.flag_widgets.items():
            label, control, desc = widgets_list
            if not label:  # Skip if label is None
                continue
                
            flag_display = flag_name.replace('-', ' ').lower()
            
            # Get flag definition for description search
            flag_def = FLAG_DEFINITIONS.get(flag_name, {})
            description = flag_def.get('description', '').lower()
            
            # Check if flag matches search (empty search shows all)
            if search_text:
                matches = search_text in flag_display or search_text in description
            else:
                matches = True
            
            # Show/hide widgets for this flag
            label.setVisible(matches)
            if control:
                control.setVisible(matches)
            if desc:
                desc.setVisible(matches)
            
            # Track which section this flag belongs to
            flag_section = flag_def.get('section', 'other')
            if matches and flag_section in section_has_visible:
                section_has_visible[flag_section] = True
        
        # Show/hide sections based on whether they have visible items
        for section_name, should_show in section_has_visible.items():
            if section_name in self.section_widgets:
                self.section_widgets[section_name].setVisible(should_show)
    
    def create_flag_control(self, layout, flag_name, flag_def, row):
        flag_type = flag_def['type']
        label = QLabel(flag_name.replace('-', ' ').title() + ":")
        
        widget = None
        
        if flag_type == 'boolean':
            widget = QCheckBox()
            widget.setChecked(flag_def.get('default', False))
            widget.stateChanged.connect(self.update_command_preview)
            self.config_data[flag_name] = widget
            
        elif flag_type == 'number':
            default_val = flag_def.get('default', 0)
            default_val = 0 if default_val is None else default_val
            is_float = isinstance(default_val, float) or '.' in str(default_val)
            widget = NoWheelDoubleSpinBox() if is_float else NoWheelSpinBox()
            widget.setMinimum(-999999)
            widget.setMaximum(999999)
            widget.lineEdit().setProperty('default_value', default_val)
            widget.lineEdit().textEdited.connect(lambda text, w=widget, d=default_val: self.mark_spinbox_blank(w, d, text))
            widget.lineEdit().editingFinished.connect(lambda w=widget, d=default_val: self.restore_spinbox_default_if_blank(w, d))
            # Set value AFTER setting range
            widget.setValue(float(default_val) if is_float else int(default_val))
            widget.valueChanged.connect(self.update_command_preview)
            self.config_data[flag_name] = widget
            
        elif flag_type == 'select':
            widget = NoWheelComboBox()
            default = flag_def.get('default')
            options = flag_def.get('options', [])
            option_labels = list(options.keys()) if isinstance(options, dict) else options
            
            # If no default, add empty option first
            if default is None:
                widget.addItem('')
            
            # Add options
            widget.addItems(option_labels)
            
            # If default exists but isn't in options, add it
            if default is not None and default not in option_labels:
                widget.addItem(str(default))
            
            # Set default if not None
            if default is not None:
                widget.setCurrentText(str(default))
            
            widget.currentTextChanged.connect(self.update_command_preview)
            self.config_data[flag_name] = widget
            
        elif flag_type == 'file':
            file_widget = QWidget()
            file_layout = QHBoxLayout(file_widget)
            file_layout.setContentsMargins(0, 0, 0, 0)
            
            default_val = flag_def.get('default')
            input_field = DefaultOnBlankLineEdit(default_val)
            input_field.setText(str(default_val) if default_val is not None else '')
            input_field.textChanged.connect(self.update_command_preview)
            file_layout.addWidget(input_field)
            
            browse_btn = QPushButton("Browse...")
            browse_btn.clicked.connect(lambda: self.browse_file(input_field))
            file_layout.addWidget(browse_btn)
            
            widget = file_widget
            self.config_data[flag_name] = input_field
            
        else:  # text
            default_val = flag_def.get('default')
            widget = DefaultOnBlankLineEdit(default_val)
            widget.setText(str(default_val) if default_val is not None else '')
            widget.textChanged.connect(self.update_command_preview)
            self.config_data[flag_name] = widget
        
        layout.addWidget(label, row, 0, Qt.AlignTop)
        if widget:
            layout.addWidget(widget, row, 1, 1, 2)
        
        # Description
        desc = None
        if 'description' in flag_def:
            desc = QLabel(flag_def['description'])
            desc.setStyleSheet("color: gray; font-size: 8pt;")
            desc.setWordWrap(True)
            layout.addWidget(desc, row, 3, 1, 1)
        
        # Store widgets for filtering
        self.flag_widgets[flag_name] = [label, widget, desc]

    def mark_spinbox_blank(self, widget, default_val, text):
        widget.setProperty('restore_default_on_blur', text == '')

    def restore_spinbox_default_if_blank(self, widget, default_val):
        if widget.property('restore_default_on_blur') and default_val is not None:
            widget.setProperty('restore_default_on_blur', False)
            widget.setValue(float(default_val) if isinstance(widget, QDoubleSpinBox) else int(default_val))
    
    def browse_file(self, input_field):
        filepath, _ = QFileDialog.getOpenFileName(self, "Select File")
        if filepath:
            input_field.setText(filepath)
    
    def get_config_values(self):
        values = {}
        for flag_name, widget in self.config_data.items():
            flag_def = FLAG_DEFINITIONS.get(flag_name, {})
            default = flag_def.get('default')
            
            if isinstance(widget, QCheckBox):
                val = widget.isChecked()
                if val != default:
                    values[flag_name] = val
            elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
                val = widget.value()
                # Skip if value is 0 and default is None (0 is spinbox's default, not user input)
                if default is None and val == 0:
                    continue
                # Only include if different from default
                if val != default:
                    values[flag_name] = val
            elif isinstance(widget, QComboBox):
                text = widget.currentText()
                # Skip empty, 'None' string, and default values
                if text and text != 'None' and text != str(default):
                    values[flag_name] = text
            else:
                text = widget.text()
                if text and text != 'None' and text != str(default):
                    values[flag_name] = text
        
        return values
    
    def build_command(self, config):
        args = ['llama-server']
        
        for key, value in config.items():
            if isinstance(value, bool):
                if value:
                    args.append(f'--{key}')
            else:
                flag_def = FLAG_DEFINITIONS.get(key, {})
                options = flag_def.get('options', [])

                if isinstance(options, dict) and str(value) in options:
                    option_args = options[str(value)]
                    args.extend(option_args if isinstance(option_args, list) else [option_args])
                else:
                    args.append(f'--{key}')
                    args.append(str(value))
        
        return args
    
    def toggle_command_edit(self):
        """Toggle between generated and custom command editing"""
        is_customizing = self.customize_checkbox.isChecked()
        self.cmd_text.setReadOnly(not is_customizing)
        
        if is_customizing:
            # Enable editing - show current command for editing
            self.cmd_text.setStyleSheet("background-color: #1a1a1a; color: #ffff00;")
        else:
            # Disable editing - revert to generated command
            self.cmd_text.setStyleSheet("background-color: black; color: #00ff00;")
            self.custom_command = None
            self.update_command_preview()
    
    def on_command_text_changed(self):
        """Track custom command edits"""
        if self.customize_checkbox.isChecked():
            self.custom_command = self.cmd_text.toPlainText()
    
    def update_command_preview(self):
        config = self.get_config_values()
        args = self.build_command(config)
        cmd_str = ' '.join(args)
        self.cmd_text.blockSignals(True)
        self.cmd_text.setPlainText(cmd_str)
        self.cmd_text.blockSignals(False)
    
    def load_saved_config(self):
        try:
            with open('config.json', 'r') as f:
                saved = json.load(f)
            
            for flag_name, value in saved.items():
                if flag_name in self.config_data:
                    widget = self.config_data[flag_name]
                    flag_def = FLAG_DEFINITIONS.get(flag_name, {})
                    
                    if isinstance(widget, QCheckBox):
                        widget.setChecked(bool(value))
                    elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
                        widget.setValue(float(value) if isinstance(value, (int, float)) else 0)
                    elif isinstance(widget, QComboBox):
                        widget.setCurrentText(str(value))
                    else:
                        widget.setText(str(value) if value is not None else '')
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        
        self.update_command_preview()
    
    def save_config(self):
        """Save all non-empty config values to file"""
        config = self.get_config_values()
        with open('config.json', 'w') as f:
            json.dump(config, f, indent=2)
    
    def reset_to_defaults(self):
        """Reset all settings to default values"""
        reply = QMessageBox.question(
            self, "Reset to Defaults",
            "Are you sure you want to reset all settings to their default values?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            # Reset all widgets to defaults
            for flag_name, widget in self.config_data.items():
                flag_def = FLAG_DEFINITIONS.get(flag_name, {})
                default = flag_def.get('default')
                
                if isinstance(widget, QCheckBox):
                    widget.setChecked(bool(default) if default else False)
                elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
                    widget.setValue(float(default) if isinstance(default, (int, float)) else 0)
                elif isinstance(widget, QComboBox):
                    if default:
                        widget.setCurrentText(str(default))
                    else:
                        widget.setCurrentIndex(0)
                else:
                    widget.setText(str(default) if default else '')
            
            self.custom_command = None
            self.customize_checkbox.setChecked(False)
            self.update_command_preview()
            self.save_config()
            QMessageBox.information(self, "Success", "Settings reset to defaults")
    
    def get_preset_path(self, preset_name):
        """Get file path for a preset"""
        return Path('presets') / f'{preset_name}.json'
    
    def save_preset(self):
        """Save current config as a preset"""
        preset_name = self.preset_combo.currentText()
        reply = QMessageBox.question(
            self, "Save Preset",
            f"Save current config as '{preset_name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            Path('presets').mkdir(exist_ok=True)
            config = self.get_config_values()
            preset_path = self.get_preset_path(preset_name)
            with open(preset_path, 'w') as f:
                json.dump(config, f, indent=2)
            QMessageBox.information(self, "Success", f"Preset '{preset_name}' saved")
    
    def load_preset(self):
        """Load a preset"""
        preset_name = self.preset_combo.currentText()
        preset_path = self.get_preset_path(preset_name)
        
        if not preset_path.exists():
            QMessageBox.warning(self, "Error", f"Preset '{preset_name}' not found")
            return
        
        reply = QMessageBox.question(
            self, "Load Preset",
            f"Load preset '{preset_name}'? This will replace your current config.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            with open(preset_path, 'r') as f:
                preset = json.load(f)
            
            # Load preset values into widgets
            for flag_name, value in preset.items():
                if flag_name in self.config_data:
                    widget = self.config_data[flag_name]
                    if isinstance(widget, QCheckBox):
                        widget.setChecked(bool(value))
                    elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
                        widget.setValue(float(value) if isinstance(value, (int, float)) else 0)
                    elif isinstance(widget, QComboBox):
                        widget.setCurrentText(str(value))
                    else:
                        widget.setText(str(value) if value is not None else '')
            
            self.custom_command = None
            self.customize_checkbox.setChecked(False)
            self.update_command_preview()
            self.save_config()
            QMessageBox.information(self, "Success", f"Preset '{preset_name}' loaded")
    
    def clear_preset(self):
        """Delete a preset"""
        preset_name = self.preset_combo.currentText()
        preset_path = self.get_preset_path(preset_name)
        
        if not preset_path.exists():
            QMessageBox.warning(self, "Error", f"Preset '{preset_name}' not found")
            return
        
        reply = QMessageBox.question(
            self, "Clear Preset",
            f"Delete preset '{preset_name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            preset_path.unlink()
            QMessageBox.information(self, "Success", f"Preset '{preset_name}' deleted")
    
    def check_install(self):
        self.install_btn.setEnabled(False)
        self.install_btn.setText("Checking...")
        
        # Check if already installed and if update is available
        existing = check_llama_server()
        if existing:
            has_update, current_version, latest_version = check_for_updates()
            if has_update:
                reply = QMessageBox.question(
                    self, "Update Available",
                    f"llama-server update available!\n\nCurrent: {current_version}\nLatest: {latest_version}\n\nWould you like to update?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if reply == QMessageBox.StandardButton.Yes:
                    # Delete old and reinstall
                    delete_llama_cpp()
                    self.install_worker = InstallWorker()
                    self.install_worker.success_signal.connect(self.on_install_success)
                    self.install_worker.error_signal.connect(self.on_install_error)
                    self.install_worker.start()
                else:
                    self.install_btn.setText("Install/Check llama-server")
                    self.install_btn.setEnabled(True)
            else:
                self.install_btn.setText("Install/Check llama-server")
                self.install_btn.setEnabled(True)
                QMessageBox.information(self, "Up to Date", f"llama-server is up to date!\n\nVersion: {current_version}\nLocation: {existing}")
        else:
            # Not installed, proceed with install
            self.install_worker = InstallWorker()
            self.install_worker.success_signal.connect(self.on_install_success)
            self.install_worker.error_signal.connect(self.on_install_error)
            self.install_worker.start()
    
    def on_install_success(self, server_path):
        self.install_btn.setText("Install/Check llama-server")
        self.install_btn.setEnabled(True)
        QMessageBox.information(self, "Success", f"llama-server is ready!\nLocation: {server_path}")
    
    def on_install_error(self, error_msg):
        self.install_btn.setText("Install/Check llama-server")
        self.install_btn.setEnabled(True)
        QMessageBox.critical(self, "Error", f"Failed to install llama-server:\n{error_msg}")
    
    def start_server(self):
        # Use custom command if available, otherwise generate from config
        if self.custom_command:
            args = self.custom_command.split()
        else:
            config = self.get_config_values()
            args = self.build_command(config)
            
            # Check model
            if not config.get('model') and not any(config.get(p) for p in ['embd-gemma-default', 'fim-qwen-1.5b-default', 'fim-qwen-3b-default', 'fim-qwen-7b-default', 'fim-qwen-7b-spec', 'fim-qwen-14b-spec', 'fim-qwen-30b-default', 'gpt-oss-20b-default', 'gpt-oss-120b-default', 'vision-gemma-4b-default', 'vision-gemma-12b-default', 'spec-default']):
                QMessageBox.warning(self, "Error", "Please select a model or enable a preset")
                return
        
        # Check if llama-server exists
        server_path = check_llama_server()
        if not server_path:
            reply = QMessageBox.question(self, "llama-server not found", 
                "llama-server is not installed. Would you like to install it now?")
            if reply:
                self.check_install()
            return
        
        # Start server thread
        self.server_logs.clear()
        self.logs_text.clear()
        self.server_thread = ServerThread(args, server_path)
        self.server_thread.output_signal.connect(self.append_log)
        self.server_thread.status_signal.connect(self.update_status)
        self.server_thread.finished_signal.connect(self.server_exited)
        self.server_thread.start()
        
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.chat_btn.setEnabled(True)
        self.update_status("STARTING", "orange")
    
    def stop_server(self):
        if self.server_thread:
            self.server_thread.stop()
            self.server_thread.wait()
    
    def append_log(self, message):
        self.server_logs.append(message)
        cursor = self.logs_text.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.logs_text.setTextCursor(cursor)
        self.logs_text.insertPlainText(message + '\n')
    
    def update_status(self, status, color):
        color_map = {'green': '#00aa00', 'orange': '#ff7700', 'red': '#ff0000'}
        self.status_label.setText(f"Status: {status}")
        self.status_label.setStyleSheet(f"color: {color_map.get(color, 'black')}; font-weight: bold;")
    
    def server_exited(self, return_code):
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.chat_btn.setEnabled(False)
        self.update_status(f"STOPPED (code {return_code})", "red")
    
    def open_chat(self):
        config = self.get_config_values()
        port = config.get('port', 8080)
        host = config.get('host', '127.0.0.1')
        
        import webbrowser
        webbrowser.open(f"http://{host}:{port}")
    
    def save_window_state(self):
        """Save window geometry and state to config"""
        settings = {}
        try:
            with open('config.json', 'r') as f:
                settings = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        
        settings['_window_geometry'] = self.geometry().getRect()
        settings['_window_maximized'] = self.isMaximized()
        
        with open('config.json', 'w') as f:
            json.dump(settings, f, indent=2)
    
    def restore_window_state(self):
        """Restore window geometry and state from config"""
        try:
            with open('config.json', 'r') as f:
                settings = json.load(f)
            
            if '_window_geometry' in settings:
                rect = settings['_window_geometry']
                self.setGeometry(rect[0], rect[1], rect[2], rect[3])
            
            if settings.get('_window_maximized', False):
                self.showMaximized()
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            pass
    
    def closeEvent(self, event):
        """Handle window close - ensure all processes are terminated"""
        if self.server_thread:
            # Stop the server
            self.server_thread.stop()
            # Wait for thread to finish (max 10 seconds)
            self.server_thread.wait(10000)  # milliseconds
            # Force kill the process if still running
            if self.server_thread.process and self.server_thread.process.poll() is None:
                try:
                    self.server_thread.process.kill()
                    self.server_thread.process.wait(timeout=2)
                except:
                    pass
        self.save_config()
        self.save_window_state()
        event.accept()


def main():
    app = QApplication(sys.argv)
    
    # Set application style
    app.setStyle('Fusion')
    
    window = YapperPyGUI()
    window.show()
    
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
