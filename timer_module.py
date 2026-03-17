import cv2
import time
import threading
import subprocess
import os
from utils import log
from gesture_config import GestureConfig

try:
    import winsound
    SOUND_AVAILABLE = True
    SOUND_TYPE = "windows"
except ImportError:
    try:
        import os
        import subprocess
        SOUND_AVAILABLE = True
        SOUND_TYPE = "macos"
    except:
        SOUND_AVAILABLE = False
        SOUND_TYPE = "none"

class TimerModule:
    def __init__(self):
        self.modes = ["設定時間", "倒數計時", "暫停", "時間到"]
        self.current_mode = 0
        self.target_minutes = 0
        self.start_time = None
        self.pause_time = None
        self.elapsed_time = 0
        self.remaining_time = 0
        self.last_action_time = time.time()
        self.cooldown = 0.8
        
        # 載入手勢設定
        self.config = GestureConfig()
        self.last_config_reload = time.time()
        self.config_reload_interval = 2.0
        
        # 計時器完成狀態追蹤
        self.just_finished = False
        self.last_remaining_time = None
        self.timer_finished_notified = False
        
        # 音頻執行緒安全
        self._audio_lock = threading.Lock()
        self._audio_playing = False
        
        # 聲音系統
        self.sound_available = self.init_sound_system()
        
    def init_sound_system(self):
        """初始化聲音系統"""
        try:
            if SOUND_TYPE == "windows":
                winsound.Beep(1000, 50)  # 短暫測試音
                return True
            elif SOUND_TYPE == "macos":
                # 測試 macOS 音效
                result = subprocess.run(
                    ["afplay", "/System/Library/Sounds/Glass.aiff"],
                    timeout=1,
                    capture_output=True,
                    check=False
                )
                return True
            else:
                return False
        except Exception as e:
            log(f"聲音系統不可用: {e}")
            return False
    
    def play_timer_alert(self):
        """跨平台計時器提醒聲音"""
        # 防止多個音頻執行緒同時執行
        if self._audio_playing:
            return
            
        with self._audio_lock:
            if self._audio_playing:
                return
            self._audio_playing = True
        
        try:
            if SOUND_TYPE == "windows":
                # Windows 系統
                import winsound
                for i in range(3):
                    winsound.Beep(1000, 300)
                    time.sleep(0.1)
                    
            elif SOUND_TYPE == "macos":
                # Mac 系統使用系統音效
                sounds = [
                    "/System/Library/Sounds/Glass.aiff",
                    "/System/Library/Sounds/Ping.aiff",
                    "/System/Library/Sounds/Pop.aiff"
                ]
                
                for i in range(3):
                    for sound_file in sounds:
                        if os.path.exists(sound_file):
                            try:
                                # 使用 subprocess 但加上超時和錯誤處理
                                result = subprocess.run(
                                    ["afplay", sound_file],
                                    timeout=2,  # 2秒超時
                                    capture_output=True,
                                    check=False
                                )
                                time.sleep(0.2)
                                break
                            except subprocess.TimeoutExpired:
                                log("音效播放超時")
                                continue
                            except Exception as e:
                                log(f"播放 {sound_file} 失敗: {e}")
                                continue
                    else:
                        # 如果所有音效都失敗，使用終端響鈴
                        print('\a')
                        time.sleep(0.2)
            else:
                # 備用方案：終端響鈴
                for i in range(5):
                    print('\a')
                    time.sleep(0.1)
                
            log("🔊 計時器提醒音播放完成")
            
        except Exception as e:
            log(f"播放計時器提醒音失敗: {e}")
            # 最終備用方案
            try:
                for i in range(3):
                    print('\a')
                    time.sleep(0.2)
            except:
                pass
        finally:
            # 確保重置播放狀態
            with self._audio_lock:
                self._audio_playing = False
        
    def reload_config_if_needed(self, current_time):
        """定期重新載入設定檔案"""
        if current_time - self.last_config_reload > self.config_reload_interval:
            self.config.reload_gestures()
            self.last_config_reload = current_time
        
    def format_time(self, seconds):
        """格式化時間顯示為 MM:SS 格式"""
        if seconds < 0:
            seconds = 0
        minutes, seconds = divmod(int(seconds), 60)
        return f"{minutes:02d}:{seconds:02d}"
    
    def get_remaining_time(self):
        """獲取剩餘時間（秒）"""
        if self.current_mode == 0:  # 設定時間模式
            return self.target_minutes * 60
        elif self.current_mode == 1:  # 倒數計時中
            if self.start_time is None:
                return self.target_minutes * 60
            elapsed = time.time() - self.start_time
            remaining = (self.target_minutes * 60) - elapsed
            
            # 檢測歸零並播放聲音
            if remaining <= 0 and not self.timer_finished_notified:
                self.timer_finished_notified = True
                self.current_mode = 3  # 時間到
                log("計時器: 時間到！")
                
                # 在新線程中播放聲音，避免阻塞 - 增加安全檢查
                try:
                    sound_thread = threading.Thread(
                        target=self.play_timer_alert, 
                        daemon=True,
                        name="TimerAlertThread"
                    )
                    sound_thread.start()
                except Exception as e:
                    log(f"創建音頻執行緒失敗: {e}")
                    # 直接在主線程播放備用音效
                    try:
                        print('\a' * 3)
                    except:
                        pass
                
                return 0
            return remaining if remaining > 0 else 0
        elif self.current_mode == 2:  # 暫停
            return self.remaining_time
        elif self.current_mode == 3:  # 時間到
            return 0
        return 0
    
    def update_timer_state(self):
        """更新計時器狀態"""
        current_remaining = self.get_remaining_time()
        
        # 檢查是否剛完成
        if (self.last_remaining_time is not None and 
            self.last_remaining_time > 0 and 
            current_remaining <= 0 and 
            not self.timer_finished_notified):
            
            self.just_finished = True
            self.timer_finished_notified = True
            log("計時器: 檢測到時間到！")
            
            # 播放聲音
            try:
                sound_thread = threading.Thread(
                    target=self.play_timer_alert, 
                    daemon=True,
                    name="TimerAlertThread"
                )
                sound_thread.start()
            except Exception as e:
                log(f"音頻執行緒啟動失敗: {e}")
                print('\a' * 3)
        
        # 更新上次剩餘時間
        self.last_remaining_time = current_remaining
        
        # 傳統的狀態更新邏輯
        if self.current_mode == 1:  # 倒數計時中
            if self.start_time is not None:
                elapsed = time.time() - self.start_time
                remaining = (self.target_minutes * 60) - elapsed
                if remaining <= 0:
                    self.current_mode = 3  # 時間到
    
    def is_timer_finished(self):
        """檢查計時器是否已完成（歸零）"""
        return self.current_mode == 3
    
    def reset_finish_notification(self):
        """重置完成通知狀態（當計時器重新開始時）"""
        self.just_finished = False
        self.timer_finished_notified = False
        log("計時器: 重置完成通知狀態")
    
    def _detect_finger_count_and_gesture(self, fingers):
        """檢測手指數量和特殊手勢"""
        # 先檢查特殊手勢
        if self.config.fingers_match(fingers, "timer_start"):
            return "start"  # 拇指+食指：開始/繼續
        elif self.config.fingers_match(fingers, "timer_reset"):
            return "reset"  # 中指：重置
        elif self.config.fingers_match(fingers, "timer_pause"):
            return "pause"  # 握拳：暫停
        
        # 檢查數字手勢（1-5指）
        finger_count = sum(fingers)
        if finger_count >= 1 and finger_count <= 5:
            # 檢查是否符合標準數字手勢
            if self.config.fingers_match(fingers, "timer_add_1min"):
                return 1
            elif self.config.fingers_match(fingers, "timer_add_2min"):
                return 2
            elif self.config.fingers_match(fingers, "timer_add_3min"):
                return 3
            elif self.config.fingers_match(fingers, "timer_add_4min"):
                return 4
            elif self.config.fingers_match(fingers, "timer_add_5min"):
                return 5
            # else:
                # 如果不是標準手勢，就按手指數量來
                # return finger_count
        
        return None
    
    def _draw_timer_display(self, img_display):
        """繪製計時器顯示信息"""
        if self.current_mode == 3:  # 時間到
            overlay = img_display.copy()
            cv2.rectangle(overlay, (0, 0), (img_display.shape[1], img_display.shape[0]), (0, 0, 0), -1)
            cv2.addWeighted(overlay, 0.7, img_display, 0.3, 0, img_display)
        
            text = "時間到了!!!!!"
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 2.5
            thickness = 5

            (text_width, text_height), baseline = cv2.getTextSize(text, font, font_scale, thickness)
            center_x = (img_display.shape[1] - text_width) // 2
            center_y = (img_display.shape[0] + text_height) // 2

            cv2.putText(img_display, text, (center_x + 3, center_y + 3), 
                       font, font_scale, (0, 0, 0), thickness + 2)

            cv2.putText(img_display, text, (center_x, center_y), 
                       font, font_scale, (0, 0, 255), thickness)

            import math
            flash_intensity = int(abs(math.sin(time.time() * 5)) * 100)
            cv2.putText(img_display, text, (center_x, center_y), 
                       font, font_scale, (0, flash_intensity, 255), thickness)

            reset_text = "中指: 重置計時器"
            reset_font_scale = 1.0
            reset_thickness = 2
            (reset_width, reset_height), _ = cv2.getTextSize(reset_text, font, reset_font_scale, reset_thickness)
            reset_x = (img_display.shape[1] - reset_width) // 2
            reset_y = center_y + 80

            cv2.putText(img_display, reset_text, (reset_x, reset_y), 
                       font, reset_font_scale, (255, 255, 255), reset_thickness)

    def _is_cooldown_ready(self, current_time):
        """檢查是否超過冷卻時間"""
        return (current_time - self.last_action_time) > self.cooldown
    
    def _handle_setting_mode(self, img_display, hand, gesture, current_time, fingers_str):
        """處理設定時間模式的手勢"""
        if isinstance(gesture, int) and 1 <= gesture <= 5:
            # 直接設定時間（不是累加）
            self.target_minutes = gesture
            self.reset_finish_notification()  # 重新設定時重置通知狀態
            log(f"計時器: 設定為 {gesture} 分鐘 (手勢: {fingers_str})")
            self.last_action_time = current_time
            
        elif gesture == "start":
            # 開始倒數計時
            if self.target_minutes > 0:
                self.start_time = current_time
                self.current_mode = 1  # 倒數計時中
                self.reset_finish_notification()  # 開始計時時重置通知狀態
                log(f"計時器: 開始倒數 {self.target_minutes} 分鐘 (手勢: {fingers_str})")
                self.last_action_time = current_time
    
    def _handle_countdown_mode(self, img_display, hand, gesture, current_time, fingers_str):
        """處理倒數計時模式的手勢 - 修改重置邏輯"""
        if gesture == "pause":
            # 暫停計時
            if self.current_mode == 1:  # 計時中 -> 暫停
                self.remaining_time = self.get_remaining_time()
                self.current_mode = 2  # 暫停
                log(f"計時器: 暫停計時 (手勢: {fingers_str})")
                self.last_action_time = current_time
            else:
                # 在暫停狀態下，暫停手勢無效
                log("已在暫停狀態，暫停手勢無效")
            
        elif gesture == "start":
            # 繼續計時
            if self.current_mode == 2:  # 暫停 -> 繼續
                self.start_time = current_time - ((self.target_minutes * 60) - self.remaining_time)
                self.current_mode = 1  # 計時中
                log(f"計時器: 繼續計時 (手勢: {fingers_str})")
                self.last_action_time = current_time
            
        elif gesture == "reset":
            # 只能在暫停狀態或時間到狀態下重置
            if self.current_mode == 2:  # 暫停狀態
                # 重置到設定階段
                self.target_minutes = 0
                self.start_time = None
                self.remaining_time = 0
                self.current_mode = 0  # 設定時間
                self.reset_finish_notification()  # 重置時清除通知狀態
                log(f"計時器: 從暫停狀態重置到設定階段 (手勢: {fingers_str})")
                self.last_action_time = current_time
                
            elif self.current_mode == 3:  # 時間到狀態
                # 重置到設定階段
                self.target_minutes = 0
                self.start_time = None
                self.remaining_time = 0
                self.current_mode = 0  # 設定時間
                self.reset_finish_notification()  # 重置時清除通知狀態
                log(f"計時器: 從時間到狀態重置到設定階段 (手勢: {fingers_str})")
                self.last_action_time = current_time
                
            elif self.current_mode == 1:  # 倒數計時中
                # 不允許直接重置，需要先暫停
                log(f"計時器: 無法在倒數中直接重置，請先暫停 (手勢: {fingers_str})")
                
            else:
                log(f"計時器: 未知狀態，無法重置 (模式: {self.current_mode})")
    
    def process(self, img_display, hands, detector, current_time):
        """處理計時器相關的手勢和顯示"""
        # 檢查設定更新
        self.reload_config_if_needed(current_time)
        
        # 無論是否檢測到手，都要更新計時器狀態
        self.update_timer_state()
        
        # 永遠顯示計時器信息（不管有沒有手）
        self._draw_timer_display(img_display)
        
        # 只有檢測到手才處理手勢
        if hands:
            for hand in hands:
                try:
                    fingers = detector.fingersUp(hand)
                    fingers_str = ''.join(['1' if f else '0' for f in fingers])
                    
                    # 檢查冷卻時間
                    if not self._is_cooldown_ready(current_time):
                        continue
                    
                    # 檢測手勢類型
                    gesture = self._detect_finger_count_and_gesture(fingers)
                    
                    if gesture is None:
                        continue
                    
                    # 根據當前模式處理手勢
                    if self.current_mode == 0:  # 設定時間模式
                        self._handle_setting_mode(img_display, hand, gesture, current_time, fingers_str)
                    elif self.current_mode in [1, 2, 3]:  # 倒數計時/暫停/時間到模式
                        self._handle_countdown_mode(img_display, hand, gesture, current_time, fingers_str)
                        
                except Exception as e:
                    log(f"計時器手勢處理錯誤: {e}")
                    
                # 只處理第一隻手
                break
    
    def get_current_mode(self):
        """獲取當前模式"""
        return self.modes[self.current_mode]
    
    def get_target_minutes(self):
        """獲取設定的目標分鐘數"""
        return self.target_minutes
    
    def get_remaining_seconds(self):
        """獲取剩餘秒數"""
        return self.get_remaining_time()
    
    def is_running(self):
        """檢查計時器是否正在運行"""
        return self.current_mode == 1
    
    def is_finished(self):
        """檢查計時器是否結束"""
        return self.current_mode == 3