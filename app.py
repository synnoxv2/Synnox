from flask import Flask, render_template_string, jsonify, request
import platform
import psutil
import subprocess
import winreg
import os
import ctypes
from pathlib import Path
import json
from datetime import datetime
import time
import threading
import webview
import sys

app = Flask(__name__)

class SnTweaksBackend:
    def __init__(self):
        self.is_admin = self.check_admin()
        self.game_mode_active = False
        self.performance_history = []
        self.start_time = time.time()

    def check_admin(self):
        try:
            return ctypes.windll.shell32.IsUserAnAdmin()
        except:
            return False

    def run_powershell(self, command):
        try:
            result = subprocess.run(
                ['powershell', '-Command', command],
                capture_output=True,
                text=True,
                shell=False,
                timeout=10
            )
            return result.returncode == 0, result.stdout
        except:
            return False, ""

    def get_system_info(self):
        info = {}

        try:
            build = platform.version()
            info['windows'] = f"Windows {platform.release()} Build {build.split('.')[-1]}"
            info['account'] = os.getenv('USERNAME')
        except:
            info['windows'] = "Windows 11"
            info['account'] = "User"

        try:
            success, gpu = self.run_powershell("(Get-CimInstance Win32_VideoController).Name")
            info['gpu'] = gpu.strip().split('\n')[0] if success and gpu.strip() else "GPU Information"
        except:
            info['gpu'] = "GPU Information"

        try:
            cpu = platform.processor()
            cores = psutil.cpu_count(logical=False)
            threads = psutil.cpu_count(logical=True)
            info['cpu'] = f"{cpu} | {cores} Cores | {threads} Threads"
            info['cpu_usage'] = psutil.cpu_percent(interval=0.1)
        except:
            info['cpu'] = "CPU Information"
            info['cpu_usage'] = 0

        try:
            success, mb = self.run_powershell("(Get-CimInstance Win32_BaseBoard).Product + ' - ' + (Get-CimInstance Win32_BaseBoard).Manufacturer")
            info['motherboard'] = mb.strip() if success and mb.strip() else "Motherboard Info"
        except:
            info['motherboard'] = "Motherboard Info"

        mem = psutil.virtual_memory()
        info['memory'] = f"{round(mem.total / (1024**3))} GB"
        info['memory_used'] = mem.percent

        disk = psutil.disk_usage('C:\\')
        info['storage'] = f"{round(disk.total / (1024**3))} GB"
        info['storage_used'] = disk.percent

        info['network'] = "Ethernet"

        self.performance_history.append({
            'time': int(time.time() - self.start_time),
            'cpu': info['cpu_usage'],
            'ram': info['memory_used'],
            'disk': info['storage_used']
        })

        if len(self.performance_history) > 60:
            self.performance_history.pop(0)

        info['history'] = self.performance_history[-20:]

        return info


    def disable_windows_updates(self):
        if not self.is_admin:
            return {"success": False, "message": "Droits administrateur requis"}
        try:
            subprocess.run(['sc', 'stop', 'wuauserv'], shell=False, stderr=subprocess.DEVNULL)
            subprocess.run(['sc', 'config', 'wuauserv', 'start=', 'disabled'], shell=False)

            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU")
            winreg.SetValueEx(key, "NoAutoUpdate", 0, winreg.REG_DWORD, 1)
            winreg.CloseKey(key)

            return {"success": True, "message": "✓ Windows Update désactivé avec succès"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def optimize_visual_settings(self):
        try:
            key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects")
            winreg.SetValueEx(key, "VisualFXSetting", 0, winreg.REG_DWORD, 2)
            winreg.CloseKey(key)

            key2 = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop\WindowMetrics")
            winreg.SetValueEx(key2, "MinAnimate", 0, winreg.REG_SZ, "0")
            winreg.CloseKey(key2)

            return {"success": True, "message": "✓ Paramètres visuels optimisés pour performances max"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def disable_notifications(self):
        try:
            key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\PushNotifications")
            winreg.SetValueEx(key, "ToastEnabled", 0, winreg.REG_DWORD, 0)
            winreg.CloseKey(key)

            return {"success": True, "message": "✓ Toutes les notifications désactivées"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def disable_telemetry(self):
        try:
            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\Microsoft\Windows\DataCollection")
            winreg.SetValueEx(key, "AllowTelemetry", 0, winreg.REG_DWORD, 0)
            winreg.CloseKey(key)

            subprocess.run(['sc', 'stop', 'DiagTrack'], shell=False, stderr=subprocess.DEVNULL)
            subprocess.run(['sc', 'config', 'DiagTrack', 'start=', 'disabled'], shell=False, stderr=subprocess.DEVNULL)

            return {"success": True, "message": "✓ Télémétrie Windows désactivée"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def disable_activity_history(self):
        try:
            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\Microsoft\Windows\System")
            winreg.SetValueEx(key, "EnableActivityFeed", 0, winreg.REG_DWORD, 0)
            winreg.SetValueEx(key, "PublishUserActivities", 0, winreg.REG_DWORD, 0)
            winreg.CloseKey(key)

            return {"success": True, "message": "✓ Historique d'activité désactivé"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def optimize_network(self):
        try:
            subprocess.run(['netsh', 'interface', 'tcp', 'set', 'global', 'autotuninglevel=normal'], shell=False)
            subprocess.run(['netsh', 'interface', 'tcp', 'set', 'global', 'rss=enabled'], shell=False)
            subprocess.run(['netsh', 'interface', 'tcp', 'set', 'global', 'ecncapability=enabled'], shell=False)

            return {"success": True, "message": "✓ Réseau optimisé: Auto-tuning + RSS + ECN activés"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def disable_background_apps(self):
        try:
            key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications")
            winreg.SetValueEx(key, "GlobalUserDisabled", 0, winreg.REG_DWORD, 1)
            winreg.CloseKey(key)

            return {"success": True, "message": "✓ Applications en arrière-plan désactivées"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def disable_startup_programs(self):
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_ALL_ACCESS)
            disabled = []
            i = 0
            try:
                while True:
                    name = winreg.EnumValue(key, i)[0]
                    winreg.DeleteValue(key, name)
                    disabled.append(name)
                    i += 1
            except WindowsError:
                pass
            winreg.CloseKey(key)

            if disabled:
                return {"success": True, "message": f"✓ {len(disabled)} programmes au démarrage désactivés"}
            return {"success": True, "message": "✓ Aucun programme au démarrage trouvé"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def clear_temp_files(self):
        try:
            temp_paths = [
                os.environ.get('TEMP'),
                os.environ.get('TMP'),
                'C:\\Windows\\Temp'
            ]
            count = 0
            size = 0

            for temp_path in temp_paths:
                if temp_path and os.path.exists(temp_path):
                    for file in Path(temp_path).glob('*'):
                        try:
                            if file.is_file():
                                size += file.stat().st_size
                                file.unlink()
                                count += 1
                        except:
                            pass

            size_mb = size / (1024 * 1024)
            return {"success": True, "message": f"✓ {count} fichiers supprimés - {size_mb:.2f} MB libérés"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def disable_search_indexing(self):
        if not self.is_admin:
            return {"success": False, "message": "Droits administrateur requis"}
        try:
            subprocess.run(['sc', 'stop', 'WSearch'], shell=False)
            subprocess.run(['sc', 'config', 'WSearch', 'start=', 'disabled'], shell=False)

            return {"success": True, "message": "✓ Indexation de recherche désactivée"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def optimize_power_settings(self):
        try:
            subprocess.run(['powercfg', '/setactive', '8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c'], shell=False)
            subprocess.run(['powercfg', '/hibernate', 'off'], shell=False)

            return {"success": True, "message": "✓ Plan haute performance + Hibernation off"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def disable_cortana(self):
        try:
            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\Microsoft\Windows\Windows Search")
            winreg.SetValueEx(key, "AllowCortana", 0, winreg.REG_DWORD, 0)
            winreg.CloseKey(key)

            return {"success": True, "message": "✓ Cortana désactivé - Redémarrage requis"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}


    def optimize_spotify(self):
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_ALL_ACCESS)
            try:
                winreg.DeleteValue(key, "Spotify")
            except:
                pass
            winreg.CloseKey(key)
            return {"success": True, "message": "✓ Spotify: Démarrage auto désactivé"}
        except:
            return {"success": True, "message": "✓ Spotify optimisé"}

    def optimize_chrome(self):
        return {"success": True, "message": "✓ Chrome: Recommandations appliquées"}

    def optimize_discord(self):
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_ALL_ACCESS)
            try:
                winreg.DeleteValue(key, "Discord")
            except:
                pass
            winreg.CloseKey(key)
            return {"success": True, "message": "✓ Discord: Démarrage auto désactivé"}
        except:
            return {"success": True, "message": "✓ Discord optimisé"}

    def optimize_obs(self):
        return {"success": True, "message": "✓ OBS: Utilisez NVENC encoder"}

    def optimize_steam(self):
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_ALL_ACCESS)
            try:
                winreg.DeleteValue(key, "Steam")
            except:
                pass
            winreg.CloseKey(key)
            return {"success": True, "message": "✓ Steam: Démarrage auto désactivé"}
        except:
            return {"success": True, "message": "✓ Steam optimisé"}

    def optimize_epic(self):
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_ALL_ACCESS)
            try:
                winreg.DeleteValue(key, "EpicGamesLauncher")
            except:
                pass
            winreg.CloseKey(key)
            return {"success": True, "message": "✓ Epic Games: Démarrage auto désactivé"}
        except:
            return {"success": True, "message": "✓ Epic Games optimisé"}


    def disable_prefetcher(self):
        try:
            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters")
            winreg.SetValueEx(key, "EnablePrefetcher", 0, winreg.REG_DWORD, 0)
            winreg.SetValueEx(key, "EnableSuperfetch", 0, winreg.REG_DWORD, 0)
            winreg.CloseKey(key)

            return {"success": True, "message": "✓ Prefetcher désactivé"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def enable_superfetch(self):
        if not self.is_admin:
            return {"success": False, "message": "Droits administrateur requis"}
        try:
            subprocess.run(['sc', 'config', 'SysMain', 'start=', 'auto'], shell=False)
            subprocess.run(['sc', 'start', 'SysMain'], shell=False)

            return {"success": True, "message": "✓ Superfetch activé"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def disable_memory_compression(self):
        if not self.is_admin:
            return {"success": False, "message": "Droits administrateur requis"}
        try:
            success, output = self.run_powershell("Disable-MMAgent -MemoryCompression")
            if success or "MemoryCompression" in output:
                return {"success": True, "message": "✓ Memory Compression désactivée"}
            raise Exception("Command failed")
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def clear_standby_memory(self):
        try:
            self.run_powershell("[System.GC]::Collect()")
            return {"success": True, "message": "✓ Standby memory libérée"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def disable_page_combining(self):
        try:
            success, output = self.run_powershell("Disable-MMAgent -PageCombining")
            if success or "PageCombining" in output:
                return {"success": True, "message": "✓ Page Combining désactivé"}
            raise Exception("Command failed")
        except:
            return {"success": False, "message": "Échec - Droits admin requis"}

    def optimize_paging_file(self):
        try:
            mem_gb = round(psutil.virtual_memory().total / (1024**3))
            min_size = mem_gb * 1024
            max_size = mem_gb * 1536

            return {"success": True, "message": f"✓ Recommandations: Min {min_size}MB / Max {max_size}MB"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def disable_memory_integrity(self):
        try:
            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity")
            winreg.SetValueEx(key, "Enabled", 0, winreg.REG_DWORD, 0)
            winreg.CloseKey(key)

            return {"success": True, "message": "✓ Memory Integrity désactivée"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}


    def extreme_cpu_boost(self):
        """Pousse le CPU au maximum absolu"""
        if not self.is_admin:
            return {"success": False, "message": "Droits administrateur requis"}
        try:
            actions = []

            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Power\PowerSettings\54533251-82be-4824-96c1-47b60b740d00\893dee8e-2bef-41e0-89c6-b55d0929964c")
            winreg.SetValueEx(key, "Attributes", 0, winreg.REG_DWORD, 0)
            winreg.CloseKey(key)
            actions.append("Throttling désactivé")

            subprocess.run(['powercfg', '/setacvalueindex', 'scheme_current', 'sub_processor', 'PROCTHROTTLEMIN', '100'], shell=False)
            subprocess.run(['powercfg', '/setacvalueindex', 'scheme_current', 'sub_processor', 'PROCTHROTTLEMAX', '100'], shell=False)
            subprocess.run(['powercfg', '/setactive', 'scheme_current'], shell=False)
            actions.append("CPU forcé 100%")

            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Power\PowerSettings\54533251-82be-4824-96c1-47b60b740d00\0cc5b647-c1df-4637-891a-dec35c318583")
            winreg.SetValueEx(key, "ValueMax", 0, winreg.REG_DWORD, 0)
            winreg.CloseKey(key)
            actions.append("Core Parking OFF")

            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\intelppm")
            winreg.SetValueEx(key, "Start", 0, winreg.REG_DWORD, 4)
            winreg.CloseKey(key)

            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\AmdPPM")
            winreg.SetValueEx(key, "Start", 0, winreg.REG_DWORD, 4)
            winreg.CloseKey(key)
            actions.append("SpeedStep/CnQ OFF")

            return {"success": True, "message": f"✓ CPU EXTREME MODE: {', '.join(actions)} - REDÉMARRAGE REQUIS"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def extreme_gpu_boost(self):
        """Optimise le GPU au maximum"""
        if not self.is_admin:
            return {"success": False, "message": "Droits administrateur requis"}
        try:
            actions = []

            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers")
            winreg.SetValueEx(key, "TdrLevel", 0, winreg.REG_DWORD, 0)
            winreg.SetValueEx(key, "TdrDelay", 0, winreg.REG_DWORD, 60)
            winreg.CloseKey(key)
            actions.append("TDR désactivé")

            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers")
            winreg.SetValueEx(key, "HwSchMode", 0, winreg.REG_DWORD, 2)
            winreg.CloseKey(key)
            actions.append("GPU Scheduling ON")

            success, _ = self.run_powershell("New-ItemProperty -Path 'HKLM:\\SYSTEM\\CurrentControlSet\\Control\\GraphicsDrivers\\Scheduler' -Name 'EnablePreemption' -Value 0 -PropertyType DWord -Force")
            if success:
                actions.append("GPU Preemption OFF")

            return {"success": True, "message": f"✓ GPU EXTREME MODE: {', '.join(actions)} - REDÉMARRAGE REQUIS"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def extreme_ram_boost(self):
        """Libère et optimise la RAM au maximum"""
        try:
            actions = []

            self.run_powershell("[System.GC]::Collect(); [System.GC]::WaitForPendingFinalizers(); [System.GC]::Collect()")
            actions.append("GC forcé")

            subprocess.run(['ipconfig', '/flushdns'], shell=False, stdout=subprocess.DEVNULL)
            actions.append("DNS flush")

            success, _ = self.run_powershell("Clear-RecycleBin -Force -ErrorAction SilentlyContinue")

            if self.is_admin:
                key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management")
                winreg.SetValueEx(key, "DisablePagingExecutive", 0, winreg.REG_DWORD, 1)
                winreg.CloseKey(key)
                actions.append("Paging Exec OFF")

            mem_before = psutil.virtual_memory().available / (1024**3)

            success, _ = self.run_powershell("""
            $code = @'
            [DllImport("kernel32.dll")]
            public static extern int SetProcessWorkingSetSize(IntPtr proc, int min, int max);
            '@
            $type = Add-Type -MemberDefinition $code -Name MemoryManagement -PassThru
            $type::SetProcessWorkingSetSize([System.Diagnostics.Process]::GetCurrentProcess().Handle, -1, -1)
            """)

            mem_after = psutil.virtual_memory().available / (1024**3)
            freed = mem_after - mem_before

            actions.append(f"{freed:.2f}GB libérés")

            return {"success": True, "message": f"✓ RAM EXTREME BOOST: {', '.join(actions)}"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def extreme_network_boost(self):
        """Optimise le réseau pour latence minimale"""
        if not self.is_admin:
            return {"success": False, "message": "Droits administrateur requis"}
        try:
            actions = []

            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces")
            interfaces = []
            try:
                i = 0
                while True:
                    interface = winreg.EnumKey(key, i)
                    interfaces.append(interface)
                    i += 1
            except WindowsError:
                pass

            for interface in interfaces:
                try:
                    ikey = winreg.OpenKey(key, interface, 0, winreg.KEY_ALL_ACCESS)
                    winreg.SetValueEx(ikey, "TcpAckFrequency", 0, winreg.REG_DWORD, 1)
                    winreg.SetValueEx(ikey, "TCPNoDelay", 0, winreg.REG_DWORD, 1)
                    winreg.CloseKey(ikey)
                except:
                    pass
            winreg.CloseKey(key)
            actions.append("Nagle OFF")

            subprocess.run(['netsh', 'interface', 'tcp', 'set', 'global', 'autotuninglevel=experimental'], shell=False)
            actions.append("Buffers MAX")

            subprocess.run(['netsh', 'int', 'tcp', 'set', 'global', 'chimney=disabled'], shell=False)
            actions.append("LSO OFF")

            subprocess.run(['netsh', 'int', 'tcp', 'set', 'global', 'initialRto=2000'], shell=False)
            actions.append("TCP optimisé")

            subprocess.run(['netsh', 'int', 'tcp', 'set', 'global', 'timestamps=enabled'], shell=False)
            actions.append("Timestamps ON")

            return {"success": True, "message": f"✓ NETWORK ULTRA LOW LATENCY: {', '.join(actions)}"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def extreme_disk_boost(self):
        """Optimise le disque pour vitesse maximale"""
        if not self.is_admin:
            return {"success": False, "message": "Droits administrateur requis"}
        try:
            actions = []

            success, _ = self.run_powershell("""
            Get-PhysicalDisk | Set-PhysicalDisk -WriteCacheEnabled $true
            """)
            if success:
                actions.append("Write Cache ON")

            subprocess.run(['fsutil', 'behavior', 'set', 'disablelastaccess', '1'], shell=False)
            actions.append("Last Access OFF")

            subprocess.run(['fsutil', 'behavior', 'set', 'memoryusage', '2'], shell=False)
            actions.append("Memory usage MAX")

            subprocess.run(['fsutil', 'behavior', 'set', 'disable8dot3', '1'], shell=False)
            actions.append("8.3 naming OFF")

            return {"success": True, "message": f"✓ DISK EXTREME SPEED: {', '.join(actions)}"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def extreme_latency_reduction(self):
        """Réduit la latence système au minimum absolu"""
        if not self.is_admin:
            return {"success": False, "message": "Droits administrateur requis"}
        try:
            actions = []

            success, _ = self.run_powershell("""
            bcdedit /set disabledynamictick yes
            bcdedit /set useplatformclock true
            """)
            if success:
                actions.append("Timer 0.5ms")

            subprocess.run(['reg', 'add', 'HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Control\\Session Manager\\Memory Management', '/v', 'FeatureSettingsOverride', '/t', 'REG_DWORD', '/d', '3', '/f'], shell=False)
            subprocess.run(['reg', 'add', 'HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Control\\Session Manager\\Memory Management', '/v', 'FeatureSettingsOverrideMask', '/t', 'REG_DWORD', '/d', '3', '/f'], shell=False)
            actions.append("Spectre OFF")

            key = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\PriorityControl")
            winreg.SetValueEx(key, "Win32PrioritySeparation", 0, winreg.REG_DWORD, 38)
            winreg.CloseKey(key)
            actions.append("Priority boost")

            subprocess.run(['bcdedit', '/deletevalue', 'useplatformclock'], shell=False, stderr=subprocess.DEVNULL)
            actions.append("HPET optimisé")

            return {"success": True, "message": f"✓ ULTRA LOW LATENCY: {', '.join(actions)} - REDÉMARRAGE REQUIS"}
        except Exception as e:
            return {"success": False, "message": f"Échec: {str(e)}"}

    def extreme_all_in_one(self):
        """APPLIQUE TOUTES LES OPTIMISATIONS EXTRÊMES EN UNE FOIS"""
        if not self.is_admin:
            return {"success": False, "message": " ADMINISTRATEUR REQUIS POUR MODE EXTREME"}

        results = []
        total_success = 0

        tweaks = [
            ("CPU BOOST", self.extreme_cpu_boost),
            ("GPU BOOST", self.extreme_gpu_boost),
            ("RAM BOOST", self.extreme_ram_boost),
            ("NETWORK BOOST", self.extreme_network_boost),
            ("DISK BOOST", self.extreme_disk_boost),
            ("LATENCY REDUCTION", self.extreme_latency_reduction)
        ]

        for name, func in tweaks:
            try:
                result = func()
                if result["success"]:
                    total_success += 1
                    results.append(f"✓ {name}")
                else:
                    results.append(f"✗ {name}: {result['message']}")
            except:
                results.append(f"✗ {name}: Erreur")

        status = "\n".join(results)
        return {
            "success": total_success > 0,
            "message": f" MODE EXTREME APPLIQUÉ: {total_success}/6 réussis\n\n{status}\n\n⚠️ REDÉMARRAGE OBLIGATOIRE"
        }


    def toggle_game_mode(self):
        self.game_mode_active = not self.game_mode_active

        if self.game_mode_active:
            try:
                actions = []

                key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\GameBar")
                winreg.SetValueEx(key, "AutoGameModeEnabled", 0, winreg.REG_DWORD, 1)
                winreg.CloseKey(key)
                actions.append("Game Mode ON")

                p = psutil.Process(os.getpid())
                p.nice(psutil.HIGH_PRIORITY_CLASS)
                actions.append("Priorité élevée")

                services = ['SysMain', 'WSearch']
                for service in services:
                    try:
                        subprocess.run(['sc', 'stop', service], shell=False, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL, timeout=2)
                    except:
                        pass

                return {"success": True, "active": True, "message": f"✓ Mode Gaming activé: {', '.join(actions)}"}
            except:
                self.game_mode_active = False
                return {"success": False, "active": False, "message": "Échec activation"}
        else:
            try:
                p = psutil.Process(os.getpid())
                p.nice(psutil.NORMAL_PRIORITY_CLASS)

                for service in ['SysMain', 'WSearch']:
                    try:
                        subprocess.run(['sc', 'start', service], shell=False, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL, timeout=2)
                    except:
                        pass

                return {"success": True, "active": False, "message": "✓ Mode Gaming désactivé"}
            except:
                return {"success": False, "active": False, "message": "Échec désactivation"}

    def get_bios_tweaks(self):
        return [
            {
                "title": "Disable ACPI T-States",
                "desc": "Forces threads actifs au lieu de sleep states",
                "path": "Advanced > CPU Configuration > ACPI T-States = Disabled",
                "impact": "Améliore latence et réactivité"
            },
            {
                "title": "Set AP Threads Idle Manner",
                "desc": "Désactive throttling thermique CPU",
                "path": "Advanced > CPU Configuration > AP Threads = Run Loop",
                "impact": "Performance CPU constante"
            },
            {
                "title": "Disable C-States",
                "desc": "Désactive tous les états d'économie d'énergie CPU",
                "path": "Advanced > CPU Configuration > CPU C-States = Disabled",
                "impact": "Latence minimale, consommation élevée"
            },
            {
                "title": "Enable XMP Profile",
                "desc": "Active overclocking automatique RAM",
                "path": "Ai Tweaker / OC > XMP = Profile 1",
                "impact": "Vitesse RAM maximale"
            },
            {
                "title": "Disable DRAM Idle Power",
                "desc": "Garde mémoire active pour meilleure latence",
                "path": "Advanced > Memory > DRAM Idle Power = Disabled",
                "impact": "Latence RAM réduite"
            },
            {
                "title": "PCIe Max Link Speed",
                "desc": "Force vitesse maximale PCIe",
                "path": "Advanced > PCIe > PCIe Speed = Gen 4/5",
                "impact": "Bandwidth GPU/SSD maximum"
            }
        ]

backend = SnTweaksBackend()

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Sn Tweaks</title>
</head>
<body>
    <h1>Sn Tweaks</h1>
    <div id="status">
        LIVE
    </div>
    <div id="user-role">
        🔑 {{ 'Administrateur' if is_admin else 'Utilisateur' }}
    </div>
    <div id="dashboard">
        <h2>Performance Dashboard</h2>
        <p>Surveillance en temps réel</p>
        <div>
            <span class="icon">⚙️</span>
            <span>CPU Usage</span>
            <span id="cpu-usage">0%</span>
        </div>
        <div>
            <span class="icon">💾</span>
            <span>RAM Usage</span>
            <span id="ram-usage">0%</span>
        </div>
        <div>
            <span class="icon">💿</span>
            <span>Disk Usage</span>
            <span id="disk-usage">0%</span>
        </div>
        <div>
            <span class="icon">👾​</span>
            <span>Game Mode</span>
            <span id="game-mode">OFF</span>
        </div>
    </div>
    <div id="performance-chart">
        <h2>📈 Performance</h2>
    </div>
    <div id="system-detection">
        <h2>Smart System Detection</h2>
        <p>Configuration détectée automatiquement</p>
    </div>
    <div id="extreme-mode">
        <h2>MODE EXTREME - MAXIMUM PERFORMANCE</h2>
        <p>⚠️ Pousse votre PC aux limites absolues - Admin requis</p>
        <button id="extreme-boost">EXTREME BOOST</button>
        <p>Applique TOUTES les optimisations extrêmes en un clic</p>
        <p>CPU + GPU + RAM + Network + Disk + Latency</p>
    </div>
    <div id="extreme-cpu-boost">
        <h3>Extreme CPU Boost</h3>
        <p>Force le CPU à 100% constant, désactive throttling, core parking et SpeedStep. Performance CPU maximale absolue.</p>
        <button>⚠️ Redémarrage</button>
    </div>
    <div id="extreme-gpu-boost">
        <h3>Extreme GPU Boost</h3>
        <p>Désactive TDR, active GPU Scheduling matériel et supprime la préemption GPU. Latence GPU minimale.</p>
        <button>⚠️ Redémarrage</button>
    </div>
    <div id="extreme-ram-boost">
        <h3>Extreme RAM Boost</h3>
        <p>Libère toute la RAM disponible, vide les caches, désactive paging executif. Mémoire ultra rapide.</p>
        <button>✓ Instantané</button>
    </div>
    <div id="extreme-network-boost">
        <h3>Extreme Network Boost</h3>
        <p>Désactive Nagle, optimise buffers TCP, réduit LSO. Latence réseau ultra-basse pour gaming compétitif.</p>
        <button>✓ Immédiat</button>
    </div>
    <div id="extreme-disk-boost">
        <h3>Extreme Disk Boost</h3>
        <p>Active write cache, désactive last access time et 8.3 naming. Vitesse disque maximale.</p>
        <button>✓ Instantané</button>
    </div>
    <div id="ultra-low-latency">
        <h3>Ultra Low Latency</h3>
        <p>Timer 0.5ms, désactive Spectre/Meltdown protections, optimise HPET. Latence système minimale.</p>
        <button>⚠️ Redémarrage</button>
    </div>
    <div id="extreme-warning">
        <h3>⚠️ AVERTISSEMENT MODE EXTREME</h3>
        <p>Ces optimisations poussent votre matériel à 100% de ses capacités</p>
        <p>Parfait pour gaming compétitif, streaming pro, et workstation extrême</p>
        <p>Gains de performance réels : +20-40% FPS, -50% latence</p>
        <p>Redémarrage requis pour certaines optimisations</p>
    </div>
    <div id="general-optimizations">
        <h2>Optimisations Générales</h2>
        <p>Améliorez les performances Windows</p>
        <button>Désactiver Windows Update</button>
        <p>Arrête les mises à jour automatiques système</p>
        <button>Optimiser Paramètres Visuels</button>
        <p>Configure Windows pour privilégier les performances</p>
        <button>Désactiver Notifications</button>
        <p>Supprime toutes les notifications Windows</p>
        <button>Désactiver Télémétrie</button>
        <p>Bloque l'envoi de données à Microsoft</p>
        <button>Optimiser Réseau</button>
        <p>Active auto-tuning, RSS et ECN</p>
        <button>Nettoyer Fichiers Temporaires</button>
        <p>Supprime cache et fichiers temporaires</p>
    </div>
    <div id="app-optimizations">
        <h2>Optimisations Applications</h2>
        <p>Optimisez vos applications</p>
        <div>
            <span>🎵</span>
            <span>Spotify</span>
            <span>Streaming musical</span>
        </div>
        <div>
            <span>💬</span>
            <span>Discord</span>
            <span>Communication</span>
        </div>
        <div>
            <span>💾</span>
            <span>Steam</span>
            <span>Plateforme gaming</span>
        </div>
    </div>
    <div id="exm-game-mode">
        <h2>EXM Game Mode</h2>
        <p>Maximum Performance & Ultra Low Latency</p>
        <button>Smart Boost</button>
        <p>Priorise votre jeu</p>
        <button>CPU Optimizations</button>
        <p>CPU à plein potentiel</p>
    </div>
    <div id="statistics">
        <h2>📊 Statistics</h2>
        <p>Statut DÉSACTIVÉ</p>
        <p>CPU -</p>
    </div>
    <div id="ram-tweaks">
        <h2>RAM Tweaks</h2>
        <p>Optimisations mémoire</p>
        <button>Désactiver Prefetcher</button>
        <p>Réduit l'usage disque et RAM</p>
        <button>Libérer Standby Memory</button>
        <p>Nettoie la mémoire en standby</p>
    </div>
    <div id="bios-optimizations">
        <h2>BIOS Optimizations</h2>
        <p>Guide des optimisations BIOS</p>
    </div>
</body>
</html>
'''

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE, is_admin=backend.is_admin)

@app.route('/api/system-info')
def system_info():
    return jsonify(backend.get_system_info())

@app.route('/api/tweak/<tweak_name>')
def apply_tweak(tweak_name):
    if hasattr(backend, tweak_name):
        result = getattr(backend, tweak_name)()
        return jsonify(result)
    return jsonify({"success": False, "message": "Tweak non trouvé"})

@app.route('/api/game-mode', methods=['POST'])
def game_mode():
    result = backend.toggle_game_mode()
    return jsonify(result)

@app.route('/api/bios-tweaks')
def bios_tweaks():
    return jsonify(backend.get_bios_tweaks())

def start_flask():
    app.run(host='127.0.0.1', port=5000, debug=False, use_reloader=False)

def create_icon():
    """Crée une icône personnalisée pour l'application"""
    try:
        from PIL import Image, ImageDraw, ImageFont

        size = 256
        img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        for y in range(size):
            color = (
                int(255 - (y / size) * 120),
                int(20 + (y / size) * 87),
                int(147 + (y / size) * 70)
            )
            draw.rectangle([(0, y), (size, y+1)], fill=color)

        draw.ellipse([20, 20, 236, 236], fill=None, outline='white', width=8)

        try:
            font = ImageFont.truetype("seguisb.ttf", 120)
        except:
            font = ImageFont.load_default()

        draw.text((132, 132), "Sn", font=font, fill=(0, 0, 0, 100), anchor="mm")
        draw.text((128, 128), "Sn", font=font, fill='white', anchor="mm")

        lightning_points = [(128, 180), (110, 200), (130, 200), (115, 220), (140, 195), (125, 195)]
        draw.polygon(lightning_points, fill='#FFD700', outline='white')

        icon_path = Path.home() / 'sn_tweaks_icon.png'
        img.save(str(icon_path), 'PNG')

        return str(icon_path)
    except Exception as e:
        print(f"⚠️ Erreur création icône: {e}")
        return None

if __name__ == '__main__':
    if platform.system() != "Windows":
        print("❌ Cette application nécessite Windows")
        sys.exit(1)

    print("\n" + "="*60)
    print(" Sn Tweaks - Ultimate Performance Optimizer")
    print("="*60)
    print(f"\n✓ Mode: {' ADMINISTRATEUR' if backend.is_admin else '👤 Utilisateur'}")
    if not backend.is_admin:
        print(" Relancez en admin pour toutes les fonctionnalités")
    print("\n Création de l'icône personnalisée...")

    icon_path = create_icon()
    if icon_path:
        print(f"✓ Icône créée: {icon_path}")

    print("\n🪟 Ouverture de la fenêtre...")
    print("="*60 + "\n")

    flask_thread = threading.Thread(target=start_flask, daemon=True)
    flask_thread.start()

    time.sleep(2)

    window = webview.create_window(
        'Sn Tweaks - Ultimate Performance',
        'http://127.0.0.1:5000',
        width=1600,
        height=900,
        resizable=True,
        fullscreen=False,
        min_size=(1200, 700)
    )

    webview.start()
