import time
import numpy as np
from utils import log
from gesture_config import GestureConfig

class HandTrackingSystem:
    """手部追蹤系統 - 支援自定義確認手勢"""
    
    def __init__(self):
        # 載入手勢配置
        self.config = GestureConfig()
        
        # 基本設定
        self.confirmation_duration = 2.0
        
        # 手部追蹤狀態
        self.confirmed_hand = None
        self.confirmation_start_time = 0
        self.is_confirming = False
        self.last_confirmed_time = time.time()
        
        # 控制權恢復機制
        self.original_owner_features = None
        self.control_stolen_time = 0
        self.recovery_cooldown = 3.0
        self.ownership_priority = True
        
        # 手部特徵追蹤
        self.hand_features_history = []
        self.max_features_history = 10
        self.feature_match_threshold = 0.8
        
        # 多手管理
        self.hand_lost_timeout = 5.0
        self.last_hand_seen_time = 0
        self.multi_hand_cooldown = 1.5
        self.last_multi_hand_time = 0
        self.max_hands_to_process = 2
        
        # 性能優化
        self.frame_skip_counter = 0
        self.process_every_n_frames = 1
        self.confirmed_hand_cache = None
        self.cache_valid_time = 0.05
        self.last_cache_update = 0
        
        # 控制權競爭機制
        self.competing_hands = []
        self.ownership_challenge_time = 0
        self.challenge_duration = 2.0
        
        # 配置重新載入機制
        self.last_config_reload = time.time()
        self.config_reload_interval = 2.0
    
    def reload_config_if_needed(self, current_time):
        """定期重新載入配置"""
        if current_time - self.last_config_reload > self.config_reload_interval:
            self.config.reload_gestures()
            self.last_config_reload = current_time
            log("手部追蹤系統：配置已重新載入")
    
    def get_confirmation_gesture(self):
        """取得當前的確認手勢"""
        return self.config.get_confirmation_gesture()
    
    def get_confirmation_gesture_description(self):
        """獲取確認手勢描述"""
        gesture = self.get_confirmation_gesture()
        gesture_description = self.config.fingers_to_string(gesture)
        return f"確認手勢（{gesture_description}）"
    
    def update(self, hands, detector, current_time):
        """更新手部追蹤 - 支援自定義確認手勢"""
        # 定期重新載入配置
        self.reload_config_if_needed(current_time)
        
        self.frame_skip_counter += 1
        should_process = (self.frame_skip_counter % self.process_every_n_frames == 0)
        
        # 快取機制
        if (self.confirmed_hand_cache and 
            current_time - self.last_cache_update < self.cache_valid_time and
            not should_process):
            return self.confirmed_hand_cache, False, 1.0, "已確認操作手"
        
        # 沒有手部
        if not hands:
            return self._handle_no_hands(current_time, should_process)
        
        # 檢查控制權恢復機會
        if should_process and self.confirmed_hand and len(hands) > 1:
            recovery_result = self._check_ownership_recovery(hands, detector, current_time)
            if recovery_result:
                return recovery_result
        
        # 限制處理的手數
        hands_to_process = hands[:self.max_hands_to_process]
        
        # 多手處理
        if len(hands) > 1 and should_process:
            return self._handle_multiple_hands_with_recovery(hands, detector, current_time)
        
        # 單手處理
        hand = hands_to_process[0]
        self.last_hand_seen_time = current_time
        
        # 已有確認手的處理
        if self.confirmed_hand is not None:
            if self._is_same_hand(hand, self.confirmed_hand):
                self._update_confirmed_hand(hand, current_time)
                return hand, False, 1.0, "已確認操作手"
            else:
                if should_process:
                    self._handle_control_stolen(hand, current_time)
                    return self._start_confirmation_process(hand, detector, current_time)
        
        # 新手確認流程
        if should_process:
            return self._start_confirmation_process(hand, detector, current_time)
        else:
            return self._get_current_confirmation_status(current_time)
    
    def _check_ownership_recovery(self, hands, detector, current_time):
        """檢查是否可以恢復控制權"""
        if not self.original_owner_features or not self.ownership_priority:
            return None
        
        # 檢查是否過了恢復冷卻時間
        if current_time - self.control_stolen_time < self.recovery_cooldown:
            return None
        
        log("檢查控制權恢復機會...")
        
        # 取得當前確認手勢
        confirmation_gesture = self.get_confirmation_gesture()
        
        # 尋找最匹配原始操作手的手部
        best_match_hand = None
        best_match_score = 0
        
        for hand in hands:
            try:
                # 檢查是否做確認手勢（快速恢復）
                fingers = detector.fingersUp(hand)
                if fingers == confirmation_gesture:
                    match_score = self._calculate_hand_similarity(hand, self.original_owner_features)
                    
                    if match_score > self.feature_match_threshold and match_score > best_match_score:
                        best_match_hand = hand
                        best_match_score = match_score
                        
            except:
                continue
        
        # 如果找到匹配的原始操作手
        if best_match_hand and best_match_score > self.feature_match_threshold:
            log(f"檢測到原始操作手恢復控制權！匹配度: {best_match_score:.2f}")
            self._restore_original_ownership(best_match_hand, current_time)
            return best_match_hand, False, 1.0, f"控制權已恢復 (匹配度: {best_match_score:.1%})"
        
        return None
    
    def _handle_multiple_hands_with_recovery(self, hands, detector, current_time):
        """處理多手情況 - 包含恢復邏輯"""
        # 如果有原始操作手特徵，優先尋找原主
        if self.original_owner_features and self.ownership_priority:
            recovery_result = self._check_ownership_recovery(hands, detector, current_time)
            if recovery_result:
                return recovery_result
        
        # 標準多手處理
        if current_time - self.last_multi_hand_time < self.multi_hand_cooldown:
            if self.confirmed_hand is not None:
                best_match = self._find_best_matching_hand(hands, self.confirmed_hand)
                if best_match:
                    self._update_confirmed_hand(best_match, current_time)
                    return best_match, False, 1.0, "多手模式 - 已鎖定操作手"
            
            return None, False, 0.0, "多手處理中..."
        
        self.last_multi_hand_time = current_time
        
        # 取得當前確認手勢
        confirmation_gesture = self.get_confirmation_gesture()
        
        # 尋找做確認手勢的手
        for i, hand in enumerate(hands[:2]):
            try:
                fingers = detector.fingersUp(hand)
                if fingers == confirmation_gesture:
                    # 如果是原始操作手，優先選擇
                    if self.original_owner_features:
                        similarity = self._calculate_hand_similarity(hand, self.original_owner_features)
                        if similarity > self.feature_match_threshold:
                            log(f"原始操作手嘗試重新獲得控制權 (匹配度: {similarity:.2f})")
                            return self._restore_original_ownership(hand, current_time)
                    
                    # 標準確認流程
                    log(f"在多手中檢測到確認手勢（第{i+1}隻手）")
                    return self._start_confirmation_process(hand, detector, current_time)
            except:
                continue
        
        gesture_desc = self.get_confirmation_gesture_description()
        return None, False, 0.0, f"檢測到{len(hands)}隻手，請用一隻手做{gesture_desc}"
    
    def _start_confirmation_process(self, hand, detector, current_time):
        """開始確認流程"""
        try:
            fingers = detector.fingersUp(hand)
            confirmation_gesture = self.get_confirmation_gesture()
            
            if fingers == confirmation_gesture:
                if not self.is_confirming:
                    self.is_confirming = True
                    self.confirmation_start_time = current_time
                    log("開始手部確認流程")
                
                elapsed_time = current_time - self.confirmation_start_time
                progress = min(1.0, elapsed_time / self.confirmation_duration)
                
                if elapsed_time >= self.confirmation_duration:
                    self._confirm_new_hand(hand, current_time)
                    return hand, False, 1.0, "手部確認完成"
                
                remaining_time = self.confirmation_duration - elapsed_time
                return None, True, progress, f"確認中... {remaining_time:.1f}s"
            
            else:
                if self.is_confirming:
                    self._reset_confirmation()
                gesture_desc = self.get_confirmation_gesture_description()
                return None, False, 0.0, f"請做{gesture_desc}確認操作手"
                
        except Exception as e:
            log(f"確認流程錯誤: {e}")
            return None, False, 0.0, "手勢檢測錯誤"
    
    def _get_current_confirmation_status(self, current_time):
        """獲取當前確認狀態"""
        if self.is_confirming:
            elapsed_time = current_time - self.confirmation_start_time
            progress = min(1.0, elapsed_time / self.confirmation_duration)
            remaining_time = max(0, self.confirmation_duration - elapsed_time)
            return None, True, progress, f"確認中... {remaining_time:.1f}s"
        else:
            gesture_desc = self.get_confirmation_gesture_description()
            return None, False, 0.0, f"請做{gesture_desc}確認操作手"
    
    def _handle_no_hands(self, current_time, should_process):
        """處理沒有手的情況"""
        if self.confirmed_hand is not None:
            time_since_last_seen = current_time - self.last_hand_seen_time
            if time_since_last_seen > self.hand_lost_timeout:
                if should_process:
                    log("操作手丟失超時，重置確認狀態")
                    self._reset_confirmation()
                return None, False, 0.0, "手部丟失，請重新確認"
            else:
                remaining_time = self.hand_lost_timeout - time_since_last_seen
                return None, False, 1.0, f"等待手部回歸 ({remaining_time:.1f}s)"
        
        if self.is_confirming and should_process:
            self._reset_confirmation()
        
        gesture_desc = self.get_confirmation_gesture_description()
        return None, False, 0.0, f"請伸出手並做{gesture_desc}確認"
    
    def _calculate_hand_similarity(self, hand1, hand2_features):
        """計算手部相似度"""
        try:
            current_features = self._extract_hand_features(hand1)
            if not current_features or not hand2_features:
                return 0.0
            
            # 計算特徵相似度
            similarity = 0.0
            
            # 1. 手部大小相似度 (權重: 0.3)
            size_diff = abs(current_features['size'] - hand2_features['size'])
            size_similarity = max(0, 1 - size_diff / 100)
            similarity += size_similarity * 0.3
            
            # 2. 手部形狀相似度 (權重: 0.4)
            if 'shape_ratio' in current_features and 'shape_ratio' in hand2_features:
                ratio_diff = abs(current_features['shape_ratio'] - hand2_features['shape_ratio'])
                shape_similarity = max(0, 1 - ratio_diff)
                similarity += shape_similarity * 0.4
            
            # 3. 關鍵點分佈相似度 (權重: 0.3)
            if 'key_distances' in current_features and 'key_distances' in hand2_features:
                distance_similarity = self._compare_key_distances(
                    current_features['key_distances'], 
                    hand2_features['key_distances']
                )
                similarity += distance_similarity * 0.3
            
            return min(1.0, similarity)
            
        except Exception as e:
            log(f"計算手部相似度失敗: {e}")
            return 0.0
    
    def _extract_hand_features(self, hand):
        """提取手部特徵"""
        try:
            lm_list = hand.get("lmList", [])
            if len(lm_list) < 21:
                return None
            
            features = {}
            
            # 計算手部大小 (手腕到中指尖距離)
            wrist = lm_list[0]
            middle_tip = lm_list[12]
            hand_size = np.sqrt((wrist[0] - middle_tip[0])**2 + (wrist[1] - middle_tip[1])**2)
            features['size'] = hand_size
            
            # 計算手部長寬比
            x_coords = [lm[0] for lm in lm_list]
            y_coords = [lm[1] for lm in lm_list]
            width = max(x_coords) - min(x_coords)
            height = max(y_coords) - min(y_coords)
            if height > 0:
                features['shape_ratio'] = width / height
            
            # 計算關鍵距離
            key_distances = []
            # 拇指到其他指尖的距離
            thumb_tip = lm_list[4]
            for finger_tip_idx in [8, 12, 16, 20]:  # 食指、中指、無名指、小指尖
                finger_tip = lm_list[finger_tip_idx]
                distance = np.sqrt((thumb_tip[0] - finger_tip[0])**2 + (thumb_tip[1] - finger_tip[1])**2)
                key_distances.append(distance)
            
            features['key_distances'] = key_distances
            
            return features
            
        except Exception as e:
            log(f"提取手部特徵失敗: {e}")
            return None
    
    def _compare_key_distances(self, distances1, distances2):
        """比較關鍵距離相似度"""
        if len(distances1) != len(distances2):
            return 0.0
        
        total_similarity = 0.0
        for d1, d2 in zip(distances1, distances2):
            if d1 > 0 and d2 > 0:
                ratio = min(d1, d2) / max(d1, d2)
                total_similarity += ratio
        
        return total_similarity / len(distances1)
    
    def _handle_control_stolen(self, new_hand, current_time):
        """處理控制權被搶走的情況"""
        if self.confirmed_hand:
            log("檢測到控制權可能被搶走")
            
            # 保存原始操作手特徵
            if not self.original_owner_features:
                self.original_owner_features = self._extract_hand_features(self.confirmed_hand)
                log("已保存原始操作手特徵")
            
            self.control_stolen_time = current_time
            self.ownership_priority = True
    
    def _restore_original_ownership(self, hand, current_time):
        """恢復原始控制權"""
        self.confirmed_hand = hand
        self.confirmed_hand_cache = hand
        self.last_cache_update = current_time
        self.is_confirming = False
        self.ownership_priority = False
        
        # 更新特徵
        self._update_hand_features(hand)
        
        log("原始操作手控制權已恢復")
        return hand, False, 1.0, "控制權已恢復"
    
    def _update_confirmed_hand(self, hand, current_time):
        """更新確認手"""
        self.confirmed_hand = hand
        self.confirmed_hand_cache = hand
        self.last_cache_update = current_time
        self._update_hand_features(hand)
    
    def _update_hand_features(self, hand):
        """更新手部特徵歷史"""
        try:
            features = self._extract_hand_features(hand)
            if features:
                self.hand_features_history.append(features)
                if len(self.hand_features_history) > self.max_features_history:
                    self.hand_features_history.pop(0)
        except:
            pass
    
    def _is_same_hand(self, hand1, hand2):
        """統一的手部比較 - 移除重複函數"""
        try:
            # 快速位置比較
            center1 = self._get_hand_center(hand1)
            center2 = self._get_hand_center(hand2)
            distance = abs(center1[0] - center2[0]) + abs(center1[1] - center2[1])
            
            if distance < 80:
                return True
            
            # 如果位置較遠，使用特徵比較
            if distance < 150:
                features2 = self._extract_hand_features(hand2)
                if features2:
                    similarity = self._calculate_hand_similarity(hand1, features2)
                    return similarity > 0.7
            
            return False
            
        except:
            return False
    
    def _get_hand_center(self, hand):
        """統一的手部中心計算"""
        try:
            lm_list = hand.get("lmList")
            if lm_list and len(lm_list) >= 1:
                return (lm_list[0][0], lm_list[0][1])
            return (0, 0)
        except:
            return (0, 0)
    
    def _find_best_matching_hand(self, hands, target_hand):
        """增強的手部匹配"""
        if not hands or not target_hand:
            return None
        
        try:
            target_features = self._extract_hand_features(target_hand)
            best_hand = None
            best_score = 0
            
            for hand in hands:
                # 位置比較
                center_similarity = self._calculate_position_similarity(hand, target_hand)
                
                # 特徵比較
                feature_similarity = 0
                if target_features:
                    feature_similarity = self._calculate_hand_similarity(hand, target_features)
                
                # 綜合得分
                total_score = center_similarity * 0.6 + feature_similarity * 0.4
                
                if total_score > best_score:
                    best_score = total_score
                    best_hand = hand
            
            return best_hand if best_score > 0.5 else None
            
        except:
            return hands[0] if hands else None
    
    def _calculate_position_similarity(self, hand1, hand2):
        """計算位置相似度"""
        try:
            center1 = self._get_hand_center(hand1)
            center2 = self._get_hand_center(hand2)
            distance = abs(center1[0] - center2[0]) + abs(center1[1] - center2[1])
            
            # 距離越近，相似度越高
            return max(0, 1 - distance / 200)
        except:
            return 0
    
    def _confirm_new_hand(self, hand, current_time):
        """確認新手部"""
        self.confirmed_hand = hand
        self.confirmed_hand_cache = hand
        self.last_cache_update = current_time
        self.is_confirming = False
        self.last_confirmed_time = current_time
        
        # 如果沒有原始特徵，這是第一次確認
        if not self.original_owner_features:
            self.original_owner_features = self._extract_hand_features(hand)
            log("保存原始操作手特徵")
        
        self._update_hand_features(hand)
        log("手部確認完成")
    
    def _reset_confirmation(self):
        """重置確認狀態"""
        self.confirmed_hand = None
        self.confirmed_hand_cache = None
        self.is_confirming = False
        self.confirmation_start_time = 0
        self.last_cache_update = 0
        log("手部確認狀態已重置")
    
    def force_reset(self):
        """強制重置所有狀態"""
        log("強制重置手部追蹤系統")
        self._reset_confirmation()
        self.original_owner_features = None
        self.hand_features_history.clear()
        self.ownership_priority = False
        self.control_stolen_time = 0
    
    def is_hand_confirmed(self):
        """檢查是否有確認的操作手"""
        return self.confirmed_hand is not None
    
    def get_confirmed_hand(self):
        """獲取確認的操作手"""
        return self.confirmed_hand_cache or self.confirmed_hand