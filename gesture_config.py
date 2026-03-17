import json
import os
from typing import Dict, List

class GestureConfig:
    def __init__(self, config_file="gesture_config.json"):
        self.config_file = config_file
        self.default_gestures = {
            # 系統確認手勢
            "system_confirmation": [0, 1, 0, 0, 1],  # 搖滾手勢（食指+小拇指）
            
            # 滑鼠控制模式手勢
            "mouse_move": [0, 1, 0, 0, 0],  # 只有食指
            "mouse_left_click": [1, 1, 0, 0, 0],  # 拇指+食指（修正）
            "mouse_right_click": [0, 1, 1, 0, 0],  # 食指+中指
            "mouse_drag_start": [1, 1, 1, 0, 0],  # 拇指+食指+中指（修正）
            
            # 計時器模式手勢
            "timer_add_1min": [0, 1, 0, 0, 0],  # 1指
            "timer_add_2min": [0, 1, 1, 0, 0],  # 2指
            "timer_add_3min": [0, 1, 1, 1, 0],  # 3指
            "timer_add_4min": [0, 1, 1, 1, 1],  # 4指
            "timer_add_5min": [1, 1, 1, 1, 1],  # 5指
            "timer_start": [1, 1, 0, 0, 0],  # 拇指+食指
            "timer_pause": [0, 0, 0, 0, 0],  # 握拳
            "timer_reset": [0, 0, 1, 0, 0],  # 中指
            
            # 影音模式手勢
            "media_volume_up": [1, 0, 0, 0, 0],  # 拇指向上
            "media_volume_down": [1, 0, 0, 0, 0],  # 拇指向下 (方向由程式判斷)
            
            # 全局手勢
            "mode_switch": [1, 1, 0, 0, 1],  # 蠻牛角 (拇指+食指+小拇指)
        }
        
        self.gesture_descriptions = {
            "system_confirmation": "系統確認手勢（識別操作手）",
            "mouse_move": "滑鼠移動",
            "mouse_left_click": "滑鼠左鍵點擊",
            "mouse_right_click": "滑鼠右鍵點擊",
            "mouse_drag_start": "開始拖拽",
            "timer_add_1min": "計時器+1分鐘",
            "timer_add_2min": "計時器+2分鐘",
            "timer_add_3min": "計時器+3分鐘",
            "timer_add_4min": "計時器+4分鐘",
            "timer_add_5min": "計時器+5分鐘",
            "timer_start": "計時器開始",
            "timer_pause": "計時器暫停",
            "timer_reset": "計時器重置",
            "media_volume_up": "音量增加",
            "media_volume_down": "音量減少",
            "mode_switch": "模式切換",
        }
        
        # 系統保留手勢類別（用於檢測衝突）
        self.system_gestures = ["system_confirmation", "mode_switch"]
        
        self.gestures = self.load_gestures()
    
    def load_gestures(self) -> Dict[str, List[int]]:
        """載入手勢設定"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    loaded_gestures = json.load(f)
                    # 確保所有預設手勢都存在
                    for key, value in self.default_gestures.items():
                        if key not in loaded_gestures:
                            loaded_gestures[key] = value
                    return loaded_gestures
            except Exception as e:
                print(f"載入手勢設定失敗: {e}")
                return self.default_gestures.copy()
        else:
            return self.default_gestures.copy()
    
    def save_gestures(self) -> bool:
        """儲存手勢設定"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.gestures, f, ensure_ascii=False, indent=2)
            print(f"手勢設定已儲存到 {self.config_file}")
            return True
        except Exception as e:
            print(f"儲存手勢設定失敗: {e}")
            return False
    
    def reload_gestures(self):
        """重新載入手勢設定（用於即時更新）"""
        self.gestures = self.load_gestures()
        print("手勢設定已重新載入")
    
    def get_gesture(self, gesture_name: str) -> List[int]:
        """取得指定手勢"""
        return self.gestures.get(gesture_name, [0, 0, 0, 0, 0])
    
    def get_confirmation_gesture(self) -> List[int]:
        """取得確認手勢 - 新增方法"""
        return self.get_gesture("system_confirmation")
    
    def set_gesture(self, gesture_name: str, fingers: List[int]) -> bool:
        """設定手勢"""
        if len(fingers) != 5:
            return False
        if not all(f in [0, 1] for f in fingers):
            return False
        
        self.gestures[gesture_name] = fingers
        return self.save_gestures()
    
    def check_system_gesture_conflict(self, fingers: List[int], exclude_gesture: str = None) -> str:
        """檢查是否與系統手勢衝突 - 更新版本"""
        for gesture_name in self.system_gestures:
            if exclude_gesture and gesture_name == exclude_gesture:
                continue
            if self.gestures.get(gesture_name) == fingers:
                if gesture_name == "system_confirmation":
                    return f"與系統確認手勢衝突！確認手勢用於識別操作手。"
                elif gesture_name == "mode_switch":
                    return f"與模式切換手勢衝突！此手勢用於切換不同操作模式。"
        return None
    
    def reset_to_default(self) -> bool:
        """重置為預設設定"""
        self.gestures = self.default_gestures.copy()
        return self.save_gestures()
    
    def get_gesture_description(self, gesture_name: str) -> str:
        """取得手勢描述"""
        return self.gesture_descriptions.get(gesture_name, gesture_name)
    
    def get_all_gestures(self) -> Dict[str, List[int]]:
        """取得所有手勢"""
        return self.gestures.copy()
    
    def fingers_match(self, current_fingers: List[int], target_gesture: str) -> bool:
        """檢查當前手指狀態是否符合目標手勢"""
        target_fingers = self.get_gesture(target_gesture)
        return current_fingers == target_fingers
    
    def get_gesture_name_by_fingers(self, fingers: List[int]) -> str:
        """根據手指狀態找到對應的手勢名稱"""
        for gesture_name, gesture_fingers in self.gestures.items():
            if fingers == gesture_fingers:
                return gesture_name
        return ""
    
    def fingers_to_string(self, fingers: List[int]) -> str:
        """將手指狀態轉換為字串顯示"""
        finger_names = ["拇指", "食指", "中指", "無名指", "小拇指"]
        active_fingers = [finger_names[i] for i, f in enumerate(fingers) if f == 1]
        if not active_fingers:
            return "握拳"
        return " + ".join(active_fingers)
    
    def get_gesture_category(self, gesture_name: str) -> str:
        """獲取手勢類別"""
        if gesture_name in ["system_confirmation", "mode_switch"]:
            return "系統"
        elif "timer" in gesture_name:
            return "計時器"
        elif "mouse" in gesture_name:
            return "滑鼠控制"
        elif "media" in gesture_name:
            return "媒體控制"
        else:
            return "其他"