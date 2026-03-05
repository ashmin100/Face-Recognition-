# app/services/face_service.py
import logging
import numpy as np
import cv2
import os
from deepface import DeepFace
from typing import List, Dict, Any, Optional, Tuple
from app.utils.converters import convert_numpy_types

# 로거 설정
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class FaceAnalysisService:
    
    def __init__(self):
        # 인메모리 캐시 초기화
        self.face_cache = {
            "embeddings": [],  # 벡터 리스트 (numpy array)
            "users": []        # 사용자 객체 리스트
        }
        self.cache_loaded = False

    def load_cache(self, users: List[Any]):
        """
        모든 사용자의 얼굴 임베딩을 메모리로 로드합니다.
        가장 큰 병목인 디스크 I/O를 서버 시작 시점에만 수행합니다.
        """
        logger.info("[Cache] 얼굴 임베딩 메모리 로딩 시작...")
        embeddings = []
        user_list = []
        
        success_count = 0
        fail_count = 0
        
        for user in users:
            if not user.profile_image or not os.path.exists(user.profile_image):
                continue
                
            try:
                # .npy 파일 로드
                vectors = np.load(user.profile_image)
                
                # 차원 확인 (1D: 단일 벡터, 2D: 다중 벡터/데이터증강)
                if vectors.ndim == 1:
                    embeddings.append(vectors)
                    user_list.append(user)
                elif vectors.ndim == 2:
                    # 다중 벡터인 경우, 각 벡터를 개별 행으로 추가하고 유저 참조도 복제
                    for vec in vectors:
                        embeddings.append(vec)
                        user_list.append(user)
                        
                success_count += 1
            except Exception as e:
                logger.error(f"[Cache] {user.name} 로드 실패: {e}")
                fail_count += 1
        
        # 리스트를 numpy 배열로 변환 (고속 연산용)
        self.face_cache["embeddings"] = np.array(embeddings) if embeddings else np.empty((0, 512))
        self.face_cache["users"] = user_list
        self.cache_loaded = True
        
        logger.info(f"[Cache] 초기화 완료. 성공: {success_count}, 실패: {fail_count}, 총 벡터 수: {len(embeddings)}")

    def update_cache(self, user: Any, vector: list):
        """
        신규 등록된 사용자를 캐시에 동적으로 추가합니다.
        서버 재시작 없이 바로 인식 가능하게 합니다.
        """
        if not self.cache_loaded:
            return # 캐시가 아직 초기화되지 않음

        current_embeddings = self.face_cache["embeddings"]
        
        # 입력이 리스트의 리스트(2D)인지 단일 리스트(1D)인지 확인
        np_new = np.array(vector)
        if np_new.ndim == 1:
            np_new = np_new.reshape(1, -1) # (1, 512)
            
        # 기존 캐시에 행 추가
        if current_embeddings.size == 0:
            self.face_cache["embeddings"] = np_new
        else:
            self.face_cache["embeddings"] = np.vstack([current_embeddings, np_new])
            
        # 유저 리스트에도 추가 (벡터 개수만큼 반복 추가)
        for _ in range(np_new.shape[0]):
            self.face_cache["users"].append(user)
            
        logger.info(f"[Cache] 사용자 {user.name} 캐시 추가 완료 (추가된 벡터 수: {np_new.shape[0]}).")

    def check_liveness(self, img_path: str, threshold: float = 0.5) -> Dict[str, Any]:
        """
        생체 감지 (Liveness Check): 미소(Emotion 'happy') 분석
        설정된 임계값보다 행복 확률이 높으면 통과.
        """
        try:
            # 감정 분석 수행 (고속)
            result = DeepFace.analyze(
                img_path=img_path,
                actions=['emotion'],
                enforce_detection=True
            )
            
            if not result:
                return {
                    "passed": False,
                    "happy_score": 0.0,
                    "threshold": threshold,
                    "error": "얼굴이 감지되지 않았습니다"
                }
            
            # 첫 번째 얼굴의 결과 사용
            emotion_data = result[0] if isinstance(result, list) else result
            
            emotions = {}
            if isinstance(emotion_data, dict):
                if 'emotion' in emotion_data:
                    emotions = emotion_data['emotion']
                elif any(key in emotion_data for key in ['happy', 'sad', 'angry', 'neutral']):
                    emotions = emotion_data
            
            happy_score = emotions.get('happy', 0.0)
            passed = happy_score >= threshold
            
            return {
                "passed": bool(passed),
                "happy_score": float(happy_score),
                "threshold": threshold,
                "emotions": convert_numpy_types(emotions)
            }
            
        except ValueError as e:
            logger.warning(f"Liveness 실패: 얼굴 미감지 - {e}")
            return {"passed": False, "happy_score": 0.0, "error": "얼굴이 감지되지 않았습니다"}
        except Exception as e:
            logger.error(f"Liveness 에러: {e}")
            return {"passed": False, "happy_score": 0.0, "error": str(e)}
    
    def analyze_face(self, img_path: str, actions: List[str] = None) -> Optional[List[Dict[str, Any]]]:
        """
        얼굴 속성 분석 (나이, 성별, 인종, 감정)
        """
        if actions is None:
            actions = ['age', 'gender', 'race', 'emotion']
        
        try:
            result = DeepFace.analyze(
                img_path=img_path,
                actions=actions,
                enforce_detection=True
            )
            return convert_numpy_types(result)
        except Exception as e:
            logger.error(f"얼굴 분석 실패: {e}")
            return None

    def validate_face_quality(self, img_path: str, min_size: int = 100) -> Tuple[bool, str]:
        """
        품질 게이트 (Tier 2) - 등록 시 저품질 사진 거부 로직
        검사 항목:
        1. 블러 (Laplacian Variance): 흔들린 사진 감지
        2. 밝기 (Mean Intensity): 너무 어둡거나 밝은 사진 감지
        """
        try:
            img = cv2.imread(img_path)
            if img is None:
                return False, "이미지 로드 실패"

            # 1. 블러 검사
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
            blur_threshold = 50.0 # 테스트 기반 조정 필요
            
            if laplacian_var < blur_threshold:
                return False, f"사진이 너무 흐립니다 (점수: {laplacian_var:.1f}). 카메라를 고정해주세요."

            # 2. 밝기 검사
            mean_brightness = np.mean(gray)
            if mean_brightness < 40:
                return False, f"사진이 너무 어둡습니다 (밝기: {mean_brightness:.1f}). 조명이 밝은 곳에서 촬영해주세요."
            if mean_brightness > 240:
                return False, f"사진이 너무 밝습니다 (밝기: {mean_brightness:.1f})."

            return True, "통과"

        except Exception as e:
            logger.error(f"품질 검사 에러: {e}")
            return False, str(e)

    def augment_image(self, img_path: str) -> List[np.ndarray]:
        """
        데이터 증강: 단일 이미지로 다양한 환경(밝기, 회전)의 변형 이미지 생성
        
        Returns:
            List[np.ndarray]: 원본 포함 증강된 이미지(BGR numpy 배열) 리스트
        """
        images = []
        original = cv2.imread(img_path)
        if original is None:
            return []
            
        # 1. 원본
        images.append(original)
        
        h, w = original.shape[:2]
        center = (w // 2, h // 2)
        
        # 2. 밝기 증가 (+30)
        bright = cv2.convertScaleAbs(original, alpha=1, beta=30)
        images.append(bright)
        
        # 3. 밝기 감소 (-30)
        dark = cv2.convertScaleAbs(original, alpha=1, beta=-30)
        images.append(dark)
        
        # 4. 시계 방향 회전 (-10도)
        M_cw = cv2.getRotationMatrix2D(center, -10, 1.0)
        rot_cw = cv2.warpAffine(original, M_cw, (w, h))
        images.append(rot_cw)
        
        # 5. 반시계 방향 회전 (+10도)
        M_ccw = cv2.getRotationMatrix2D(center, 10, 1.0)
        rot_ccw = cv2.warpAffine(original, M_ccw, (w, h))
        images.append(rot_ccw)
        
        logger.info(f"[Augment] 데이터 증강 완료: 총 {len(images)}장 생성 (원본 1 + 변형 4)")
        return images

    def create_embedding(self, img_path: str, model_name: str = "ArcFace", strict_mode: bool = False, enhance_data: bool = False) -> Optional[List[Dict[str, Any]]]:
        """
        이미지에서 얼굴 임베딩(벡터) 생성
        
        Args:
            strict_mode (bool): True일 경우 품질 검사 수행 (등록 시 사용)
            enhance_data (bool): True일 경우 데이터 증강 수행하여 여러 벡터 반환 (등록 시 사용)
        """
        # 1. 품질 검사 (strict_mode)
        if strict_mode:
            passed, reason = self.validate_face_quality(img_path)
            if not passed:
                logger.warning(f"품질 검사 실패: {reason}")
                raise ValueError(f"품질 검사 실패: {reason}")

        try:
            target_images = []
            
            # 2. 대상 이미지 준비 (단일 vs 증강)
            if enhance_data:
                # 데이터 증강: 원본 + 변형 이미지들
                # 주의: augment_image는 numpy 배열 리스트를 반환함
                target_images = self.augment_image(img_path)
            else:
                # 단일 이미지
                target_images = [img_path] # 경로 그대로 사용
                
            all_embeddings = []
            
            # 3. 각 이미지에 대해 임베딩 추출
            for img_input in target_images:
                try:
                    results = DeepFace.represent(
                        img_path=img_input,
                        model_name=model_name,
                        detector_backend="retinaface",
                        enforce_detection=True
                    )
                    
                    if not results:
                        continue
                        
                    # 가장 큰 얼굴 선택 (배경 인물 제거)
                    largest_face = max(results, key=lambda x: x['facial_area']['w'] * x['facial_area']['h'])
                    
                    # 얼굴 크기 검사 (Strict Mode) - 원본에 대해서만 수행하거나 모두 수행
                    if strict_mode:
                        w = largest_face['facial_area']['w']
                        h = largest_face['facial_area']['h']
                        if w < 100 or h < 100:
                            # 증강된 이미지는 회전 등으로 크기가 변할 수 있으므로, 
                            # 원본이 통과했다면 변형된 이미지는 너무 엄격하게 잡지 않거나 로그만 남김
                            if len(target_images) == 1: # 단일 모드일 때는 에러
                                raise ValueError(f"얼굴이 너무 작습니다 ({w}x{h}). 최소 100x100 픽셀 이상이어야 합니다.")
                            continue # 증강 모드에서는 작은 얼굴 건너뛰기
                    
                    # 결과 수집
                    all_embeddings.append(largest_face)
                    
                except ValueError:
                    continue # 얼굴 못 찾음 (증강된 이미지에서)
                except Exception:
                    continue

            if not all_embeddings:
                return None
            
            logger.info(f"[Embedding] 총 {len(all_embeddings)}개의 유효한 얼굴 벡터 생성됨 (요청모드: enhance={enhance_data})")
            
            # 결과 반환 (DeepFace 형식 준수)
            return convert_numpy_types(all_embeddings)
            
        except ValueError as e:
            logger.warning(f"임베딩 생성 실패: {e}")
            if "품질 검사 실패" in str(e) or "얼굴이 너무 작습니다" in str(e):
                raise e
            return None
            
        except Exception as e:
            logger.error(f"임베딩 생성 중 에러: {e}")
            return None

    def verify_vector(self, vector1: list, vector2: list, threshold: float = 0.68) -> Dict[str, Any]:
        """두 벡터 간의 코사인 유사도 검증"""
        try:
            np_vec1 = np.array(vector1)
            np_vec2 = np.array(vector2)
            
            norm1 = np.linalg.norm(np_vec1)
            norm2 = np.linalg.norm(np_vec2)
            
            if norm1 == 0 or norm2 == 0:
                 return {"verified": False, "distance": 1.0}

            cosine_similarity = np.dot(np_vec1, np_vec2) / (norm1 * norm2)
            cosine_distance = 1 - cosine_similarity
            
            return {
                "verified": bool(cosine_distance < threshold),
                "distance": float(cosine_distance),
                "threshold": threshold
            }
        except:
            return {"verified": False, "distance": 1.0}

    def find_closest_match(self, target_vector: list, candidates: List[Tuple[Any, list]] = None, threshold: float = 0.68, top_k: int = 3) -> Optional[Dict[str, Any]]:
        """
        1:N 매칭 - 다중 벡터 투표 시스템 (Voting System) 적용
        
        Args:
            top_k (int): 투표에 참여할 상위 후보 수 (기본 3)
        """
        np_target = np.array(target_vector)
        norm_target = np.linalg.norm(np_target)
        
        if norm_target == 0:
            return None

        # 1. 캐시 사용 (고속)
        if self.cache_loaded and self.face_cache["embeddings"].size > 0:
            embeddings_matrix = self.face_cache["embeddings"]
            
            # 행렬 연산으로 전체 거리 계산
            dot_products = np.dot(embeddings_matrix, np_target)
            norms = np.linalg.norm(embeddings_matrix, axis=1)
            norms[norms == 0] = 1e-10
            cosine_similarities = dot_products / (norms * norm_target)
            cosine_distances = 1 - cosine_similarities
            
            # 2. Top-K 후보 추출
            # 거리가 짧은 순서대로 정렬하여 인덱스 추출
            sorted_indices = np.argsort(cosine_distances)[:top_k]
            
            candidates_list = []
            for idx in sorted_indices:
                dist = cosine_distances[idx]
                if dist < threshold:
                    candidates_list.append({
                        "user": self.face_cache["users"][idx],
                        "distance": dist,
                        "name": self.face_cache["users"][idx].name
                    })
            
            if not candidates_list:
                return None
            
            # 3. 투표 로직 (Voting System)
            # 가장 많이 등장한 사용자 찾기
            from collections import Counter
            counts = Counter([c['name'] for c in candidates_list])
            
            # 최다 득표자 찾기 (동점일 경우 거리가 가까운 순으로 candidates_list가 정렬되어 있으므로 유리할 수 있음)
            best_name, max_votes = counts.most_common(1)[0]
            
            # 승자의 가장 가까운 거리 정보 찾기
            best_match = next(c for c in candidates_list if c['name'] == best_name)
            
            # 로깅: 투표 현황
            # 예: "Voting Result: [('Cheolsu', 2), ('Younghee', 1)] -> Winner: Cheolsu"
            logger.info(f"Voting Result: {counts.most_common()} -> Winner: {best_name} (Dist: {best_match['distance']:.4f})")
            
            return {
                "user": best_match['user'],
                "distance": float(best_match['distance'])
            }

        # 2. 캐시 없음 (느림 - 기존 루프 방식, 투표 미적용)
        if candidates:
            # ... (기존 로직 생략)
            pass
            
        return None
