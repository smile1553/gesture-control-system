import platform
import subprocess
from utils import log

class CrossPlatformVolumeController:
    """跨平台音量控制器"""
    
    def __init__(self):
        self.system = platform.system()
        self.volume_step = 5  # 音量調整步長（百分比）
        self.current_volume = 50  # 當前音量（估計值）
        
        # 初始化平台特定的音量控制
        self.init_platform_volume()
        
    def init_platform_volume(self):
        """初始化平台特定的音量控制"""
        try:
            if self.system == "Windows":
                self.init_windows_volume()
            elif self.system == "Darwin":  # macOS
                self.init_macos_volume()
            elif self.system == "Linux":
                self.init_linux_volume()
            else:
                log(f"不支援的作業系統: {self.system}")
                
        except Exception as e:
            log(f"初始化音量控制失敗: {e}")
    
    def init_windows_volume(self):
        """初始化 Windows 音量控制 - 簡化版"""
        try:
            # 只使用 pyautogui
            import pyautogui
            self.windows_available = True
            log("Windows 音量控制初始化成功（使用 pyautogui）")
                
        except ImportError:
            self.windows_available = False
            log("Windows pyautogui 不可用")
    
    def init_macos_volume(self):
        """初始化 macOS 音量控制"""
        try:
            # 測試 osascript 是否可用
            result = subprocess.run(
                ["osascript", "-e", "get volume settings"],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                self.macos_available = True
                log("macOS 音量控制初始化成功")
                
                # 獲取當前音量
                try:
                    self.current_volume = self.get_macos_volume()
                except:
                    self.current_volume = 50
            else:
                self.macos_available = False
                log("macOS osascript 不可用")
                
        except Exception as e:
            self.macos_available = False
            log(f"macOS 音量控制初始化失敗: {e}")
    
    def init_linux_volume(self):
        """初始化 Linux 音量控制"""
        try:
            # 測試 amixer 是否可用
            result = subprocess.run(
                ["amixer", "get", "Master"],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                self.linux_available = True
                self.use_pulseaudio = False
                log("Linux amixer 音量控制初始化成功")
            else:
                # 嘗試 pactl (PulseAudio)
                result = subprocess.run(
                    ["pactl", "get-sink-volume", "@DEFAULT_SINK@"],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                
                if result.returncode == 0:
                    self.linux_available = True
                    self.use_pulseaudio = True
                    log("Linux PulseAudio 音量控制初始化成功")
                else:
                    self.linux_available = False
                    log("Linux 音量控制不可用")
                    
        except Exception as e:
            self.linux_available = False
            log(f"Linux 音量控制初始化失敗: {e}")
    
    def volume_up(self, steps=1):
        """增加音量"""
        try:
            if self.system == "Windows":
                return self.windows_volume_up(steps)
            elif self.system == "Darwin":
                return self.macos_volume_up(steps)
            elif self.system == "Linux":
                return self.linux_volume_up(steps)
            else:
                log("不支援的作業系統")
                return False
        except Exception as e:
            log(f"音量增加失敗: {e}")
            return False
    
    def volume_down(self, steps=1):
        """降低音量"""
        try:
            if self.system == "Windows":
                return self.windows_volume_down(steps)
            elif self.system == "Darwin":
                return self.macos_volume_down(steps)
            elif self.system == "Linux":
                return self.linux_volume_down(steps)
            else:
                log("不支援的作業系統")
                return False
        except Exception as e:
            log(f"音量降低失敗: {e}")
            return False
    
    def windows_volume_up(self, steps):
        """Windows 音量增加 - 簡化版（只使用 pyautogui）"""
        try:
            import pyautogui
            for _ in range(steps):
                pyautogui.press('volumeup')
                import time
                time.sleep(0.05)  # 短暫延遲避免太快
            log(f"Windows 音量增加 ({steps} 步)")
            return True
        except Exception as e:
            log(f"Windows 音量控制失敗: {e}")
            return False
    
    def windows_volume_down(self, steps):
        """Windows 音量降低 - 簡化版（只使用 pyautogui）"""
        try:
            import pyautogui
            for _ in range(steps):
                pyautogui.press('volumedown')
                import time
                time.sleep(0.05)  # 短暫延遲避免太快
            log(f"Windows 音量降低 ({steps} 步)")
            return True
        except Exception as e:
            log(f"Windows 音量控制失敗: {e}")
            return False
    
    def macos_volume_up(self, steps):
        """macOS 音量增加"""
        try:
            # 計算新音量
            new_volume = min(100, self.current_volume + (self.volume_step * steps))
            
            # 使用 osascript 設定音量
            script = f"set volume output volume {new_volume}"
            result = subprocess.run(
                ["osascript", "-e", script],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                self.current_volume = new_volume
                log(f"macOS 音量增加到: {new_volume}%")
                return True
            else:
                log(f"macOS 音量控制失敗: {result.stderr}")
                return False
                
        except Exception as e:
            log(f"macOS 音量增加失敗: {e}")
            return False
    
    def macos_volume_down(self, steps):
        """macOS 音量降低"""
        try:
            # 計算新音量
            new_volume = max(0, self.current_volume - (self.volume_step * steps))
            
            # 使用 osascript 設定音量
            script = f"set volume output volume {new_volume}"
            result = subprocess.run(
                ["osascript", "-e", script],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                self.current_volume = new_volume
                log(f"macOS 音量降低到: {new_volume}%")
                return True
            else:
                log(f"macOS 音量控制失敗: {result.stderr}")
                return False
                
        except Exception as e:
            log(f"macOS 音量降低失敗: {e}")
            return False
    
    def get_macos_volume(self):
        """獲取 macOS 當前音量"""
        try:
            result = subprocess.run(
                ["osascript", "-e", "output volume of (get volume settings)"],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                return int(result.stdout.strip())
            else:
                return 50
                
        except Exception as e:
            log(f"獲取 macOS 音量失敗: {e}")
            return 50
    
    def linux_volume_up(self, steps):
        """Linux 音量增加"""
        try:
            if hasattr(self, 'use_pulseaudio') and self.use_pulseaudio:
                # 使用 PulseAudio
                volume_change = f"+{self.volume_step * steps}%"
                result = subprocess.run(
                    ["pactl", "set-sink-volume", "@DEFAULT_SINK@", volume_change],
                    capture_output=True,
                    timeout=5
                )
            else:
                # 使用 ALSA
                volume_change = f"{self.volume_step * steps}%+"
                result = subprocess.run(
                    ["amixer", "set", "Master", volume_change],
                    capture_output=True,
                    timeout=5
                )
            
            if result.returncode == 0:
                log(f"Linux 音量增加 ({steps} 步)")
                return True
            else:
                log(f"Linux 音量控制失敗")
                return False
                
        except Exception as e:
            log(f"Linux 音量增加失敗: {e}")
            return False
    
    def linux_volume_down(self, steps):
        """Linux 音量降低"""
        try:
            if hasattr(self, 'use_pulseaudio') and self.use_pulseaudio:
                # 使用 PulseAudio
                volume_change = f"-{self.volume_step * steps}%"
                result = subprocess.run(
                    ["pactl", "set-sink-volume", "@DEFAULT_SINK@", volume_change],
                    capture_output=True,
                    timeout=5
                )
            else:
                # 使用 ALSA
                volume_change = f"{self.volume_step * steps}%-"
                result = subprocess.run(
                    ["amixer", "set", "Master", volume_change],
                    capture_output=True,
                    timeout=5
                )
            
            if result.returncode == 0:
                log(f"Linux 音量降低 ({steps} 步)")
                return True
            else:
                log(f"Linux 音量控制失敗")
                return False
                
        except Exception as e:
            log(f"Linux 音量降低失敗: {e}")
            return False
    
    def get_current_volume(self):
        """獲取當前音量（如果可能）"""
        try:
            if self.system == "Darwin":
                return self.get_macos_volume()
            else:
                # Windows 和 Linux 返回估計值
                return self.current_volume
        except:
            return self.current_volume
    
    def is_available(self):
        """檢查音量控制是否可用"""
        if self.system == "Windows":
            return getattr(self, 'windows_available', False)
        elif self.system == "Darwin":
            return getattr(self, 'macos_available', False)
        elif self.system == "Linux":
            return getattr(self, 'linux_available', False)
        else:
            return False
    
    def get_system_info(self):
        """獲取系統資訊"""
        return {
            "system": self.system,
            "available": self.is_available(),
            "current_volume": self.get_current_volume(),
            "volume_step": self.volume_step,
            "controller_type": "簡化版（不使用 pycaw）"
        }


# 全局音量控制器實例
_volume_controller = None

def get_volume_controller():
    """獲取全局音量控制器實例"""
    global _volume_controller
    if _volume_controller is None:
        _volume_controller = CrossPlatformVolumeController()
    return _volume_controller

def volume_up(steps=1):
    """全局音量增加函數"""
    controller = get_volume_controller()
    return controller.volume_up(steps)

def volume_down(steps=1):
    """全局音量降低函數"""
    controller = get_volume_controller()
    return controller.volume_down(steps)

def get_volume_info():
    """獲取音量系統資訊"""
    controller = get_volume_controller()
    return controller.get_system_info()


# 測試函數
if __name__ == "__main__":
    print("=== 跨平台音量控制測試 ===")
    
    controller = CrossPlatformVolumeController()
    info = controller.get_system_info()
    
    print(f"作業系統: {info['system']}")
    print(f"音量控制可用: {info['available']}")
    print(f"當前音量: {info['current_volume']}%")
    print(f"調整步長: {info['volume_step']}%")
    print(f"控制器類型: {info['controller_type']}")
    
    if info['available']:
        print("\n測試音量控制...")
        
        # 測試音量增加
        print("音量增加...")
        if controller.volume_up(1):
            print("✅ 音量增加成功")
        else:
            print("❌ 音量增加失敗")
        
        import time
        time.sleep(1)
        
        # 測試音量降低
        print("音量降低...")
        if controller.volume_down(1):
            print("✅ 音量降低成功")
        else:
            print("❌ 音量降低失敗")
    else:
        print("❌ 音量控制在此系統上不可用")
    
    print("\n=== 測試完成 ===")