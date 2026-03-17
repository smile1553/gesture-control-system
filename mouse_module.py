import numpy as np
import pyautogui
from utils import log
import time
from gesture_config import GestureConfig

class MouseModule:
    def __init__(self):
        self.prev_x, self.prev_y = 0, 0
        self.smoothening = 5
        self.last_action_time = 0
        self.cooldown = 0.2
        
        # 拖拽相關變數
        self.is_dragging = False
        self.drag_start_time = 0
        self.drag_threshold = 0.3
        
        # 載入手勢設定
        self.config = GestureConfig()
        self.last_config_reload = time.time()
        self.config_reload_interval = 2.0
        
        # 獲取螢幕尺寸
        self.screen_width, self.screen_height = pyautogui.size()
        
        # 防止滑鼠移動到邊緣觸發安全機制
        pyautogui.FAILSAFE = False
        
        # 定義相機尺寸和邊界範圍
        self.cam_width, self.cam_height = 640, 480
        self.x_margin, self.y_margin = 100, 100
    
    def reload_config_if_needed(self, current_time):
        """定期重新載入設定檔案"""
        if current_time - self.last_config_reload > self.config_reload_interval:
            self.config.reload_gestures()
            self.last_config_reload = current_time
    
    def process(self, img_display, hands, detector, current_time):
        """處理滑鼠控制相關的手勢和顯示"""
        self.reload_config_if_needed(current_time)

        if hands and len(hands) > 0:
            try:
                hand = hands[0]
                fingers = detector.fingersUp(hand)
                lmList = hand["lmList"]

                # 滑鼠移動 - 使用配置系統
                mouse_move_gesture = self.config.get_gesture("mouse_move")
                if fingers == mouse_move_gesture:
                    x1, y1 = lmList[8][:2]

                    x3 = np.interp(x1, (self.x_margin, self.cam_width - self.x_margin), (0, self.screen_width))
                    y3 = np.interp(y1, (self.y_margin, self.cam_height - self.y_margin), (0, self.screen_height))

                    curr_x = self.prev_x + (x3 - self.prev_x) / self.smoothening
                    curr_y = self.prev_y + (y3 - self.prev_y) / self.smoothening

                    curr_x = max(0, min(self.screen_width - 1, curr_x))
                    curr_y = max(0, min(self.screen_height - 1, curr_y))

                    try:
                        pyautogui.moveTo(curr_x, curr_y)
                        self.prev_x, self.prev_y = curr_x, curr_y
                    except Exception as e:
                        log(f"移動滑鼠失敗: {e}")

                # 檢查冷卻時間
                if (current_time - self.last_action_time) > self.cooldown:
                    
                    # 左鍵點擊 - 使用配置系統
                    mouse_left_click = self.config.get_gesture("mouse_left_click")
                    if fingers == mouse_left_click and not self.is_dragging:
                        try:
                            pyautogui.click()
                            log("滑鼠控制: 左鍵點擊")
                            self.last_action_time = current_time
                        except Exception as e:
                            log(f"左鍵點擊失敗: {e}")

                    # 右鍵點擊 - 使用配置系統
                    elif self.config.fingers_match(fingers, "mouse_right_click") and not self.is_dragging:
                        try:
                            pyautogui.rightClick()
                            log("滑鼠控制: 右鍵點擊")
                            self.last_action_time = current_time
                        except Exception as e:
                            log(f"右鍵點擊失敗: {e}")

                    # 開始拖拽 - 使用配置系統
                    elif self.config.fingers_match(fingers, "mouse_drag_start"):
                        if not self.is_dragging:
                            try:
                                pyautogui.mouseDown()
                                log("滑鼠控制: 開始拖拽")
                                self.last_action_time = current_time
                                self.is_dragging = True
                                self.drag_start_time = current_time
                            except Exception as e:
                                log(f"開始拖拽失敗: {e}")
                    
                    # 結束拖拽 - 其他手勢
                    elif self.is_dragging and not self.config.fingers_match(fingers, "mouse_drag_start"):
                        try:
                            pyautogui.mouseUp()
                            log("滑鼠控制: 結束拖拽")
                            self.is_dragging = False
                            self.drag_start_time = 0
                        except Exception as e:
                            log(f"結束拖拽失敗: {e}")

            except Exception as e:
                log(f"處理手勢時發生錯誤: {e}")

        else:
            # 沒有檢測到手時，結束拖拽
            if self.is_dragging:
                try:
                    pyautogui.mouseUp()
                    log("滑鼠控制: 沒有檢測到確認手，釋放拖拽")
                    self.is_dragging = False
                    self.drag_start_time = 0
                except Exception as e:
                    log(f"釋放拖拽失敗: {e}")