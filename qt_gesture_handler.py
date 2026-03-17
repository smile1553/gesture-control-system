from PyQt5.QtCore import QObject, pyqtSignal

from utils import log
from gesture_config import GestureConfig

# 導入跨平台音量控制
try:
    from cross_platform_volume import get_volume_controller
    VOLUME_CONTROLLER_AVAILABLE = True
    log("跨平台音量控制載入成功")
except ImportError:
    VOLUME_CONTROLLER_AVAILABLE = False
    log("跨平台音量控制不可用，將使用備用方案")
    
    # 備用方案：使用 pyautogui
    try:
        import pyautogui
        PYAUTOGUI_AVAILABLE = True
        log("pyautogui 音量控制可用")
    except ImportError:
        PYAUTOGUI_AVAILABLE = False
        log("pyautogui 不可用")


class QtGestureHandler(QObject):
    """Qt手勢處理器，整合所有手勢功能 - 支援自定義確認手勢"""
    
    # 信號定義
    modeChanged = pyqtSignal(str)
    timerUpdated = pyqtSignal(int, str)
    gestureDetected = pyqtSignal(str)
    volumeChanged = pyqtSignal(str)
    mouseAction = pyqtSignal(str, tuple)
    timerSetVisual = pyqtSignal(int)
    
    def __init__(self, timer_module, mouse_module):
        super().__init__()
        self.timer_module = timer_module
        self.mouse_module = mouse_module
        self.config = GestureConfig()
        
        # 媒體控制變數
        self.last_volume_time = 0
        self.volume_cooldown = 0.8
        self.volume_step_count = 2
        self._volume_processing = False
        
        # 初始化跨平台音量控制
        self.init_volume_control()

    def update_config(self):
        """更新配置"""
        try:
            # 重新創建配置實例
            from gesture_config import GestureConfig
            self.config = GestureConfig()
            log("QtGestureHandler: 配置已更新")
        except Exception as e:
            log(f"QtGestureHandler: 配置更新失敗 - {e}")
    
    def reload_config(self):
        """重新載入配置"""
        try:
            self.config.reload_gestures()
            log("QtGestureHandler: 配置已重新載入")
        except Exception as e:
            log(f"QtGestureHandler: 配置重新載入失敗 - {e}")
        
    def init_volume_control(self):
        """初始化跨平台音量控制"""
        try:
            if VOLUME_CONTROLLER_AVAILABLE:
                self.volume_controller = get_volume_controller()
                self.volume_available = self.volume_controller.is_available()
                
                if self.volume_available:
                    volume_info = self.volume_controller.get_system_info()
                    log(f"音量控制初始化成功 - {volume_info['system']}")
                    if volume_info['system'] == 'Darwin':
                        log(f"當前音量: {volume_info['current_volume']}%")
                    else:
                        log("使用系統按鍵控制音量")
                else:
                    log("音量控制在此系統上不可用")
                    
            elif PYAUTOGUI_AVAILABLE:
                self.volume_controller = None
                self.volume_available = True
                log("使用 pyautogui 作為音量控制備用方案")
                
            else:
                self.volume_controller = None
                self.volume_available = False
                log("沒有可用的音量控制方法")
                
        except Exception as e:
            log(f"音量控制初始化失敗: {e}")
            self.volume_controller = None
            self.volume_available = False
        
    def process_timer_gesture(self, hands, detector, current_time):
        """處理計時器手勢"""
        if not hands:
            return
            
        hand = hands[0]
        try:
            fingers = detector.fingersUp(hand)
            gesture = self.timer_module._detect_finger_count_and_gesture(fingers)
            
            if gesture is None:
                return
                
            # 檢查冷卻時間
            if (current_time - self.timer_module.last_action_time) <= self.timer_module.cooldown:
                return
                
            # 設定時間模式
            if self.timer_module.current_mode == 0:
                if isinstance(gesture, int) and 1 <= gesture <= 5:
                    self.timer_module.target_minutes = gesture
                    self.timer_module.last_action_time = current_time
                    self.gestureDetected.emit(f"設定 {gesture} 分鐘")
                    self.timerSetVisual.emit(gesture)
                    log(f"計時器: 設定為 {gesture} 分鐘")
                    
                elif gesture == "start" and self.timer_module.target_minutes > 0:
                    self.timer_module.start_time = current_time
                    self.timer_module.current_mode = 1
                    self.timer_module.timer_finished_notified = False
                    self.timer_module.last_action_time = current_time
                    self.gestureDetected.emit("開始計時")
                    log(f"計時器: 開始倒數 {self.timer_module.target_minutes} 分鐘")
                    
            # 計時/暫停/結束模式
            else:
                if gesture == "pause":
                    if self.timer_module.current_mode == 1:
                        self.timer_module.remaining_time = self.timer_module.get_remaining_time()
                        self.timer_module.current_mode = 2
                        self.gestureDetected.emit("暫停計時")
                        self.timer_module.last_action_time = current_time
                        log("計時器: 暫停計時")
                    else:
                        if self.timer_module.current_mode == 2:
                            self.gestureDetected.emit("已在暫停狀態")
                        else:
                            self.gestureDetected.emit("無法暫停")

                elif gesture == "start":
                    if self.timer_module.current_mode == 2:
                        self.timer_module.start_time = current_time - ((self.timer_module.target_minutes * 60) - self.timer_module.remaining_time)
                        self.timer_module.current_mode = 1
                        self.gestureDetected.emit("繼續計時")
                        self.timer_module.last_action_time = current_time
                        log("計時器: 繼續計時")
                    else:
                        if self.timer_module.current_mode == 1:
                            self.gestureDetected.emit("已在計時中")
                        else:
                            self.gestureDetected.emit("無法開始")
                    
                elif gesture == "reset":
                    if self.timer_module.current_mode == 1:
                        log("計時器: 倒數中無法直接重置，請先暫停計時")
                        self.gestureDetected.emit("請先暫停計時")
                        return
                        
                    elif self.timer_module.current_mode in [2, 3]:
                        self.timer_module.target_minutes = 0
                        self.timer_module.start_time = None
                        self.timer_module.remaining_time = 0
                        self.timer_module.current_mode = 0
                        self.timer_module.timer_finished_notified = False
                        self.timer_module.last_action_time = current_time
                        self.gestureDetected.emit("重置計時器")
                        log("計時器: 重置到設定階段")
            
            # 更新狀態
            self.timer_module.update_timer_state()
            remaining = self.timer_module.get_remaining_seconds()
            status = self.timer_module.get_current_mode()
            self.timerUpdated.emit(int(remaining), status)
            
        except Exception as e:
            log(f"計時器手勢處理錯誤: {e}")
            
    def process_mouse_gesture(self, hands, detector, current_time, screen_size):
        """處理滑鼠控制手勢"""
        if not hands:
            if self.mouse_module.is_dragging:
                try:
                    import pyautogui
                    pyautogui.mouseUp()
                    self.mouse_module.is_dragging = False
                    self.mouseAction.emit("drag_end", (0, 0))
                    log("滑鼠控制: 無手部，釋放拖拽")
                except:
                    pass
            return
            
        hand = hands[0]
        try:
            fingers = detector.fingersUp(hand)
            lmList = hand["lmList"]
            
            # 獲取當前手勢配置
            mouse_left_click = self.config.get_gesture("mouse_left_click")
            mouse_right_click = self.config.get_gesture("mouse_right_click")
            mouse_drag_start = self.config.get_gesture("mouse_drag_start")
            
            # 拖拽狀態下的處理
            if self.mouse_module.is_dragging:
                if fingers == mouse_drag_start:
                    log("維持拖拽狀態")
                else:
                    if self._can_perform_mouse_action(current_time):
                        try:
                            import pyautogui
                            pyautogui.mouseUp()
                            self.mouse_module.is_dragging = False
                            self.mouseAction.emit("drag_end", pyautogui.position())
                            self.gestureDetected.emit("結束拖拽")
                            self._update_mouse_action_time(current_time)
                            log("滑鼠控制: 結束拖拽")
                        except Exception as e:
                            log(f"結束拖拽失敗: {e}")
                return
            
            # 非拖拽狀態的手勢處理
            if self._can_perform_mouse_action(current_time):
                
                # 左鍵點擊
                if fingers == mouse_left_click:
                    try:
                        import pyautogui
                        pyautogui.click()
                        self._update_mouse_action_time(current_time)
                        self.mouseAction.emit("left_click", pyautogui.position())
                        self.gestureDetected.emit("左鍵點擊")
                        log("滑鼠控制: 左鍵點擊")
                    except Exception as e:
                        log(f"左鍵點擊失敗: {e}")
                        
                # 右鍵點擊
                elif fingers == mouse_right_click:
                    try:
                        import pyautogui
                        pyautogui.rightClick()
                        self._update_mouse_action_time(current_time)
                        self.mouseAction.emit("right_click", pyautogui.position())
                        self.gestureDetected.emit("右鍵點擊")
                        log("滑鼠控制: 右鍵點擊")
                    except Exception as e:
                        log(f"右鍵點擊失敗: {e}")
                        
                # 開始拖拽
                elif fingers == mouse_drag_start:
                    try:
                        import pyautogui
                        pyautogui.mouseDown()
                        self.mouse_module.is_dragging = True
                        self.mouse_module.drag_start_time = current_time
                        self._update_mouse_action_time(current_time)
                        self.mouseAction.emit("drag_start", pyautogui.position())
                        self.gestureDetected.emit("開始拖拽")
                        log("滑鼠控制: 開始拖拽")
                    except Exception as e:
                        log(f"開始拖拽失敗: {e}")
                        
        except Exception as e:
            log(f"滑鼠手勢處理錯誤: {e}")
            # 錯誤時確保拖拽狀態正常
            if getattr(self.mouse_module, 'is_dragging', False):
                try:
                    import pyautogui
                    pyautogui.mouseUp()
                    self.mouse_module.is_dragging = False
                    log("因錯誤而結束拖拽")
                except:
                    pass
    
    def _can_perform_mouse_action(self, current_time):
        """統一的滑鼠動作冷卻檢查"""
        return (current_time - self.mouse_module.last_action_time) > self.mouse_module.cooldown
    
    def _update_mouse_action_time(self, current_time):
        """更新滑鼠動作時間"""
        self.mouse_module.last_action_time = current_time
            
    def process_media_gesture(self, hands, detector, current_time):
        """處理媒體控制手勢"""
        if not hands:
            self._volume_processing = False
            return
            
        hand = hands[0]
        try:
            fingers = detector.fingersUp(hand)
            lmList = hand["lmList"]
            
            # 音量控制 - 只有拇指
            if fingers == [1, 0, 0, 0, 0]:
                if ((current_time - self.last_volume_time) > self.volume_cooldown and 
                    not self._volume_processing):
                    
                    self._volume_processing = True
                    
                    thumb_tip = lmList[4]
                    thumb_joint = lmList[3]
                    
                    # 判斷拇指方向
                    if thumb_tip[1] < thumb_joint[1]:  # 拇指向上
                        success = self._volume_up()
                        if success:
                            self.volumeChanged.emit("up")
                            self.gestureDetected.emit("音量增加")
                            self.last_volume_time = current_time
                            log(f"音量+ (調整{self.volume_step_count}次)")
                        else:
                            log("音量增加失敗")
                            
                    elif thumb_tip[1] > thumb_joint[1]:  # 拇指向下
                        success = self._volume_down()
                        if success:
                            self.volumeChanged.emit("down")
                            self.gestureDetected.emit("音量降低")
                            self.last_volume_time = current_time
                            log(f"音量- (調整{self.volume_step_count}次)")
                        else:
                            log("音量降低失敗")
                    
                    self._volume_processing = False
            else:
                self._volume_processing = False
                            
        except Exception as e:
            log(f"媒體手勢處理錯誤: {e}")
            self._volume_processing = False
    
    def check_gesture_conflicts(self, hands, detector, current_time):
        """檢查手勢與確認手勢和模式切換手勢的衝突"""
        if not hands:
            return None
            
        hand = hands[0]
        try:
            fingers = detector.fingersUp(hand)
            
            # 取得系統關鍵手勢
            confirmation_gesture = self.config.get_confirmation_gesture()
            mode_switch_gesture = self.config.get_gesture("mode_switch")
            
            # 檢查是否為確認手勢
            if fingers == confirmation_gesture:
                return "confirmation"
            
            # 檢查是否為模式切換手勢
            if fingers == mode_switch_gesture:
                return "mode_switch"
                
            return None
            
        except Exception as e:
            log(f"手勢衝突檢查錯誤: {e}")
            return None
    
    def _volume_up(self):
        """跨平台音量增加"""
        try:
            if not self.volume_available:
                log("音量控制不可用")
                return False
                
            if self.volume_controller:
                return self.volume_controller.volume_up(self.volume_step_count)
            else:
                import pyautogui
                for _ in range(self.volume_step_count):
                    pyautogui.press('volumeup')
                    import time
                    time.sleep(0.05)
                return True
                
        except Exception as e:
            log(f"音量增加失敗: {e}")
            return False
    
    def _volume_down(self):
        """跨平台音量降低"""
        try:
            if not self.volume_available:
                log("音量控制不可用")
                return False
                
            if self.volume_controller:
                return self.volume_controller.volume_down(self.volume_step_count)
            else:
                import pyautogui
                for _ in range(self.volume_step_count):
                    pyautogui.press('volumedown')
                    import time
                    time.sleep(0.05)
                return True
                
        except Exception as e:
            log(f"音量降低失敗: {e}")
            return False
    
    def set_volume_step_count(self, step_count):
        """設置音量調整的步階數量"""
        self.volume_step_count = max(1, min(10, step_count))
        log(f"音量調整步階設定為: {self.volume_step_count}")
        
        if self.volume_controller:
            try:
                volume_percentage_step = step_count * 5
                self.volume_controller.volume_step = volume_percentage_step
                log(f"音量控制器步長設定為: {volume_percentage_step}%")
            except Exception as e:
                log(f"設定音量控制器步長失敗: {e}")
    
    def get_volume_info(self):
        """獲取音量系統資訊"""
        try:
            if self.volume_controller:
                return self.volume_controller.get_system_info()
            else:
                import platform
                return {
                    "system": platform.system(),
                    "available": self.volume_available,
                    "current_volume": "系統控制",
                    "volume_step": self.volume_step_count,
                    "controller_type": "pyautogui備用方案"
                }
        except Exception as e:
            log(f"獲取音量資訊失敗: {e}")
            return {
                "system": "錯誤",
                "available": False,
                "current_volume": "未知",
                "volume_step": 0,
                "error": str(e)
            }