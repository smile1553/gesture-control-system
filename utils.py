import cv2
import numpy as np
import time
import atexit

class LogManager:
    """日誌管理器 - 確保檔案正確關閉"""
    
    def __init__(self, log_file="gesture_system_log.txt"):
        self.log_file_path = log_file
        self.log_file = None
        self._init_log_file()
        
    def _init_log_file(self):
        """初始化日誌檔案"""
        try:
            self.log_file = open(self.log_file_path, "w", encoding="utf-8")
            # 註冊退出時自動關閉檔案
            atexit.register(self.close_log_file)
        except Exception as e:
            print(f"無法開啟日誌檔案: {e}")
            self.log_file = None
    
    def write_log(self, message):
        """寫入日誌"""
        # 輸出到控制台
        print(message)
        
        # 寫入檔案
        if self.log_file:
            try:
                timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
                self.log_file.write(f"{timestamp} - {message}\n")
                # 只在重要日誌時才 flush，提高效能
                if any(keyword in message.lower() for keyword in ['錯誤', 'error', '失敗', '警告']):
                    self.log_file.flush()
            except Exception as e:
                print(f"寫入日誌失敗: {e}")
    
    def close_log_file(self):
        """關閉日誌檔案"""
        if self.log_file:
            try:
                self.log_file.flush()
                self.log_file.close()
                self.log_file = None
            except Exception as e:
                print(f"關閉日誌檔案失敗: {e}")

# 全域日誌管理器實例
_log_manager = LogManager()

def log(message):
    """記錄日誌信息 - 改良版本"""
    _log_manager.write_log(message)

def create_display(img, width, height):
    """創建顯示畫面，保持原始比例"""
    if img is None:
        return np.zeros((height, width, 3), dtype=np.uint8)
    
    h, w = img.shape[:2]
    if h == 0 or w == 0:
        return np.zeros((height, width, 3), dtype=np.uint8)
    
    # 計算縮放比例
    scale_w = width / w
    scale_h = height / h
    scale = min(scale_w, scale_h)
    
    new_w = int(w * scale)
    new_h = int(h * scale)
    
    # 調整大小
    img_resized = cv2.resize(img, (new_w, new_h))
    
    # 創建黑色背景
    img_display = np.zeros((height, width, 3), dtype=np.uint8)
    
    # 計算居中位置
    y_offset = (height - new_h) // 2
    x_offset = (width - new_w) // 2
    
    # 將調整後的圖像放在中央
    img_display[y_offset:y_offset+new_h, x_offset:x_offset+new_w] = img_resized
    
    return img_display

def close_log():
    """手動關閉日誌檔案（程式結束時調用）"""
    global _log_manager
    _log_manager.close_log_file()