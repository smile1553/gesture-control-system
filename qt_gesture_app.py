import sys
import cv2
import numpy as np
import time
import threading
import os
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PyQt5 import uic

# 導入現有的模組
from cvzone.HandTrackingModule import HandDetector
import timer_module
import mouse_module
from utils import log
from gesture_config import GestureConfig
from qt_gesture_handler import QtGestureHandler
from hand_tracking_system import HandTrackingSystem


class CameraThread(QThread):
    """鏡頭線程"""
    frameReady = pyqtSignal(np.ndarray)
    handDetected = pyqtSignal(list, object)
    
    def __init__(self):
        super().__init__()
        self.running = False
        self.cap = None
        self.detector = None
        self.camera_id = self.find_working_camera()
        
        # 超順滑優化參數
        self.frame_skip_counter = 0
        self.detection_every_n_frames = 1  # 每幀都檢測，但用其他方式優化
        
    def find_working_camera(self):
        """尋找可用的攝像頭"""
        log("尋找攝像頭...")
        for device_id in range(4):
            cap = cv2.VideoCapture(device_id)
            if cap.isOpened():
                ret, frame = cap.read()
                if ret:
                    cap.release()
                    log(f"使用攝像頭 {device_id}")
                    return device_id
            cap.release()
        return -1
        
    def run(self):
        """執行緒主循環"""
        if self.camera_id == -1:
            log("找不到攝像頭")
            return
            
        self.cap = cv2.VideoCapture(self.camera_id)
        
        # 鏡頭設置
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # 最小緩衝
        self.cap.set(cv2.CAP_PROP_FPS, 30)  # 固定30fps
        
        try:
            # 檢測器設置
            self.detector = HandDetector(
                maxHands=1,           # 只檢測1隻手
                detectionCon=0.5,     # 降低置信度，更敏感
                minTrackCon=0.5       # 降低追蹤置信度
            )
            log("檢測器初始化成功")
        except Exception as e:
            log(f"檢測器失敗: {e}")
            return
            
        self.running = True
        
        while self.running:
            success, img = self.cap.read()
            if success:
                img = cv2.flip(img, 1)
                
                # 讓HandTrackingSystem決定是否處理
                hands = []
                try:
                    hands, img = self.detector.findHands(img, draw=True)
                except:
                    pass
                
                # 立即發送影像
                self.frameReady.emit(img)
                
                # 總是發送手部數據
                self.handDetected.emit(hands, self.detector)
                    
            self.msleep(25)  # 約40fps，稍微快一點
            
    def stop(self):
        """停止執行緒"""
        self.running = False
        if self.cap:
            self.cap.release()
        self.wait()


class GestureMainWindow(QMainWindow):
    """主視窗類別"""
    
    def __init__(self):
        super().__init__()
        print("1. 開始初始化主視窗")
        
        # 載入UI檔案
        print("2. 正在載入UI檔案...")
        uic.loadUi('main_window.ui', self)
        print("3. UI檔案載入成功")
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)

        # 初始化變數
        print("4. 初始化變數...")
        self.camera_thread = None
        self.current_mode_index = 1  # 預設為Timer模式
        self.modes = ["Timer", "Mouse Control", "Media Mode"]
        print("5. 基本變數初始化完成")
        
        print("6. 初始化模組...")
        self.timer_module = timer_module.TimerModule()
        print("7. timer_module 初始化完成")
        
        self.mouse_module = mouse_module.MouseModule()
        print("8. mouse_module 初始化完成")
        
        self.config = GestureConfig()
        print("9. GestureConfig 初始化完成")
        
        # 初始化手勢處理器
        print("10. 初始化手勢處理器...")
        self.gesture_handler = QtGestureHandler(self.timer_module, self.mouse_module)
        self.gesture_handler.gestureDetected.connect(self.on_gesture_detected)
        self.gesture_handler.timerUpdated.connect(self.on_timer_updated)
        self.gesture_handler.volumeChanged.connect(self.on_volume_changed)
        self.gesture_handler.mouseAction.connect(self.on_mouse_action)
        print("11. 手勢處理器初始化完成")
        
        # 手勢系統變數（移除確認相關變數）
        print("12. 初始化手勢系統變數...")
        self.last_action_time = time.time()
        self.cooldown = 0.5
        self.gesture_locked = False
        self.lock_duration = 2.0
        self.lock_start_time = 0
        print("13. 手勢系統變數初始化完成")
        
        # 計時器更新
        print("14. 設定計時器...")
        self.timer_update = QTimer()
        self.timer_update.timeout.connect(self.update_timer_display)
        self.timer_update.start(100)  # 每100ms更新一次
        print("15. 計時器設定完成")
        
        # Timer視覺化顯示
        print("16. 設定視覺化顯示...")
        self.timer_visual_display = {
            'show': False,
            'minutes': 0,
            'last_update': 0
        }
        self.visual_display_timer = QTimer()
        self.visual_display_timer.timeout.connect(self.hide_timer_visual)
        print("17. 視覺化顯示設定完成")
        
        # 連接按鈕信號
        print("18. 設定按鈕連接...")
        self.setup_connections()
        print("19. 按鈕連接完成")
        
        # 開始歡迎動畫
        print("20. 設定歡迎動畫...")
        QTimer.singleShot(2000, self.show_mode_selection)
        print("21. 主視窗初始化完成！")
        
        # 添加手部追蹤系統
        print("22. 初始化手部追蹤系統...")
        self.hand_tracker = HandTrackingSystem()
        print("23. 手部追蹤系統初始化完成")

    def hide_timer_visual(self):
        """隱藏計時器視覺顯示"""
        if hasattr(self, 'timer_visual_display'):
            self.timer_visual_display['show'] = False
        
    def setup_connections(self):
        """設置信號連接 - 添加攝像頭恢復功能"""
        # 模式選擇頁面
        self.presetModeBtn.clicked.connect(self.start_preset_mode)
        self.customModeBtn.clicked.connect(self.start_custom_mode)
        
        # 主操作頁面
        self.switchModeBtn.clicked.connect(self.switch_mode)
        self.settingsBtn.clicked.connect(self.open_settings)
        self.backBtn.clicked.connect(self.show_mode_selection)
                
        # 添加攝像頭恢復快捷鍵
        self.camera_recovery_shortcut = QShortcut(QKeySequence("Ctrl+R"), self)
        self.camera_recovery_shortcut.activated.connect(self.recover_camera)
        
    def show_mode_selection(self):
        """顯示模式選擇頁面"""
        print("顯示模式選擇頁面")
        self.stackedWidget.setCurrentIndex(1)
        
    def start_preset_mode(self):
        """開始預設模式"""
        print("開始預設模式")
        self.start_gesture_control(preset=True)
        
    def start_custom_mode(self):
        """開始自訂模式"""
        print("開始自訂模式")
        self.start_gesture_control(preset=False)
        
    def start_gesture_control(self, preset=True):
        """開始手勢控制"""
        print("開始手勢控制")
        # 切換到主操作頁面
        self.stackedWidget.setCurrentIndex(2)
        
        # 載入設定
        if preset:
            # 使用預設設定
            log("使用預設手勢設定")
        else:
            # 載入自訂設定
            self.config.reload_gestures()
            log("載入自訂手勢設定")
        
        try:
            # 確保舊的攝像頭線程完全停止
            if hasattr(self, 'camera_thread') and self.camera_thread:
                self.camera_thread.stop()
                self.camera_thread.wait(1000)
                self.camera_thread = None
                log("舊攝像頭線程已清理")
            
            # 啟動新的攝像頭線程
            self.camera_thread = CameraThread()
            self.camera_thread.frameReady.connect(self.update_camera_frame)
            self.camera_thread.handDetected.connect(self.process_hand_gesture)
            self.camera_thread.start()
            log("新攝像頭線程已啟動")
            
        except Exception as e:
            log(f"啟動攝像頭線程時發生錯誤: {e}")
        
        # 更新界面
        self.update_mode_display()
        self.update_instructions()
        
    def update_camera_frame(self, frame):
        """更新攝像頭畫面"""
    
        # 為確認的操作手繪製綠色框框
        if hasattr(self, 'hand_tracker'):
            confirmed_hand = getattr(self.hand_tracker, 'confirmed_hand', None)
            if confirmed_hand is not None and "lmList" in confirmed_hand:
                self.draw_confirmed_hand_frame(frame, confirmed_hand)

        # 滑鼠控制模式的視覺引導
        if (hasattr(self, 'current_mode_index') and 
            self.modes[self.current_mode_index] == "Mouse Control"):
            self.draw_mouse_control_guide(frame, confirmed_hand)

        # 轉換為Qt格式並顯示
        height, width, channel = frame.shape
        bytes_per_line = 3 * width
        q_image = QImage(frame.data, width, height, bytes_per_line, QImage.Format_RGB888).rgbSwapped()
        pixmap = QPixmap.fromImage(q_image)
        scaled_pixmap = pixmap.scaled(self.cameraLabel.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.cameraLabel.setPixmap(scaled_pixmap)

    def draw_mouse_control_guide(self, frame, confirmed_hand):
        """繪製滑鼠控制引導"""
        height, width = frame.shape[:2]

        # 計算控制區域
        margin_ratio = 0.2
        margin_x = int(width * margin_ratio)
        margin_y = int(height * margin_ratio)

        # 繪製控制區域邊框
        cv2.rectangle(frame, (margin_x, margin_y), (width - margin_x, height - margin_y), 
                     (255, 255, 0), 2)

        # 繪製中心十字線
        center_x = width // 2
        center_y = height // 2
        cv2.line(frame, (center_x - 10, center_y), (center_x + 10, center_y), (255, 255, 0), 2)
        cv2.line(frame, (center_x, center_y - 10), (center_x, center_y + 10), (255, 255, 0), 2)

        # 手部位置檢查
        if confirmed_hand and "lmList" in confirmed_hand:
            try:
                lmList = confirmed_hand["lmList"]
                if len(lmList) > 8:
                    hand_x, hand_y = lmList[8][:2]

                    # 檢查是否在控制區域內
                    in_control_area = (margin_x < hand_x < width - margin_x and 
                                     margin_y < hand_y < height - margin_y)

                    # 狀態提示
                    if in_control_area:
                        cv2.putText(frame, "GOOD", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                    else:
                        cv2.putText(frame, "MOVE TO BLUE AREA", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

                    # 顯示手部位置
                    color = (0, 255, 0) if in_control_area else (0, 255, 255)
                    cv2.circle(frame, (hand_x, hand_y), 6, color, -1)

            except Exception as e:
                log(f"手部位置檢查錯誤: {e}")

        # 底部說明
        cv2.putText(frame, "Keep finger in BLUE area", (10, height - 15), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)

        
    def draw_timer_visual(self, frame):
        """繪製計時器視覺化顯示"""
        if not self.timer_visual_display['show']:
            return
            
        height, width = frame.shape[:2]
        minutes = self.timer_visual_display['minutes']
        
        # 計算顯示框的位置和大小
        box_width = 400
        box_height = 150
        box_x = (width - box_width) // 2
        box_y = (height - box_height) // 2
        
        # 繪製半透明背景
        overlay = frame.copy()
        cv2.rectangle(overlay, (box_x, box_y), (box_x + box_width, box_y + box_height), 
                     (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.7, frame, 0.3, 0, frame)
        
        # 繪製邊框
        cv2.rectangle(frame, (box_x, box_y), (box_x + box_width, box_y + box_height), 
                     (255, 255, 255), 3)
        
        # 顯示時間
        time_text = f"{minutes:02d}:00"
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 3
        thickness = 4
        
        # 計算文字位置（居中）
        (text_width, text_height), baseline = cv2.getTextSize(time_text, font, font_scale, thickness)
        text_x = box_x + (box_width - text_width) // 2
        text_y = box_y + (box_height + text_height) // 2
        
        # 繪製文字陰影
        cv2.putText(frame, time_text, (text_x + 2, text_y + 2), 
                   font, font_scale, (0, 0, 0), thickness + 2)
        
        # 繪製主文字
        cv2.putText(frame, time_text, (text_x, text_y), 
                   font, font_scale, (255, 255, 255), thickness)
        
    def process_hand_gesture(self, hands, detector):
        """處理手勢 - 整合手部追蹤系統 - 支援自定義確認手勢"""
        current_time = time.time()
    
        # 使用手部追蹤系統處理手部確認
        confirmed_hand, is_confirming, progress, status = self.hand_tracker.update(hands, detector, current_time)
    
        # 如果正在確認中或沒有確認的手，不執行手勢控制
        if is_confirming or confirmed_hand is None:
            return
    
        # 檢查手勢鎖定
        if self.is_gesture_locked(current_time):
            return
    
        try:
            hand = confirmed_hand
            fingers = detector.fingersUp(hand)

            # 詳細的手勢調試日誌
            fingers_str = ''.join(['1' if f else '0' for f in fingers])
            log(f"檢測到手勢: {fingers_str}")

            # 檢查模式切換手勢（蠻牛角）- 但不能是確認手勢
            if (self.config.fingers_match(fingers, "mode_switch") and 
                fingers != self.hand_tracker.get_confirmation_gesture()):
                if (current_time - self.last_action_time) > self.cooldown:
                    self.switch_mode()
                    self.last_action_time = current_time
                    self.gesture_locked = True
                    self.lock_start_time = current_time
                    log(f"執行模式切換手勢: {fingers_str}")
                    return

            # 跳過確認手勢，不執行任何控制
            if fingers == self.hand_tracker.get_confirmation_gesture():
                return

            # 根據當前模式處理手勢
            current_mode = self.modes[self.current_mode_index]
            log(f"當前模式: {current_mode}")

            if current_mode == "Timer":
                self.gesture_handler.process_timer_gesture([confirmed_hand], detector, current_time)

            elif current_mode == "Mouse Control":
                try:
                    screen_size = (self.screen().size().width(), self.screen().size().height())
                    lmList = hand["lmList"]

                    # 滑鼠移動檢測
                    should_move = False
                    move_gesture = self.config.get_gesture("mouse_move")
                    if fingers == move_gesture:
                        should_move = True
                    elif (fingers == self.config.get_gesture("mouse_drag_start") and  
                          hasattr(self.mouse_module, 'is_dragging') and 
                          self.mouse_module.is_dragging):
                        should_move = True

                    # 執行滑鼠移動 - 改善版本
                    if should_move and len(lmList) > 8:
                        x1, y1 = lmList[8][:2]  # 食指尖端座標

                        # 關鍵改善：縮小映射區域，避免邊緣問題
                        cam_width, cam_height = 640, 480

                        # 使用更大的邊界，只用中間70%的區域控制整個螢幕
                        margin_ratio = 0.2  # 20% 邊界，比原本的100像素更大
                        margin_x = cam_width * margin_ratio    # 128 像素邊界
                        margin_y = cam_height * margin_ratio   # 96 像素邊界

                        # 有效控制區域：128-512 (x), 96-384 (y)
                        effective_left = margin_x
                        effective_right = cam_width - margin_x
                        effective_top = margin_y
                        effective_bottom = cam_height - margin_y

                        # 重要：座標映射使用縮小的區域
                        x3 = np.interp(x1, (effective_left, effective_right), (0, screen_size[0]))
                        y3 = np.interp(y1, (effective_top, effective_bottom), (0, screen_size[1]))

                        # 邊緣保護：如果手到了邊緣，限制滑鼠移動
                        edge_threshold = 30
                        at_edge = (x1 < edge_threshold or x1 > cam_width - edge_threshold or
                                  y1 < edge_threshold or y1 > cam_height - edge_threshold)

                        if at_edge:
                            # 手在邊緣時，限制滑鼠移動到螢幕邊緣
                            edge_margin = 50  # 螢幕邊緣50像素內
                            x3 = max(edge_margin, min(screen_size[0] - edge_margin, x3))
                            y3 = max(edge_margin, min(screen_size[1] - edge_margin, y3))
                            log(f"邊緣保護：限制滑鼠移動 ({x3:.0f}, {y3:.0f})")

                        # 確保座標在螢幕範圍內
                        x3 = max(0, min(screen_size[0] - 1, x3))
                        y3 = max(0, min(screen_size[1] - 1, y3))

                        # 動態平滑度：邊緣區域更平滑
                        base_smoothening = 7
                        edge_smoothening = 12
                        smoothening = edge_smoothening if at_edge else base_smoothening

                        # 平滑處理
                        if hasattr(self.mouse_module, 'prev_x'):
                            curr_x = self.mouse_module.prev_x + (x3 - self.mouse_module.prev_x) / smoothening
                            curr_y = self.mouse_module.prev_y + (y3 - self.mouse_module.prev_y) / smoothening
                        else:
                            curr_x, curr_y = x3, y3
                            self.mouse_module.prev_x = curr_x
                            self.mouse_module.prev_y = curr_y

                        # 移動滑鼠
                        try:
                            import pyautogui
                            pyautogui.moveTo(curr_x, curr_y)
                            self.mouse_module.prev_x, self.mouse_module.prev_y = curr_x, curr_y

                            # 如果在邊緣，顯示警告
                            if at_edge:
                                self.statusBar().showMessage("⚠️ 手部接近邊緣，請移到中心區域", 1000)

                        except Exception as move_e:
                            log(f"移動滑鼠失敗: {move_e}")

                    # 處理其他滑鼠手勢
                    self.gesture_handler.process_mouse_gesture([confirmed_hand], detector, current_time, screen_size)

                except Exception as mouse_e:
                    log(f"滑鼠控制錯誤: {mouse_e}")

            elif current_mode == "Media Mode":
                self.gesture_handler.process_media_gesture([confirmed_hand], detector, current_time)

        except Exception as e:
            log(f"手勢處理錯誤: {e}")

    
    
    def keyPressEvent(self, event):
        """鍵盤事件處理 - 添加手部追蹤重置"""
        if event.key() == Qt.Key_Q:
            self.close()
        elif event.key() == Qt.Key_R and event.modifiers() == Qt.ControlModifier:
            self.recover_camera()
        elif event.key() == Qt.Key_F5:
            self.recover_camera()
        elif event.key() == Qt.Key_R:  # 新增：R鍵重置手部追蹤
            if hasattr(self, 'hand_tracker'):
                self.hand_tracker.force_reset()
                self.statusBar().showMessage("手部追蹤已重置", 2000)
                log("手動重置手部追蹤")
        elif event.key() == Qt.Key_T and event.modifiers() == Qt.ControlModifier:
            # Ctrl+T 切換總是置頂
            self.toggle_always_on_top()
        elif event.key() == Qt.Key_0 and event.modifiers() == Qt.ControlModifier:
            self.resize(700, 420)  # 緊湊模式
            self.statusBar().showMessage("緊湊模式", 2000)
        elif event.key() == Qt.Key_1 and event.modifiers() == Qt.ControlModifier:
            self.resize(800, 500)  # 小尺寸
            self.statusBar().showMessage("小尺寸", 2000)
        elif event.key() == Qt.Key_2 and event.modifiers() == Qt.ControlModifier:
            self.resize(900, 600)  # 中等尺寸（推薦）
            self.statusBar().showMessage("中等尺寸", 2000)
            
    def on_gesture_detected(self, gesture_name):
        """當檢測到手勢時的回調"""
        self.statusBar().showMessage(f"手勢: {gesture_name}", 2000)
        
    def on_timer_updated(self, remaining_seconds, status):
        """計時器更新回調"""
        # 這個會由定時器自動調用update_timer_display處理
        pass
        
    def on_volume_changed(self, direction):
        """音量改變回調"""
        if direction == "up":
            self.statusBar().showMessage("音量增加", 1000)
        else:
            self.statusBar().showMessage("音量降低", 1000)
            
    def on_mouse_action(self, action, position):
        """滑鼠動作回調"""
        if action == "left_click":
            self.statusBar().showMessage("左鍵點擊", 1000)
        elif action == "right_click":
            self.statusBar().showMessage("右鍵點擊", 1000)
        elif action == "drag_start":
            self.statusBar().showMessage("開始拖拽", 1000)
        elif action == "drag_end":
            self.statusBar().showMessage("結束拖拽", 1000)
                
    def is_gesture_locked(self, current_time):
        """檢查手勢是否被鎖定"""
        if self.gesture_locked:
            if current_time - self.lock_start_time >= self.lock_duration:
                self.gesture_locked = False
                return False
            return True
        return False
        
    def switch_mode(self):
        """切換模式"""
        self.current_mode_index = (self.current_mode_index + 1) % len(self.modes)
        self.update_mode_display()
        self.update_instructions()
        log(f"切換到模式: {self.modes[self.current_mode_index]}")
        
    def update_mode_display(self):
        """更新模式顯示"""
        self.currentModeLabel.setText(f"當前模式: {self.modes[self.current_mode_index]}")
        
        # 根據模式顯示/隱藏相應的控制元件
        if self.modes[self.current_mode_index] == "Timer":
            self.timerFrame.setVisible(True)
        else:
            self.timerFrame.setVisible(False)
            
    def update_instructions(self):
        """操作說明"""
        try:
            # 確保配置是最新的
            if hasattr(self, 'config'):
                self.config.reload_gestures()

            # 動態讀取當前手勢設定並轉換為易讀格式
            def get_gesture_display(gesture_name):
                try:
                    gesture_pattern = self.config.get_gesture(gesture_name)
                    return self.config.fingers_to_string(gesture_pattern)
                except:
                    return "未設定"

            # 取得當前確認手勢
            confirmation_gesture_desc = get_gesture_display("system_confirmation")

            # 建立動態的操作說明
            if self.modes[self.current_mode_index] == "Mouse Control":
                instructions_text = f"""滑鼠控制模式：
🤘 先做確認手勢（{confirmation_gesture_desc}）確認操作手

📱 手勢控制：
- {get_gesture_display("mouse_move")}：移動滑鼠
- {get_gesture_display("mouse_left_click")}：左鍵點擊
- {get_gesture_display("mouse_right_click")}：右鍵點擊
- {get_gesture_display("mouse_drag_start")}：拖拽
- {get_gesture_display("mode_switch")}：切換模式

💡 控制技巧：
• 將食指保持在藍色框框內
• 使用中心區域獲得最精確控制
• 避免手移到攝像頭邊緣
• 看到紅色警告時請移向中心

🎯 最佳使用方式：
• 坐在攝像頭前 50-80cm
• 確保手部完全在畫面中
• 使用較慢的手部動作

🔧 快捷鍵：R=重置手部, Ctrl+R=恢復攝像頭"""
            
            elif self.modes[self.current_mode_index] == "Timer":
                instructions_text = f"""計時器模式：
🤘 先做確認手勢（{confirmation_gesture_desc}）確認操作手
- 伸出1-5指：設定1-5分鐘
- {get_gesture_display("timer_start")}：開始/繼續計時
- {get_gesture_display("timer_pause")}：暫停
- {get_gesture_display("timer_reset")}：重置
- {get_gesture_display("mode_switch")}：切換模式

🔧 快捷鍵：R=重置手部, Ctrl+R=恢復攝像頭"""
            
            elif self.modes[self.current_mode_index] == "Media Mode":
                instructions_text = f"""媒體控制模式：
🤘 先做確認手勢（{confirmation_gesture_desc}）確認操作手
- 拇指向上：音量增加
- 拇指向下：音量降低
- {get_gesture_display("mode_switch")}：切換模式

🔧 快捷鍵：R=重置手部, Ctrl+R=恢復攝像頭"""
            else:
                instructions_text = "未知模式"
    
            # 更新UI顯示
            self.instructionText.setText(instructions_text)
    
            # 添加調試信息
            log(f"手勢提示已更新 - 當前模式: {self.modes[self.current_mode_index]}")
    
        except Exception as e:
            log(f"更新手勢提示時發生錯誤: {e}")
            # 如果出錯，使用預設文字
            fallback_instructions = {
                "Timer": "計時器模式 - 先做確認手勢確認操作手",
                "Mouse Control": "滑鼠控制模式 - 將手保持在藍色區域內", 
                "Media Mode": "媒體控制模式 - 先做確認手勢確認操作手"
            }
            current_mode = self.modes[self.current_mode_index]
            self.instructionText.setText(fallback_instructions.get(current_mode, "未知模式"))

    def refresh_gesture_instructions(self):
        """刷新手勢操作說明 - 專用方法"""
        try:
            log("正在刷新手勢操作說明...")
            
            # 確保配置是最新的
            if hasattr(self, 'config'):
                self.config.reload_gestures()
            
            # 強制更新說明文字
            self.update_instructions()
            
            # 強制重繪指令文字框
            if hasattr(self, 'instructionText'):
                self.instructionText.repaint()
                self.instructionText.update()
            
            # 處理待處理的UI事件
            QApplication.processEvents()
            
            log("手勢操作說明刷新完成")
            
        except Exception as e:
            log(f"刷新手勢操作說明時發生錯誤: {e}")
    
    def delayed_ui_update(self):
        """延遲的UI更新，確保設定檔案已經保存完成"""
        try:
            log("執行延遲UI更新...")
        
            # 重新載入配置
            if hasattr(self, 'config'):
                self.config.reload_gestures()
        
            # 更新UI元素
            self.update_instructions()
            self.update_mode_display()
        
            # 強制重繪
            if hasattr(self, 'instructionText'):
                self.instructionText.repaint()
            if hasattr(self, 'currentModeLabel'):
                self.currentModeLabel.repaint()

            # 處理待處理的事件
            QApplication.processEvents()

            self.statusBar().showMessage("手勢提示已更新", 2000)
            log("延遲UI更新完成")

        except Exception as e:
            log(f"延遲UI更新時發生錯誤: {e}")

    def update_timer_display(self):
        """更新計時器顯示 - 加強錯誤處理"""
        try:
            if self.modes[self.current_mode_index] == "Timer" and hasattr(self, 'timer_module'):
                # 獲取計時器狀態
                remaining_seconds = self.timer_module.get_remaining_seconds()
                minutes, seconds = divmod(int(remaining_seconds), 60)
                
                # 更新LCD顯示
                time_str = f"{minutes:02d}:{seconds:02d}"
                self.timerLCD.display(time_str)
                
                # 更新狀態標籤
                mode = self.timer_module.get_current_mode()
                self.timerStatusLabel.setText(f"狀態: {mode}")
                
                # 檢查計時器是否完成 - 修復音頻問題
                if (hasattr(self.timer_module, 'current_mode') and 
                    self.timer_module.current_mode == 1):  # 計時中
                    
                    if (remaining_seconds <= 0 and 
                        not getattr(self.timer_module, 'timer_finished_notified', False)):
                        
                        self.timer_module.timer_finished_notified = True
                        self.timer_module.current_mode = 3  # 時間到
                        
                        # 安全的音頻播放
                        try:
                            sound_thread = threading.Thread(
                                target=self.timer_module.play_timer_alert, 
                                daemon=True
                            )
                            sound_thread.start()
                        except Exception as audio_e:
                            log(f"音頻播放失敗: {audio_e}")
                            # 備用通知方式
                            self.statusBar().showMessage("⏰ 時間到了！", 5000)
                        
                        log("計時器完成！")
                
                # 根據狀態改變顏色
                if self.timer_module.is_finished():
                    self.timerLCD.setStyleSheet("""
                        QLCDNumber {
                            background-color: rgb(37, 36, 36);
                            color: #ff0000;
                            border: 2px solid #ff0000;
                            border-radius: 5px;
                        }
                    """)
                elif remaining_seconds <= 30:  # 最後30秒
                    self.timerLCD.setStyleSheet("""
                        QLCDNumber {
                            background-color: rgb(37, 36, 36);
                            color: #ffaa00;
                            border: 2px solid #ffaa00;
                            border-radius: 5px;
                        }
                    """)
                else:
                    self.timerLCD.setStyleSheet("""
                        QLCDNumber {
                            background-color: rgb(37, 36, 36);
                            color: rgb(111, 154, 218);
                            border: 2px solid rgb(111, 154, 218);
                            border-radius: 5px;
                        }
                    """)
        except Exception as e:
            log(f"更新計時器顯示錯誤: {e}")
            
    def open_settings(self):
        """開啟設定界面 - 完整修復版本，確保UI更新"""
        try:
            log("===== 開始設定流程 =====")
            
            # 導入Qt設定界面
            from qt_gesture_settings import open_qt_settings
            
            # 暫停攝像頭
            camera_was_running = False
            if hasattr(self, 'camera_thread') and self.camera_thread:
                camera_was_running = getattr(self.camera_thread, 'running', False)
                if camera_was_running:
                    log("暫停攝像頭")
                    self.camera_thread.running = False
                    QApplication.processEvents()
                    time.sleep(0.3)
            
            # 開啟設定對話框
            try:
                log("開啟設定對話框...")
                self.setEnabled(False)
                settings_result = open_qt_settings(self)
                log(f"設定對話框結果: {settings_result}")
            finally:
                self.setEnabled(True)
                QApplication.processEvents()
            
            # 無論結果如何，都強制重新載入設定和更新UI
            log("===== 開始重新載入所有設定和更新UI =====")
            self.force_reload_all_configs()
            
            # 額外的UI更新步驟
            log("===== 執行額外的UI更新 =====")
            try:
                # 延遲一點時間確保檔案已保存
                QTimer.singleShot(200, self.delayed_ui_update)
            except Exception as ui_e:
                log(f"延遲UI更新設定失敗: {ui_e}")
            
            # 恢復攝像頭
            if camera_was_running:
                log("恢復攝像頭")
                self.ensure_camera_running()
            
            log("===== 設定流程完成 =====")
            
        except Exception as e:
            log(f"設定功能發生錯誤: {e}")
            self.ensure_camera_running()
            QMessageBox.critical(self, "錯誤", f"設定功能錯誤: {str(e)}")
    
    def force_reload_all_configs(self):
        """強制重新載入所有配置"""
        try:
            log("1. 重新載入主配置...")
            # 強制重新讀取檔案
            if hasattr(self, 'config') and hasattr(self.config, 'config_file') and os.path.exists(self.config.config_file):
                log(f"重新讀取設定檔: {self.config.config_file}")
                
                # 直接重新建立 GestureConfig 實例
                from gesture_config import GestureConfig
                self.config = GestureConfig()
                log("主配置重新建立完成")
            
            log("2. 重新載入手勢處理器配置...")
            if hasattr(self, 'gesture_handler') and self.gesture_handler:
                # 重新建立手勢處理器的配置實例
                from gesture_config import GestureConfig
                self.gesture_handler.config = GestureConfig()
                log("手勢處理器配置重新建立完成")
            
            log("3. 重新載入模組配置...")
            if hasattr(self, 'timer_module') and self.timer_module:
                from gesture_config import GestureConfig
                self.timer_module.config = GestureConfig()
                log("計時器模組配置重新建立完成")
            
            if hasattr(self, 'mouse_module') and self.mouse_module:
                from gesture_config import GestureConfig
                self.mouse_module.config = GestureConfig()
                log("滑鼠模組配置重新建立完成")
            
            log("4. 重新更新UI顯示...")
            # 重新更新所有相關的UI元素
            self.update_instructions()  # 更新手勢提示
            self.update_mode_display()  # 更新模式顯示
            
            # 強制處理事件確保更新
            for i in range(10):
                QApplication.processEvents()
                time.sleep(0.01)
            
            self.statusBar().showMessage("手勢設定和UI已全部重新載入", 4000)
            log("===== 所有配置和UI重新載入完成 =====")
            
        except Exception as e:
            log(f"強制重新載入配置時發生錯誤: {e}")
            self.statusBar().showMessage("設定重新載入時發生錯誤", 3000)

    def get_gestures_hash(self):
        """取得當前手勢設定的哈希值，用於檢測變化"""
        try:
            import hashlib
            import json
            gestures_str = json.dumps(self.config.get_all_gestures(), sort_keys=True)
            return hashlib.md5(gestures_str.encode()).hexdigest()
        except:
            return str(hash(str(self.config.get_all_gestures())))
    
    def ensure_camera_running(self):
        """確保攝像頭正在運行 - 增強版本"""
        try:
            if hasattr(self, 'camera_thread') and self.camera_thread:
                if not self.camera_thread.isRunning():
                    log("檢測到攝像頭線程未運行，嘗試重新啟動")
                    self.restart_camera_thread()
                elif not getattr(self.camera_thread, 'running', False):
                    log("攝像頭線程運行但狀態為停止，恢復運行狀態")
                    self.camera_thread.running = True
                    
                    # 強制觸發幾次事件處理，確保攝像頭恢復
                    for i in range(5):
                        QApplication.processEvents()
                        time.sleep(0.05)
                    
                    log("攝像頭狀態已恢復")
                else:
                    log("攝像頭狀態正常")
            else:
                log("攝像頭線程不存在，嘗試重新創建")
                self.restart_camera_thread()
        except Exception as e:
            log(f"確保攝像頭運行時發生錯誤: {e}")
    
    def restart_camera_thread(self):
        """重新啟動攝像頭線程 - 增強版本"""
        try:
            log("重新啟動攝像頭線程...")
            
            # 停止舊的線程
            if hasattr(self, 'camera_thread') and self.camera_thread:
                self.camera_thread.stop()
                self.camera_thread.wait(2000)  # 等待最多2秒
                self.camera_thread.deleteLater()
            
            # 創建新的攝像頭線程
            self.camera_thread = CameraThread()
            self.camera_thread.frameReady.connect(self.update_camera_frame)
            self.camera_thread.handDetected.connect(self.process_hand_gesture)
            self.camera_thread.start()
            
            # 等待線程啟動
            if self.camera_thread.wait(1000):
                log("攝像頭線程重新啟動完成")
            else:
                log("攝像頭線程啟動超時")
            
        except Exception as e:
            log(f"重新啟動攝像頭線程失敗: {e}")
    
    def recover_camera(self):
        """手動恢復攝像頭功能"""
        try:
            log("手動恢復攝像頭功能被觸發")
            
            # 顯示恢復訊息
            self.statusBar().showMessage("正在恢復攝像頭...", 2000)
            
            # 強制恢復攝像頭
            self.ensure_camera_running()
            
            # 強制刷新畫面
            QApplication.processEvents()
            
            self.statusBar().showMessage("攝像頭已恢復 (快捷鍵: Ctrl+R)", 3000)
            log("手動攝像頭恢復完成")
            
        except Exception as e:
            log(f"手動恢復攝像頭時發生錯誤: {e}")
            self.statusBar().showMessage("攝像頭恢復失敗", 3000)
    
    def draw_confirmed_hand_frame(self, frame, hand):
        """為確認的操作手繪製綠色框框"""
        try:
            lm_list = hand["lmList"]
            if len(lm_list) < 21:  # 確保有足夠的手部關鍵點
                return

            # 計算手部邊界框
            x_coords = [lm[0] for lm in lm_list]
            y_coords = [lm[1] for lm in lm_list]

            min_x, max_x = min(x_coords), max(x_coords)
            min_y, max_y = min(y_coords), max(y_coords)

            # 擴大邊界框，讓框框更明顯
            margin = 30
            min_x = max(0, min_x - margin)
            min_y = max(0, min_y - margin)
            max_x = min(frame.shape[1], max_x + margin)
            max_y = min(frame.shape[0], max_y + margin)

            # 繪製綠色邊界框 - 粗線條
            cv2.rectangle(frame, (min_x, min_y), (max_x, max_y), (0, 255, 0), 4)

            # 在框框四個角落繪製小方塊，增加視覺效果
            corner_size = 15
            corner_thickness = 3

            # 左上角
            cv2.line(frame, (min_x, min_y), (min_x + corner_size, min_y), (0, 255, 0), corner_thickness)
            cv2.line(frame, (min_x, min_y), (min_x, min_y + corner_size), (0, 255, 0), corner_thickness)

            # 右上角
            cv2.line(frame, (max_x, min_y), (max_x - corner_size, min_y), (0, 255, 0), corner_thickness)
            cv2.line(frame, (max_x, min_y), (max_x, min_y + corner_size), (0, 255, 0), corner_thickness)

            # 左下角
            cv2.line(frame, (min_x, max_y), (min_x + corner_size, max_y), (0, 255, 0), corner_thickness)
            cv2.line(frame, (min_x, max_y), (min_x, max_y - corner_size), (0, 255, 0), corner_thickness)

            # 右下角
            cv2.line(frame, (max_x, max_y), (max_x - corner_size, max_y), (0, 255, 0), corner_thickness)
            cv2.line(frame, (max_x, max_y), (max_x, max_y - corner_size), (0, 255, 0), corner_thickness)

            # 不顯示中心標記，只保留綠色框框

        except Exception as e:
            log(f"繪製確認手框框錯誤: {e}")

def force_reload_and_refresh(self):
    """強制重新載入並刷新信息"""
    try:
        # 執行強制重載
        self.force_reload_all_configs()
        
        # 延遲顯示更新後的調試對話框
        QTimer.singleShot(500, lambda: self.show_gesture_debug_dialog())
        
        self.statusBar().showMessage("配置已重載，調試信息已更新", 3000)
        
    except Exception as e:
        log(f"強制重載和刷新時發生錯誤: {e}")
        QMessageBox.critical(self, "錯誤", f"強制重載失敗:\n{str(e)}")
    


def main():
    """主函數"""
    print("=== 開始執行main函數 ===")
    
    # 設定 PyAutoGUI 安全模式（macOS 相容性）
    try:
        import pyautogui
        pyautogui.FAILSAFE = False  # 防止滑鼠移到角落觸發退出
        pyautogui.PAUSE = 0.01      # 減少延遲
    except ImportError:
        print("警告: PyAutoGUI 不可用，滑鼠和媒體控制功能將受限")
    
    app = QApplication(sys.argv)
    print("QApplication 建立完成")
    
    # 設置應用程式樣式
    app.setStyle('Fusion')
    print("樣式設定完成")
    
    # 設置深色主題 - macOS 相容性調整
    print("設定深色主題...")
    palette = QPalette()
    
    # 針對不同平台調整顏色
    import platform
    if platform.system() == "Darwin":  # macOS
        # macOS 使用稍微淺一點的顏色，避免顯示問題
        palette.setColor(QPalette.Window, QColor(50, 50, 50))
        palette.setColor(QPalette.Base, QColor(35, 35, 35))
    else:
        # Windows/Linux 使用原始顏色
        palette.setColor(QPalette.Window, QColor(43, 43, 43))
        palette.setColor(QPalette.Base, QColor(30, 30, 30))
    
    palette.setColor(QPalette.WindowText, Qt.white)
    palette.setColor(QPalette.AlternateBase, QColor(43, 43, 43))
    palette.setColor(QPalette.ToolTipBase, Qt.black)
    palette.setColor(QPalette.ToolTipText, Qt.white)
    palette.setColor(QPalette.Text, Qt.white)
    palette.setColor(QPalette.Button, QColor(43, 43, 43))
    palette.setColor(QPalette.ButtonText, Qt.white)
    palette.setColor(QPalette.BrightText, Qt.red)
    palette.setColor(QPalette.Link, QColor(42, 130, 218))
    palette.setColor(QPalette.Highlight, QColor(42, 130, 218))
    palette.setColor(QPalette.HighlightedText, Qt.black)
    app.setPalette(palette)
    print("深色主題設定完成")
    
    try:
        # 創建並顯示主視窗
        print("=== 創建主視窗 ===")
        window = GestureMainWindow()
        print("=== 主視窗創建完成，準備顯示 ===")
        
        window.show()
        print("=== 視窗已呼叫show() ===")
        
        window.raise_()
        window.activateWindow()
        print("=== 視窗已啟動 ===")
        
        print("=== 進入事件循環 ===")
        sys.exit(app.exec_())
        
    except Exception as e:
        print(f"程式執行錯誤: {e}")
        import traceback
        traceback.print_exc()
        
        # 顯示錯誤對話框
        try:
            error_dialog = QMessageBox()
            error_dialog.setIcon(QMessageBox.Critical)
            error_dialog.setWindowTitle("程式錯誤")
            error_dialog.setText(f"程式發生錯誤：\n{str(e)}")
            error_dialog.setDetailedText(traceback.format_exc())
            error_dialog.exec_()
        except:
            pass
        
        sys.exit(1)


if __name__ == "__main__":
    main()