#!/usr/bin/env python3
"""
Installation module for YapperPy - downloads and sets up llama-server
"""

import os
import sys
import json
import platform
import subprocess
import urllib.request
import zipfile
import tarfile
from pathlib import Path

# Configuration
LLAMA_CPP_REPO = 'https://github.com/ggml-org/llama.cpp.git'
LLAMA_CPP_DIR = Path(__file__).parent / 'llama.cpp'
BUILD_DIR = LLAMA_CPP_DIR / 'build'
BIN_DIR = BUILD_DIR / 'bin'

def get_platform():
    """Detect platform for binary download"""
    system = platform.system().lower()
    machine = platform.machine().lower()
    
    if system == 'windows':
        return 'windows-x64' if machine == 'amd64' else 'windows-arm64'
    elif system == 'darwin':
        return 'macos-arm64' if machine == 'arm64' else 'macos-x64'
    elif system == 'linux':
        return 'linux-x64'
    else:
        raise Exception(f'Unsupported platform: {system}-{machine}')

def get_latest_release():
    """Fetch latest release info from GitHub API"""
    import urllib.request
    import json
    
    url = 'https://api.github.com/repos/ggml-org/llama.cpp/releases/latest'
    req = urllib.request.Request(url, headers={'User-Agent': 'Python/YapperPy'})
    
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode())
        return data

def find_binary_asset(release, platform_name):
    """Find the right binary asset for the platform"""
    assets = release.get('assets', [])
    
    # Platform patterns
    patterns = {
        'windows-x64': ['llama-.*-bin-win-cuda', 'win-cuda', 'llama-.*-bin-win-cpu', 'win-cpu'],
        'macos-x64': ['llama-.*-bin-macos-x64', 'bin-macos-x64'],
        'macos-arm64': ['llama-.*-bin-macos-arm64', 'bin-macos-arm64'],
        'linux-x64': ['llama-.*-bin-ubuntu-x64', 'bin-ubuntu-x64']
    }
    
    search_patterns = patterns.get(platform_name, [])
    
    for pattern in search_patterns:
        import re
        regex = re.compile(pattern, re.IGNORECASE)
        for asset in assets:
            if regex.search(asset['name']) and (asset['name'].endswith('.zip') or asset['name'].endswith('.tar.gz')):
                return asset
    
    return None

def download_file(url, dest_path, progress_callback=None):
    """Download file with progress"""
    import urllib.request
    
    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    
    print(f'Downloading: {url}')
    
    def reporthook(block_num, block_size, total_size):
        if total_size > 0:
            downloaded = block_num * block_size
            percent = min(100, int(downloaded * 100 / total_size))
            if progress_callback:
                progress_callback(percent)
            else:
                sys.stdout.write(f'\rProgress: {percent}%')
                sys.stdout.flush()
    
    try:
        urllib.request.urlretrieve(url, dest_path, reporthook)
        if not progress_callback:
            print()
    except Exception as e:
        if dest_path.exists():
            dest_path.unlink()
        raise

def extract_archive(archive_path, extract_to, version_tag=None):
    """Extract zip or tar.gz archive"""
    archive_path = Path(archive_path)
    extract_to = Path(extract_to)
    extract_to.mkdir(parents=True, exist_ok=True)
    
    print('Extracting...')
    
    if archive_path.suffix == '.zip':
        with zipfile.ZipFile(archive_path, 'r') as zip_ref:
            zip_ref.extractall(extract_to)
    elif archive_path.suffixes[-2:] == ['.tar', '.gz'] or archive_path.suffix == '.gz':
        with tarfile.open(archive_path, 'r:gz') as tar_ref:
            tar_ref.extractall(extract_to)
    else:
        raise Exception(f'Unsupported archive format: {archive_path}')
    
    # Store version in metadata file
    if version_tag:
        version_file = LLAMA_CPP_DIR / '.version'
        with open(version_file, 'w') as f:
            f.write(version_tag)
    
    # Clean up
    archive_path.unlink()
    print('Extraction complete!')

def get_installed_version():
    """Get the version of installed llama-server"""
    # Try to read from version metadata file first
    version_file = LLAMA_CPP_DIR / '.version'
    if version_file.exists():
        try:
            with open(version_file, 'r') as f:
                return f.read().strip()
        except Exception:
            pass
    
    # If no version file but llama-server exists, create one with "Unknown (pre-metadata)"
    server_path = None
    server_exe = BIN_DIR / ('llama-server.exe' if platform.system() == 'Windows' else 'llama-server')
    if server_exe.exists():
        server_path = server_exe
    elif (BUILD_DIR / ('llama-server.exe' if platform.system() == 'Windows' else 'llama-server')).exists():
        server_path = BUILD_DIR / ('llama-server.exe' if platform.system() == 'Windows' else 'llama-server')
    
    if server_path and not version_file.exists():
        try:
            # Create version file for old installations
            LLAMA_CPP_DIR.mkdir(parents=True, exist_ok=True)
            with open(version_file, 'w') as f:
                f.write('unknown')
            return 'unknown'
        except Exception:
            pass
    
    return None

def check_llama_server():
    """Check if llama-server is available"""
    # Check in bin directory
    server_exe = BIN_DIR / ('llama-server.exe' if platform.system() == 'Windows' else 'llama-server')
    if server_exe.exists():
        print(f'Found llama-server at: {server_exe}')
        return str(server_exe)
    
    # Check in build directory
    server_exe = BUILD_DIR / ('llama-server.exe' if platform.system() == 'Windows' else 'llama-server')
    if server_exe.exists():
        print(f'Found llama-server at: {server_exe}')
        return str(server_exe)
    
    # Check in PATH
    try:
        result = subprocess.run(['llama-server', '--help'], capture_output=True, timeout=5)
        if result.returncode == 0:
            print('Found llama-server in PATH')
            return 'llama-server'
    except Exception:
        pass
    
    return None

def check_for_updates():
    """Check if a newer version is available and return (has_update, current_version, latest_version)"""
    try:
        current_version = get_installed_version()
        release = get_latest_release()
        latest_version = release.get('tag_name', 'unknown')
        
        # If we can't determine current version, assume update available
        if not current_version:
            return True, "Unknown", latest_version
        
        # Simple version comparison (compare tag names)
        has_update = latest_version != current_version
        return has_update, current_version, latest_version
    except Exception as e:
        print(f'Error checking for updates: {e}')
        return False, None, None

def delete_llama_cpp():
    """Delete existing llama.cpp installation"""
    try:
        if LLAMA_CPP_DIR.exists():
            import shutil
            print(f'Deleting old installation: {LLAMA_CPP_DIR}')
            shutil.rmtree(LLAMA_CPP_DIR)
            print('Old installation deleted')
            return True
    except Exception as e:
        print(f'Error deleting old installation: {e}')
        return False

def ensure_llama_server():
    """Ensure llama-server is available, download if needed"""
    # First check if llama-server exists
    existing = check_llama_server()
    if existing:
        return existing
    
    # Download latest release
    platform_name = get_platform()
    print(f'Detected platform: {platform_name}\n')
    
    try:
        release = get_latest_release()
        version_tag = release["tag_name"]
        print(f'Latest release: {version_tag}')
        
        asset = find_binary_asset(release, platform_name)
        if not asset:
            raise Exception(
                f'No prebuilt binary found for {platform_name}.\n' +
                f'Available assets: {[a["name"] for a in release["assets"]]}'
            )
        
        print(f'Found: {asset["name"]}')
        
        # Download
        download_path = Path(__file__).parent / asset['name']
        download_file(asset['browser_download_url'], download_path)
        
        # Extract (and store version metadata)
        extract_archive(download_path, BIN_DIR, version_tag=version_tag)
        
        # Verify
        server_path = check_llama_server()
        if not server_path:
            raise Exception('Downloaded llama.cpp but could not find llama-server executable')
        
        print(f'\nllama-server is ready!')
        print(f'Location: {server_path}\n')
        return server_path
        
    except Exception as e:
        raise Exception(f'Failed to download llama.cpp: {str(e)}')

def install():
    """Main install function"""
    try:
        print('Checking for llama-server...\n')
        server_path = ensure_llama_server()
        return server_path
    except Exception as e:
        print(f'Error: {e}', file=sys.stderr)
        sys.exit(1)

if __name__ == '__main__':
    install()
