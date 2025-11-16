from __future__ import annotations

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import csv
import ctypes
import os
import random
import re
import string
import subprocess
import sys
import time
import datetime
import threading
from typing import List, Optional, Tuple
from uuid import uuid4

if os.name == "nt":
    try:
        import win32security
    except ModuleNotFoundError:
        win32security = None
else:
    win32security = None


def is_windows() -> bool:
    return os.name == "nt"

def is_admin() -> bool:
    if not is_windows():
        return os.geteuid() == 0 if hasattr(os, "geteuid") else False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False

def get_hwid() -> str:
    if not is_windows():
        return "unsupported-platform"
    if win32security:
        try:
            sid = win32security.LookupAccountName(None, os.getlogin())[0]
            return win32security.ConvertSidToStringSid(sid)
        except Exception:
            pass
    try:
        result = subprocess.check_output(
            ["wmic", "csproduct", "get", "uuid"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
        parts = [line.strip() for line in result.splitlines() if line.strip()]
        if parts:
            return parts[-1]
    except Exception:
        pass
    return "UNKNOWN_HWID"

def generate_serial(length: int = 12, chars: str = string.ascii_uppercase + string.digits) -> str:
    return "".join(random.choices(chars, k=length))

def generate_date() -> str:
    return f"{random.randint(1, 12):02d}/{random.randint(1, 28):02d}/{random.randint(2020, 2025)}"

MOTHERBOARD_PREFIXES = {
    "1": "Gigabyte",
    "2": "MSI",
    "3": "Asus",
    "4": "Asrock",
    "5": "Generic",
}

def generate_realistic_serial(choice: str) -> str:
    prefix = MOTHERBOARD_PREFIXES.get(choice, "GEN")
    year = random.randint(18, 25)
    week = random.randint(1, 52)
    return f"{prefix[:3].upper()}{year:02d}{week:02d}{generate_serial(6)}"

def generate_product_id() -> str:
    rand = lambda count: "".join(random.choices(string.digits, k=count))
    rand_alnum = lambda count: "".join(random.choices(string.ascii_uppercase + string.digits, k=count))
    return f"00{rand(3)}-{rand(5)}-{rand(5)}-{rand_alnum(5)}"

def generate_guid() -> str:
    return str(uuid4()).upper()

def generate_computer_name() -> str:
    return "DESKTOP-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=7))

def run_command_util(command: str, *, shell: bool = True, cwd: Optional[str] = None) -> Tuple[bool, str]:
    if not is_windows():
        return False, "Windows only"
    kwargs = {
        "shell": shell,
        "capture_output": True,
        "text": True,
        "cwd": cwd,
        "check": False,
    }
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    completed = subprocess.run(command, **kwargs)
    success = completed.returncode == 0
    output = completed.stdout.strip() or completed.stderr.strip()
    return success, output

def run_cleaner_command(command: str) -> bool:
    success, _ = run_command_util(command)
    return success

COMMON_CLEANUP_COMMANDS = [
    'RMDIR /S /Q "%LOCALAPPDATA%\\DigitalEntitlements"',
    'RMDIR /S /Q "%USERPROFILE%\\AppData\\Roaming\\DigitalEntitlements"',
    'RMDIR /S /Q "%PROGRAMDATA%\\Microsoft\\Diagnosis"',
    'powershell -Command "Get-ChildItem -Path $env:TEMP -Force -Recurse -ErrorAction SilentlyContinue | Remove-Item -Force -Recurse -ErrorAction SilentlyContinue"',
    'powershell -Command "Get-ChildItem -Path $env:LOCALAPPDATA\\Temp -Force -Recurse -ErrorAction SilentlyContinue | Remove-Item -Force -Recurse -ErrorAction SilentlyContinue"',
    'ipconfig /flushdns',
    'netsh winsock reset',
    'netsh int ip reset',
]

def run_common_cleanup() -> None:
    for command in COMMON_CLEANUP_COMMANDS:
        run_cleaner_command(command)

def set_registry_value(path: str, name: str, value: str, reg_type: str = "REG_SZ") -> bool:
    command = f'reg add "{path}" /v {name} /t {reg_type} /d "{value}" /f'
    success, message = run_command_util(command)
    return success

def get_available_drives() -> List[str]:
    if not is_windows():
        return []
    drives = []
    bitmask = ctypes.windll.kernel32.GetLogicalDrives()
    for i, letter in enumerate(string.ascii_uppercase):
        if bitmask & (1 << i):
            drives.append(f"{letter}:/")
    return drives

def change_product_id(reg_key: str = r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows NT\CurrentVersion") -> Tuple[bool, str]:
    new_id = generate_product_id()
    if set_registry_value(reg_key, "ProductId", new_id):
        return True, f"Product ID updated to {new_id}"
    return False, "Failed to update Product ID"

def spoof_machine_guid() -> Tuple[bool, str]:
    new_guid = generate_guid()
    if set_registry_value(r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Cryptography", "MachineGuid", new_guid):
        return True, f"Machine GUID refreshed: {new_guid}"
    return False, "Failed to update Machine GUID"

def spoof_smbios_uuid() -> Tuple[bool, str]:
    new_uuid = generate_guid()
    command = (
        "powershell -Command "
        f"\"New-Item -Path 'HKLM:HARDWARE\\DESCRIPTION\\System\\BIOS' -Force | Out-Null; "
        f"Set-ItemProperty -Path 'HKLM:HARDWARE\\DESCRIPTION\\System\\BIOS' -Name 'SystemManufacturer' -Value 'DreamSpoof'; "
        f"Set-ItemProperty -Path 'HKLM:HARDWARE\\DESCRIPTION\\System\\BIOS' -Name 'SystemProductName' -Value '{generate_computer_name()}'; "
        f"Set-ItemProperty -Path 'HKLM:HARDWARE\\DESCRIPTION\\System\\BIOS' -Name 'SystemVersion' -Value '{generate_realistic_serial('5')}'; "
        f"Set-ItemProperty -Path 'HKLM:HARDWARE\\DESCRIPTION\\System\\BIOS' -Name 'SystemUUID' -Value '{new_uuid}'\""
    )
    success, message = run_command_util(command)
    set_registry_value(r"HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\SystemInformation", "ComputerHardwareId", new_uuid)
    if success:
        return True, f"SMBIOS UUID updated to {new_uuid}"
    return False, f"Could not update SMBIOS UUID: {message}"

WINDOWS_OWNER_NAMES = ["Chris", "Alex", "Taylor", "Jordan", "Casey", "Morgan"]
WINDOWS_ORG_NAMES = ["HomeUser", "Freelance", "Contoso", "Fabricam", "Tailwind Traders", "Northwind"]

def spoof_registered_owner() -> Tuple[bool, str]:
    owner = random.choice(WINDOWS_OWNER_NAMES) + str(random.randint(10, 99))
    org = random.choice(WINDOWS_ORG_NAMES)
    set_registry_value(r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows NT\CurrentVersion", "RegisteredOwner", owner)
    set_registry_value(r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows NT\CurrentVersion", "RegisteredOrganization", org)
    return True, f"Registered owner set to {owner} / {org}"

def change_computer_name(new_name: Optional[str] = None) -> Tuple[bool, str]:
    target_name = new_name or generate_computer_name()
    command = f"powershell -Command \"Rename-Computer -NewName '{target_name}' -Force -PassThru | Out-Null\""
    success, message = run_command_util(command)
    if success:
        return True, f"Computer name queued for change to {target_name}. Reboot required"
    return False, f"Failed to rename computer: {message}"

def get_mac_address(adapter_name: str) -> Optional[str]:
    success, output = run_command_util(f'getmac /v /fo csv | findstr /i "{adapter_name}"')
    if not success:
        return None
    match = re.search(r"(([0-9A-F]{2}[-:]){5}[0-9A-F]{2})", output.upper())
    return match.group(1) if match else None

def _has_tpm() -> bool:
    if not is_windows():
        return False
    command = (
        "powershell -Command "
        "\"try { $tpm = Get-Tpm -ErrorAction Stop; if ($tpm.TpmPresent) { exit 0 } else { exit 2 } } "
        "catch { exit 1 }\""
    )
    success, _ = run_command_util(command)
    return success

CLEANER_COMMANDS = {
    "Valorant": [
        'taskkill /F /IM Valorant.exe',
        'taskkill /F /IM RiotClientServices.exe',
        'taskkill /F /IM VanguardTray.exe',
        'taskkill /F /IM vgtray.exe',
        'sc stop "vanguard"',
        'sc delete "vanguard"',
        'RMDIR /S /Q "%PROGRAMFILES%\\Riot Vanguard"',
        'RMDIR /S /Q "%PROGRAMFILES%\\Riot Games"',
        'RMDIR /S /Q "%PROGRAMDATA%\\Riot Games"',
        'RMDIR /S /Q "%LOCALAPPDATA%\\Riot Games"',
        'DEL /F /Q "%PROGRAMDATA%\\Riot Games\\metadata"',
        'reg delete "HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Services\\vgk" /f',
        'reg delete "HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Services\\Vanguard" /f',
        'reg delete "HKEY_LOCAL_MACHINE\\SOFTWARE\\Riot Games" /f',
        'reg delete "HKEY_CURRENT_USER\\SOFTWARE\\Riot Games" /f',
        'ipconfig /flushdns',
        'netsh winsock reset',
        'netsh int ip reset',
    ],
    "Rust": [
        'RMDIR /S /Q "%APPDATA%\\EasyAntiCheat"',
        'RMDIR /S /Q "%LOCALAPPDATA%\\Facepunch Studios"',
    ],
    "Fortnite": [
        'taskkill /f /im FortniteClient-Win64-Shipping.exe',
        'taskkill /f /im FortniteClient-Win64-Shipping_BE.exe',
        'taskkill /f /im FortniteClient-Win64-Shipping_EAC.exe',
        'taskkill /f /im FortniteLauncher.exe',
        'taskkill /f /im EpicGamesLauncher.exe',
        'taskkill /f /im EasyAntiCheat.exe',
        'taskkill /f /im BEService.exe',
        'taskkill /f /im BattleEye.exe',
        'taskkill /f /im smartscreen.exe',
        'taskkill /f /im Agent.exe',
        'taskkill /f /im Client.exe',
        'sc stop EasyAntiCheat',
        'sc stop BEService',
        'RMDIR /S /Q "%LOCALAPPDATA%\\FortniteGame"',
        'RMDIR /S /Q "%LOCALAPPDATA%\\EpicGamesLauncher"',
        'RMDIR /S /Q "%LOCALAPPDATA%\\UnrealEngine"',
        'RMDIR /S /Q "%LOCALAPPDATA%\\UnrealEngineLauncher"',
        'RMDIR /S /Q "%APPDATA%\\EasyAntiCheat"',
        'RMDIR /S /Q "%PROGRAMFILES%\\Epic Games\\Fortnite\\FortniteGame\\PersistentDownloadDir"',
        'RMDIR /S /Q "%PROGRAMDATA%\\Epic"',
        'RMDIR /S /Q "%PROGRAMDATA%\\Microsoft\\Diagnosis"',
        'RMDIR /S /Q "%PROGRAMDATA%\\Microsoft\\Windows\\WER\\Temp"',
        'RMDIR /S /Q "%PROGRAMDATA%\\Microsoft\\DataMart\\PaidWiFi"',
        'RMDIR /S /Q "%LOCALAPPDATA%\\DigitalEntitlements"',
        'RMDIR /S /Q "%USERPROFILE%\\AppData\\Roaming\\DigitalEntitlements"',
        'RMDIR /S /Q "%LOCALAPPDATA%\\Microsoft\\Windows\\WebCache"',
        'RMDIR /S /Q "%LOCALAPPDATA%\\Microsoft\\Feeds"',
        'RMDIR /S /Q "%LOCALAPPDATA%\\Microsoft\\Windows\\History"',
        'RMDIR /S /Q "%LOCALAPPDATA%\\Microsoft\\Windows\\INetCache"',
        'RMDIR /S /Q "%LOCALAPPDATA%\\Microsoft\\Windows\\CloudStore"',
        'DEL /F /Q "%LOCALAPPDATA%\\FortniteGame\\Saved\\Logs\\*.*"',
        'DEL /F /Q "%LOCALAPPDATA%\\FortniteGame\\Saved\\Config\\WindowsClient\\*.*"',
        'DEL /F /Q "%LOCALAPPDATA%\\FortniteGame\\Saved\\LMS\\*.*"',
        'DEL /F /Q "%LOCALAPPDATA%\\FortniteGame\\Saved\\Cloud\\*.*"',
        'DEL /F /Q "%LOCALAPPDATA%\\FortniteGame\\Saved\\Demos\\*.*"',
        'DEL /F /Q "%LOCALAPPDATA%\\EpicGamesLauncher\\Saved\\Logs\\*.*"',
        'DEL /F /Q "%LOCALAPPDATA%\\EpicGamesLauncher\\Saved\\webcache\\*.*"',
        'DEL /F /Q "%APPDATA%\\Microsoft\\Windows\\Recent\\*.*"',
        'DEL /F /Q "%WINDIR%\\Prefetch\\FORTNITE*.pf"',
        'DEL /F /Q "%PROGRAMDATA%\\Microsoft\\Windows\\WER\\ReportQueue\\*.*"',
        'reg delete "HKEY_CURRENT_USER\\Software\\Epic Games" /f',
        'reg delete "HKEY_LOCAL_MACHINE\\Software\\Epic Games" /f',
        'reg delete "HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\Shell\\Bags" /f',
        'reg delete "HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\Shell\\BagMRU" /f',
        'reg delete "HKEY_CURRENT_USER\\Software\\Microsoft\\Windows NT\\CurrentVersion\\AppCompatFlags\\Compatibility Assistant\\Store" /f',
        'reg delete "HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\ComDlg32\\OpenSavePidlMRU" /f',
        'reg delete "HKEY_LOCAL_MACHINE\\HARDWARE\\DESCRIPTION\\System\\BIOS" /v SystemManufacturer /f',
        'reg delete "HKEY_LOCAL_MACHINE\\HARDWARE\\DESCRIPTION\\System\\BIOS" /v SystemProductName /f',
        'reg delete "HKEY_LOCAL_MACHINE\\HARDWARE\\DESCRIPTION\\System\\BIOS" /v BIOSReleaseDate /f',
        'ipconfig /flushdns',
        'netsh winsock reset',
        'netsh int ip reset',
        'netsh advfirewall reset',
    ],
    "Apex": [
        'RMDIR /S /Q "%APPDATA%\\EasyAntiCheat"',
        'RMDIR /S /Q "%LOCALAPPDATA%\\Apex Legends"',
    ],
    "FiveM": [
        'taskkill /F /IM FiveM.exe',
        'RMDIR /S /Q "%LOCALAPPDATA%\\FiveM"',
        'RMDIR /S /Q "%APPDATA%\\CitizenFX"',
        'RMDIR /S /Q "%LOCALAPPDATA%\\FiveM\\FiveM.app\\data\\cache"',
        'RMDIR /S /Q "%LOCALAPPDATA%\\FiveM\\FiveM.app\\logs"',
        'RMDIR /S /Q "%LOCALAPPDATA%\\DigitalEntitlements"',
        'RMDIR /S /Q "%USERPROFILE%\\AppData\\Roaming\\DigitalEntitlements"',
    ],
}


def get_system_info():
    """Récupère toutes les informations système avec PowerShell et WMIC"""
    info = {}

    try:
        info['hwid'] = get_hwid()
    except:
        info['hwid'] = "N/A"

    try:
        cmd = "powershell -Command \"Get-WmiObject Win32_BaseBoard | Select-Object Manufacturer, Product | Format-List\""
        success, output = run_command_util(cmd)
        if success:
            lines = output.splitlines()
            manufacturer = "N/A"
            product = "N/A"
            for line in lines:
                if "Manufacturer" in line:
                    manufacturer = line.split(":")[-1].strip()
                elif "Product" in line:
                    product = line.split(":")[-1].strip()
            info['motherboard'] = f"{manufacturer} {product}".strip()
        else:
            raise Exception()
    except:
        try:
            success, mb_manu = run_command_util("wmic baseboard get manufacturer")
            success2, mb_prod = run_command_util("wmic baseboard get product")
            mb_lines1 = [l.strip() for l in mb_manu.splitlines() if l.strip() and "Manufacturer" not in l]
            mb_lines2 = [l.strip() for l in mb_prod.splitlines() if l.strip() and "Product" not in l]
            info['motherboard'] = f"{mb_lines1[0] if mb_lines1 else 'N/A'} {mb_lines2[0] if mb_lines2 else ''}".strip()
        except:
            info['motherboard'] = "N/A"

    try:
        cmd = "powershell -Command \"Get-WmiObject Win32_Processor | Select-Object -First 1 Name | Format-List\""
        success, output = run_command_util(cmd)
        if success:
            for line in output.splitlines():
                if "Name" in line:
                    info['cpu'] = line.split(":")[-1].strip()
                    break
        else:
            raise Exception()
    except:
        try:
            success, cpu_output = run_command_util("wmic cpu get name")
            cpu_lines = [l.strip() for l in cpu_output.splitlines() if l.strip() and "Name" not in l]
            info['cpu'] = cpu_lines[0] if cpu_lines else "N/A"
        except:
            info['cpu'] = "N/A"

    try:
        cmd = "powershell -Command \"Get-NetAdapter | Where-Object {$_.Status -eq 'Up'} | Select-Object -First 1 InterfaceDescription | Format-List\""
        success, output = run_command_util(cmd)
        if success:
            for line in output.splitlines():
                if "InterfaceDescription" in line:
                    info['network'] = line.split(":")[-1].strip()
                    break
        else:
            raise Exception()
    except:
        try:
            success, net_output = run_command_util("wmic nic where \"NetEnabled=true\" get name")
            net_lines = [l.strip() for l in net_output.splitlines() if l.strip() and "Name" not in l]
            info['network'] = net_lines[0] if net_lines else "N/A"
        except:
            info['network'] = "N/A"

    try:
        cmd = "powershell -Command \"Get-NetAdapter | Where-Object {$_.Status -eq 'Up'} | Select-Object -First 1 MacAddress | Format-List\""
        success, output = run_command_util(cmd)
        if success:
            for line in output.splitlines():
                if "MacAddress" in line:
                    info['mac'] = line.split(":")[-1].strip()
                    break
        else:
            raise Exception()
    except:
        try:
            success, mac_output = run_command_util("getmac /fo csv /nh")
            if success and mac_output:
                parts = mac_output.splitlines()[0].split(',')
                info['mac'] = parts[1].strip('"') if len(parts) >= 2 else "N/A"
            else:
                info['mac'] = "N/A"
        except:
            info['mac'] = "N/A"

    try:
        info['drives'] = str(len(get_available_drives()))
    except:
        info['drives'] = "N/A"

    try:
        success, pid_output = run_command_util('reg query "HKLM\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion" /v ProductId')
        for line in pid_output.splitlines():
            if "ProductId" in line and "REG_SZ" in line:
                info['product_id'] = line.split("REG_SZ")[-1].strip()
                break
        else:
            info['product_id'] = "N/A"
    except:
        info['product_id'] = "N/A"

    try:
        success, guid_output = run_command_util('reg query "HKLM\\SOFTWARE\\Microsoft\\Cryptography" /v MachineGuid')
        for line in guid_output.splitlines():
            if "MachineGuid" in line and "REG_SZ" in line:
                info['machine_guid'] = line.split("REG_SZ")[-1].strip()
                break
        else:
            info['machine_guid'] = "N/A"
    except:
        info['machine_guid'] = "N/A"

    try:
        info['tpm'] = "Activé ✓" if _has_tpm() else "Désactivé ✗"
    except:
        info['tpm'] = "N/A"

    try:
        info['admin'] = "Oui ✓" if is_admin() else "Non ✗"
    except:
        info['admin'] = "N/A"

    return info


class VerseV4SpooferGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Sn Spoof")
        self.root.geometry("950x750")
        self.root.resizable(False, False)
        self.root.attributes('-alpha', 0)
        self.center_window()

        self.is_logged_in = False
        self.current_tab = "device"
        self.active_buttons = []

        # Colors
        self.BG_COLOR = "#0f0f23"
        self.FG_COLOR = "#ffffff"
        self.PRIMARY_COLOR = "#8b5cf6"
        self.SECONDARY_COLOR = "#3b82f6"
        self.SURFACE_COLOR = "#1a1a2e"
        self.BORDER_COLOR = "#2a2a3e"
        self.TEXT_SECONDARY = "#9ca3af"

        self.setup_styles()

        if not is_admin():
            messagebox.showwarning(
                "Avertissement Admin",
                "Ce programme nécessite des privilèges administrateur.\nCertaines fonctionnalités peuvent ne pas fonctionner."
            )

        self.create_login_screen()
        self.update_clock()
        self.fade_in()

    def fade_in(self, alpha=0):
        if alpha < 1:
            alpha += 0.05
            self.root.attributes('-alpha', alpha)
            self.root.after(15, lambda: self.fade_in(alpha))

    def setup_styles(self):
        self.style = ttk.Style()
        self.style.theme_use('clam')

        # General widget styling
        self.style.configure('.', background=self.BG_COLOR, foreground=self.FG_COLOR, font=('Segoe UI', 10))
        self.style.configure('TFrame', background=self.BG_COLOR)
        self.style.configure('TLabel', background=self.BG_COLOR, foreground=self.FG_COLOR, font=('Segoe UI', 10))
        self.style.configure('Header.TLabel', font=('Segoe UI', 28, 'bold'), foreground=self.PRIMARY_COLOR)
        self.style.configure('Title.TLabel', font=('Segoe UI', 32, 'bold'))
        self.style.configure('Accent.TLabel', foreground=self.PRIMARY_COLOR)

        # Button styling
        self.style.configure('TButton', font=('Segoe UI', 12, 'bold'), relief='flat', borderwidth=0, padding=(20, 10))
        self.style.map('TButton',
            background=[('active', '#7c4ee4'), ('!disabled', self.PRIMARY_COLOR)],
            foreground=[('!disabled', self.FG_COLOR)]
        )
        self.style.configure('Secondary.TButton', background=self.SECONDARY_COLOR)
        self.style.map('Secondary.TButton',
            background=[('active', '#2563eb'), ('!disabled', self.SECONDARY_COLOR)],
        )
        self.style.configure('TButton.disabled', background='#555', foreground='#aaa')

        # Entry styling
        self.style.configure('TEntry', fieldbackground=self.SURFACE_COLOR, foreground=self.FG_COLOR,
                             insertcolor=self.FG_COLOR, bordercolor=self.BORDER_COLOR, lightcolor=self.BORDER_COLOR, darkcolor=self.BORDER_COLOR,
                             borderwidth=2, relief='flat', padding=10)
        self.style.map('TEntry',
            bordercolor=[('focus', self.PRIMARY_COLOR)],
            relief=[('focus', 'solid')]
        )

        # ScrolledText theming
        self.root.option_add('*TScrollbar*background', self.SURFACE_COLOR)
        self.root.option_add('*TScrollbar*troughColor', self.BG_COLOR)
        self.root.option_add('*TScrollbar*thumbColor', self.BORDER_COLOR)


    def center_window(self):
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f'{width}x{height}+{x}+{y}')

    def update_clock(self):
        if hasattr(self, 'clock_label') and self.clock_label.winfo_exists():
            current_time = datetime.datetime.now().strftime("%d/%m - %H:%M")
            self.clock_label.config(text=current_time)
        self.root.after(1000, self.update_clock)

    def on_enter(self, event):
        if 'disabled' not in event.widget.state():
            event.widget.lift()

    def on_leave(self, event):
        if 'disabled' not in event.widget.state():
            event.widget.lower()

    def create_login_screen(self):
        self.login_frame = ttk.Frame(self.root, style='TFrame')
        self.login_frame.pack(fill="both", expand=True)

        header_frame = ttk.Frame(self.login_frame, style='TFrame')
        header_frame.pack(fill="x", padx=20, pady=20)

        ttk.Label(header_frame, text="Sn", style='Header.TLabel').pack(side="left")

        right_frame = ttk.Frame(header_frame, style='TFrame')
        right_frame.pack(side="right")

        self.clock_label = ttk.Label(right_frame, text="", style='TLabel', font=('Segoe UI', 10))
        self.clock_label.pack(side="left", padx=10)

        close_btn = ttk.Label(right_frame, text="✕", style='TLabel', font=('Arial', 16), cursor="hand2")
        close_btn.pack(side="left")
        close_btn.bind("<Button-1>", lambda e: self.root.destroy())

        center_frame = ttk.Frame(self.login_frame, style='TFrame')
        center_frame.pack(expand=True)

        title_frame = ttk.Frame(center_frame, style='TFrame')
        title_frame.pack(pady=(0, 40))

        ttk.Label(title_frame, text="SN ", style='Title.TLabel').pack(side="left")
        ttk.Label(title_frame, text="SPOOF", style='Title.TLabel Accent.TLabel').pack(side="left")
        ttk.Label(title_frame, text=" LOGIN", style='Title.TLabel').pack(side="left")

        self.license_entry = ttk.Entry(center_frame, font=("Segoe UI", 13), width=40, justify="center", style='TEntry')
        self.license_entry.pack(pady=15, ipady=5)
        self.license_entry.insert(0, "Entrez votre clé...")
        self.license_entry.bind("<FocusIn>", lambda e: self.license_entry.delete(0, tk.END) if self.license_entry.get() == "Entrez votre clé..." else None)
        self.license_entry.bind("<FocusOut>", lambda e: self.license_entry.insert(0, "Entrez votre clé...") if not self.license_entry.get() else None)

        login_btn = ttk.Button(center_frame, text="LOGIN", command=self.login, style='TButton', width=32)
        login_btn.pack(pady=15, ipady=5)
        login_btn.bind("<Enter>", self.on_enter)
        login_btn.bind("<Leave>", self.on_leave)

        ttk.Label(self.login_frame, text="Build: V4.63", font=("Segoe UI", 9), foreground="#6b7280").pack(side="bottom", pady=20)

    def login(self):
        license = self.license_entry.get().strip().lower()
        if license == "gg synnox":
            self.is_logged_in = True
            self.login_frame.destroy()
            self.create_main_interface()
        else:
            self.license_entry.delete(0, tk.END)
            self.license_entry.insert(0, "Clé invalide!")
            self.style.configure('Invalid.TEntry', fieldbackground='#3f1a1a', bordercolor='#ef4444')
            self.license_entry.config(style='Invalid.TEntry')
            self.root.after(1000, lambda: [self.license_entry.delete(0, tk.END), self.license_entry.config(style='TEntry')])

    def create_main_interface(self):
        self.main_frame = ttk.Frame(self.root, style='TFrame')
        self.main_frame.pack(fill="both", expand=True)

        header = ttk.Frame(self.main_frame, style='Surface.TFrame', height=70)
        header.pack(fill="x")
        header.pack_propagate(False)
        self.style.configure('Surface.TFrame', background=self.SURFACE_COLOR)


        ttk.Label(header, text="Sn", font=("Segoe UI", 26, "bold"), foreground="#8b5cf6", background=self.SURFACE_COLOR).pack(side="left", padx=20)

        nav_frame = ttk.Frame(header, style='Surface.TFrame')
        nav_frame.pack(side="left", padx=30)

        self.nav_buttons = {}
        for tab_name, display_name in [("device", "Device"), ("spoofer", "Spoofer"), ("cleaner", "Cleaner")]:
            btn = ttk.Label(
                nav_frame, text=display_name, font=("Segoe UI", 12, "bold"),
                foreground="#8b5cf6" if tab_name == self.current_tab else "#6b7280",
                background=self.SURFACE_COLOR, cursor="hand2", padding=(15,0)
            )
            btn.pack(side="left")
            btn.bind("<Button-1>", lambda e, t=tab_name: self.switch_tab(t))
            self.nav_buttons[tab_name] = btn

        right_frame = ttk.Frame(header, style='Surface.TFrame')
        right_frame.pack(side="right", padx=20)

        self.clock_label = ttk.Label(right_frame, text="", font=("Segoe UI", 11), background=self.SURFACE_COLOR)
        self.clock_label.pack(side="left", padx=15)

        close_btn2 = ttk.Label(right_frame, text="✕", font=("Arial", 18), background=self.SURFACE_COLOR, cursor="hand2")
        close_btn2.pack(side="left")
        close_btn2.bind("<Button-1>", lambda e: self.root.destroy())

        container = ttk.Frame(self.main_frame, style='TFrame')
        container.pack(fill="both", expand=True)

        sidebar = ttk.Frame(container, style='Surface.TFrame', width=70)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        icons = [("🏠", "device"), ("⚙️", "spoofer"), ("🧹", "cleaner")]
        for icon, tab in icons:
            icon_label = ttk.Label(sidebar, text=icon, font=("Arial", 24), foreground="#8b5cf6", background=self.SURFACE_COLOR, cursor="hand2")
            icon_label.pack(pady=25)
            icon_label.bind("<Button-1>", lambda e, t=tab: self.switch_tab(t))

        self.content_frame = ttk.Frame(container, style='TFrame')
        self.content_frame.pack(side="left", fill="both", expand=True, padx=30, pady=20)

        self.show_device_tab()

    def switch_tab(self, tab):
        self.current_tab = tab
        for name, btn in self.nav_buttons.items():
            btn.config(foreground="#8b5cf6" if name == tab else "#6b7280")

        for widget in self.content_frame.winfo_children():
            widget.destroy()

        if tab == "device":
            self.show_device_tab()
        elif tab == "spoofer":
            self.show_spoofer_tab()
        elif tab == "cleaner":
            self.show_cleaner_tab()

    def show_device_tab(self):
        ttk.Label(
            self.content_frame, text="Informations Système",
            font=("Segoe UI", 22, "bold"), style='TLabel'
        ).pack(anchor="w", pady=(0, 25))

        info_container = ttk.Frame(self.content_frame, style='TFrame')
        info_container.pack(fill="both", expand=True)

        system_info = get_system_info()

        infos = [
            ("HWID", system_info.get('hwid', 'N/A')),
            ("Carte Mère", system_info.get('motherboard', 'N/A')),
            ("Processeur", system_info.get('cpu', 'N/A')),
            ("Carte Réseau", system_info.get('network', 'N/A')),
            ("MAC Address", system_info.get('mac', 'N/A')),
            ("Disques", system_info.get('drives', 'N/A')),
            ("Product ID", system_info.get('product_id', 'N/A')),
            ("Machine GUID", system_info.get('machine_guid', 'N/A')),
            ("TPM", system_info.get('tpm', 'N/A')),
            ("Admin", system_info.get('admin', 'N/A')),
        ]

        for i, (label, value) in enumerate(infos):
            row = i // 2
            col = i % 2

            box = ttk.Frame(info_container, style='Card.TFrame', padding=20)
            box.grid(row=row, column=col, padx=10, pady=10, sticky="ew")
            self.style.configure('Card.TFrame', background=self.SURFACE_COLOR, relief='solid', borderwidth=1, bordercolor=self.BORDER_COLOR)

            ttk.Label(box, text=label, font=("Segoe UI", 10), foreground="#9ca3af", background=self.SURFACE_COLOR).pack(anchor="w")

            value_text = value if len(str(value)) < 50 else str(value)[:47] + "..."
            ttk.Label(box, text=value_text, font=("Segoe UI", 10, "bold"), background=self.SURFACE_COLOR, wraplength=300).pack(anchor="w", pady=(5,0))

        info_container.grid_columnconfigure(0, weight=1)
        info_container.grid_columnconfigure(1, weight=1)

    def show_spoofer_tab(self):
        log_frame = ttk.Frame(self.content_frame, style='Card.TFrame')
        log_frame.pack(fill="both", expand=True, pady=(0, 20))

        if hasattr(self, 'log_text'):
            del self.log_text

        self.log_text = scrolledtext.ScrolledText(
            log_frame, font=("Consolas", 10), bg="#0f0f23", fg="#10b981",
            relief="flat", height=15, wrap=tk.WORD, state="disabled",
            insertbackground="#10b981", borderwidth=0, highlightthickness=0
        )
        self.log_text.pack(fill="both", expand=True, padx=5, pady=5)

        self.add_log("Système initialisé", "success")
        self.add_log("En attente d'opérations de spoofing", "info")

        btn_frame = ttk.Frame(self.content_frame, style='TFrame')
        btn_frame.pack(fill="x")

        self.active_buttons = []

        machine_spoof_btn = ttk.Button(btn_frame, text="MACHINE SPOOF", command=self.execute_machine_spoof, style='TButton')
        machine_spoof_btn.pack(fill="x", pady=5, ipady=5)
        machine_spoof_btn.bind("<Enter>", self.on_enter)
        machine_spoof_btn.bind("<Leave>", self.on_leave)
        self.active_buttons.append(machine_spoof_btn)

        row1 = ttk.Frame(btn_frame, style='TFrame')
        row1.pack(fill="x", pady=5)
        row1.columnconfigure((0,1), weight=1)

        mac_spoof_btn = ttk.Button(row1, text="MAC SPOOF", command=self.execute_mac_spoof, style='Secondary.TButton')
        mac_spoof_btn.grid(row=0, column=0, sticky='ew', padx=(0,5))
        mac_spoof_btn.bind("<Enter>", self.on_enter)
        mac_spoof_btn.bind("<Leave>", self.on_leave)
        self.active_buttons.append(mac_spoof_btn)

        disk_spoof_btn = ttk.Button(row1, text="DISK SPOOF", command=self.execute_disk_spoof, style='Secondary.TButton')
        disk_spoof_btn.grid(row=0, column=1, sticky='ew', padx=(5,0))
        disk_spoof_btn.bind("<Enter>", self.on_enter)
        disk_spoof_btn.bind("<Leave>", self.on_leave)
        self.active_buttons.append(disk_spoof_btn)

        row2 = ttk.Frame(btn_frame, style='TFrame')
        row2.pack(fill="x", pady=5)
        row2.columnconfigure((0,1), weight=1)

        tpm_spoof_btn = ttk.Button(row2, text="TPM SPOOF", command=self.execute_tpm_spoof, style='Secondary.TButton')
        tpm_spoof_btn.grid(row=0, column=0, sticky='ew', padx=(0,5))
        tpm_spoof_btn.bind("<Enter>", self.on_enter)
        tpm_spoof_btn.bind("<Leave>", self.on_leave)
        self.active_buttons.append(tpm_spoof_btn)

        spoof_all_btn = ttk.Button(row2, text="SPOOF EVERYTHING", command=self.execute_spoof_everything, style='Secondary.TButton')
        spoof_all_btn.grid(row=0, column=1, sticky='ew', padx=(5,0))
        spoof_all_btn.bind("<Enter>", self.on_enter)
        spoof_all_btn.bind("<Leave>", self.on_leave)
        self.active_buttons.append(spoof_all_btn)

    def show_cleaner_tab(self):
        ttk.Label(
            self.content_frame, text="Nettoyage de Jeux",
            font=("Segoe UI", 22, "bold"), style='TLabel'
        ).pack(anchor="w", pady=(0, 25))

        games = ["Valorant", "Rust", "Fortnite", "Apex", "FiveM"]

        self.active_buttons = []
        for game in games:
            btn = ttk.Button(
                self.content_frame, text=f"Nettoyer {game.upper()}",
                style='Secondary.TButton',
                command=lambda g=game: self.execute_cleaner(g)
            )
            btn.pack(fill="x", pady=5, ipady=5)
            btn.bind("<Enter>", self.on_enter)
            btn.bind("<Leave>", self.on_leave)
            self.active_buttons.append(btn)

    def add_log(self, message, log_type="info"):
        if not hasattr(self, 'log_text') or not self.log_text.winfo_exists():
            return

        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        colors = {"info": "#3b82f6", "success": "#10b981", "warning": "#f59e0b", "error": "#ef4444"}

        try:
            self.log_text.config(state="normal")
            self.log_text.insert(tk.END, f"[{timestamp}] ", "timestamp")
            self.log_text.insert(tk.END, f"{message}\n", log_type)
            self.log_text.tag_config("timestamp", foreground="#9ca3af")
            self.log_text.tag_config(log_type, foreground=colors.get(log_type, "#ffffff"))
            self.log_text.see(tk.END)
            self.log_text.config(state="disabled")
        except tk.TclError:
            pass

    def run_async(self, func, on_complete=None):
        def wrapper():
            try:
                self.toggle_buttons('disabled')
                func()
            except Exception as e:
                self.add_log(f"Erreur: {str(e)}", "error")
            finally:
                self.toggle_buttons('!disabled')
                if on_complete:
                    on_complete()
        thread = threading.Thread(target=wrapper, daemon=True)
        thread.start()

    def toggle_buttons(self, state):
        for btn in self.active_buttons:
            if btn.winfo_exists():
                btn.state([state])

    def execute_machine_spoof(self):
        def task():
            self.add_log("Démarrage du Machine Spoof...", "info")

            serial = generate_realistic_serial("5")
            self.add_log(f"Série générée: {serial}", "info")

            success, msg = change_product_id()
            self.add_log(msg, "success" if success else "error")

            success, msg = spoof_machine_guid()
            self.add_log(msg, "success" if success else "error")

            success, msg = spoof_smbios_uuid()
            self.add_log(msg, "success" if success else "error")

            success, msg = spoof_registered_owner()
            self.add_log(msg, "success" if success else "error")

            success, msg = change_computer_name()
            self.add_log(msg, "success" if success else "error")

            self.add_log("Machine Spoof terminé! Redémarrage recommandé.", "success")

        self.run_async(task)

    def execute_mac_spoof(self):
        def task():
            self.add_log("Démarrage du MAC Spoof...", "info")
            success, output = run_command_util("getmac /v /fo csv")

            if not success:
                self.add_log("Impossible d'obtenir les adaptateurs réseau", "error")
                return

            reader = csv.DictReader(output.splitlines())
            adapter_name = None
            for row in reader:
                if row.get("Transport Name", "").lower() == "media disconnected":
                    continue
                adapter_name = row.get("Connection Name") or row.get("Connection Name ")
                if adapter_name:
                    break

            if not adapter_name:
                self.add_log("Aucun adaptateur actif trouvé", "error")
                return

            new_mac = generate_serial(12, chars="0123456789ABCDEF")
            self.add_log(f"Nouvelle MAC: {new_mac}", "info")

            command = (
                "powershell -Command "
                f"\"Set-NetAdapterAdvancedProperty -Name '{adapter_name}' -RegistryKeyword 'NetworkAddress' "
                f"-RegistryValue '{new_mac}' -NoRestart; Restart-NetAdapter -Name '{adapter_name}'\""
            )
            success, message = run_command_util(command)

            if success:
                self.add_log(f"MAC address mise à jour: {new_mac}", "success")
            else:
                self.add_log(f"Échec: {message}", "error")

        self.run_async(task)

    def execute_disk_spoof(self):
        def task():
            self.add_log("Démarrage du Disk Spoof...", "info")
            allowed_prefixes = tuple(f"{letter}:" for letter in "CDEFGH")
            drives = [drive for drive in get_available_drives() if drive.upper().startswith(allowed_prefixes)]

            if not drives:
                self.add_log("Aucun disque trouvé", "error")
                return

            for drive in drives:
                new_serial = generate_serial(8, chars="0123456789ABCDEF")
                self.add_log(f"Spoofing {drive} -> {new_serial}", "info")
                command = (
                    "powershell -Command "
                    f"\"New-Item -Path 'HKLM:SOFTWARE\\OneClickSpoofer' -Force | Out-Null; "
                    f"New-Item -Path 'HKLM:SOFTWARE\\OneClickSpoofer\\{drive[0]}' -Force | Out-Null; "
                    f"New-ItemProperty -Path 'HKLM:SOFTWARE\\OneClickSpoofer\\{drive[0]}' -Name Serial -Value '{new_serial}' -Force | Out-Null\""
                )
                success, message = run_command_util(command)

                if success:
                    self.add_log(f"Disque {drive} spoofé: {new_serial}", "success")
                else:
                    self.add_log(f"Erreur {drive}: {message}", "warning")

            self.add_log("Disk Spoof terminé!", "success")

        self.run_async(task)

    def execute_tpm_spoof(self):
        def task():
            self.add_log("Démarrage du TPM Spoof...", "info")

            if not _has_tpm():
                self.add_log("TPM non détecté ou non compatible", "warning")
                return

            commands = [
                "powershell -Command \"Clear-Tpm\"",
                "powershell -Command \"Disable-TpmAutoProvisioning\"",
            ]

            for cmd in commands:
                success, message = run_command_util(cmd)
                if not success:
                    self.add_log(f"Commande échouée: {message}", "warning")

            self.add_log("TPM Spoof terminé. Redémarrage recommandé.", "success")

        self.run_async(task)

    def execute_spoof_everything(self):
        def task():
            self.add_log("=== SPOOF EVERYTHING DÉMARRÉ ===", "warning")
            self.add_log("", "info")

            self.add_log("1/4 - Machine Spoof...", "info")
            serial = generate_realistic_serial("5")
            change_product_id()
            spoof_machine_guid()
            spoof_smbios_uuid()
            spoof_registered_owner()
            change_computer_name()
            self.add_log("Machine Spoof OK", "success")
            time.sleep(0.5)

            self.add_log("2/4 - MAC Spoof...", "info")
            success, output = run_command_util("getmac /v /fo csv")
            if success:
                reader = csv.DictReader(output.splitlines())
                for row in reader:
                    if row.get("Transport Name", "").lower() != "media disconnected":
                        adapter_name = row.get("Connection Name") or row.get("Connection Name ")
                        if adapter_name:
                            new_mac = generate_serial(12, chars="0123456789ABCDEF")
                            command = (
                                "powershell -Command "
                                f"\"Set-NetAdapterAdvancedProperty -Name '{adapter_name}' -RegistryKeyword 'NetworkAddress' "
                                f"-RegistryValue '{new_mac}' -NoRestart; Restart-NetAdapter -Name '{adapter_name}'\""
                            )
                            run_command_util(command)
                            break
            self.add_log("MAC Spoof OK", "success")
            time.sleep(0.5)

            self.add_log("3/4 - Disk Spoof...", "info")
            allowed_prefixes = tuple(f"{letter}:" for letter in "CDEFGH")
            drives = [drive for drive in get_available_drives() if drive.upper().startswith(allowed_prefixes)]
            for drive in drives:
                new_serial = generate_serial(8, chars="0123456789ABCDEF")
                command = (
                    "powershell -Command "
                    f"\"New-Item -Path 'HKLM:SOFTWARE\\OneClickSpoofer' -Force | Out-Null; "
                    f"New-Item -Path 'HKLM:SOFTWARE\\OneClickSpoofer\\{drive[0]}' -Force | Out-Null; "
                    f"New-ItemProperty -Path 'HKLM:SOFTWARE\\OneClickSpoofer\\{drive[0]}' -Name Serial -Value '{new_serial}' -Force | Out-Null\""
                )
                run_command_util(command)
            self.add_log("Disk Spoof OK", "success")
            time.sleep(0.5)

            self.add_log("4/4 - TPM Spoof...", "info")
            if _has_tpm():
                run_command_util("powershell -Command \"Clear-Tpm\"")
                run_command_util("powershell -Command \"Disable-TpmAutoProvisioning\"")
            self.add_log("TPM Spoof OK", "success")

            self.add_log("", "info")
            self.add_log("=== TOUS LES SPOOFS TERMINÉS ===", "success")
            self.add_log("REDÉMARREZ VOTRE PC MAINTENANT!", "warning")

        self.run_async(task)

    def execute_cleaner(self, game):
        def task():
            self.add_log(f"Démarrage du nettoyage {game.upper()}...", "info")

            commands = CLEANER_COMMANDS.get(game, [])
            total = len(commands) + len(COMMON_CLEANUP_COMMANDS)
            current = 0

            for command in commands:
                current += 1
                self.add_log(f"[{current}/{total}] Exécution commande...", "info")
                run_cleaner_command(command)
                time.sleep(0.1)

            self.add_log("Nettoyage commun en cours...", "info")
            for command in COMMON_CLEANUP_COMMANDS:
                current += 1
                self.add_log(f"[{current}/{total}] Nettoyage système...", "info")
                run_cleaner_command(command)
                time.sleep(0.1)

            self.add_log(f"Nettoyage {game.upper()} terminé!", "success")
            self.add_log("Redémarrage recommandé.", "warning")

        self.run_async(task)

def main():
    root = tk.Tk()
    app = VerseV4SpooferGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()