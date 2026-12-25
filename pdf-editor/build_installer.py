#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build Windows Standalone Executable (.exe) and Standalone Portable Package / Installer.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys


def build_pyinstaller() -> None:
    print("=" * 60)
    print("Memulai build PyInstaller untuk PDF Editor Pro...")
    print("=" * 60)

    # Check PyInstaller availability
    subprocess.run([sys.executable, "-m", "pip", "install", "PyInstaller"], check=True)

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--onedir",  # Folder bundle for fast launching without temp unpacking lag
        "--windowed",
        "--name",
        "PDF_Editor_Pro",
        "--clean",
        "main.py",
    ]

    subprocess.run(cmd, check=True)
    print("\n[OK] Build PyInstaller sukses!")
    print("Bundle folder terletak di: dist/PDF_Editor_Pro")


def make_portable_zip() -> str:
    dist_dir = os.path.join(os.getcwd(), "dist", "PDF_Editor_Pro")
    zip_path = os.path.join(os.getcwd(), "dist", "PDF_Editor_Pro_Portable.zip")
    if os.path.exists(dist_dir):
        shutil.make_archive(zip_path.replace(".zip", ""), "zip", dist_dir)
        print(f"[OK] Standalone Portable ZIP dibuat di: {zip_path}")
        return zip_path
    return ""
    return ""


def generate_inno_script() -> str:
    script = r"""; Inno Setup Script for PDF Editor Pro
[Setup]
AppName=PDF Editor Pro
AppVersion=1.0.0
DefaultDirName={autopf}\PDF Editor Pro
DefaultGroupName=PDF Editor Pro
OutputBaseFilename=PDF_Editor_Pro_Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "dist\PDF_Editor_Pro\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\PDF Editor Pro"; Filename: "{app}\PDF_Editor_Pro.exe"
Name: "{commondesktop}\PDF Editor Pro"; Filename: "{app}\PDF_Editor_Pro.exe"

[Run]
Filename: "{app}\PDF_Editor_Pro.exe"; Description: "Jalankan PDF Editor Pro"; Flags: nowait postinstall skipifsilent
"""
    iss_path = "installer_script.iss"
    with open(iss_path, "w", encoding="utf-8") as f:
        f.write(script)
    print(f"[OK] Script Inno Setup dibuat: {iss_path}")
    return iss_path


if __name__ == "__main__":
    build_pyinstaller()
    make_portable_zip()
    generate_inno_script()
    print("\nProses build selesai!")
