"""
FaceAttend - Face Recognition Engine
Handles webcam capture, face detection, and recognition.
"""

import logging
import threading
import time
from pathlib import Path
from typing import Optional, Callable, List, Tuple
import numpy as np

logger = logging.getLogger(__name__)

# ── Optional imports (graceful degradation if library missing) ──────────────
try:
    import face_recognition
    FACE_RECOGNITION_AVAILABLE = True
except ImportError:
    FACE_RECOGNITION_AVAILABLE = False
    logger.warning("face_recognition not installed – recognition disabled")

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    logger.warning("opencv-python not installed – webcam disabled")


class FaceEngine:
    """
    Manages webcam streaming and face recognition.

    Callbacks:
        on_frame(frame_bytes)           – called each frame (JPEG bytes)
        on_recognized(student_id, name) – called when a face is matched
        on_unknown()                    – called for an unrecognised face
    """

    TOLERANCE = 0.50          # lower = stricter
    PROCESS_EVERY_N = 3       # process every Nth frame (performance)
    LATE_THRESHOLD_SEC = 300  # 5 minutes → Late status

    def __init__(self):
        self._cap = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._known_encodings: List = []
        self._known_ids: List[int] = []
        self._frame_count = 0
        self._lock = threading.Lock()

        # Callbacks
        self.on_frame: Optional[Callable] = None
        self.on_recognized: Optional[Callable] = None
        self.on_unknown: Optional[Callable] = None

        # Session state
        self.lecture_start_time: Optional[float] = None
        self.recent_unknowns = 0  # debounce unknown alerts

    # ── Public API ────────────────────────────────────────────────────────

    def load_encodings(self, encodings: List[Tuple[int, any]]) -> None:
        """Load (student_id, face_encoding) pairs into memory."""
        with self._lock:
            self._known_ids = [e[0] for e in encodings]
            self._known_encodings = [e[1] for e in encodings]
        logger.info("Loaded %d face encodings", len(self._known_encodings))

    def start(self, camera_index: int = 0) -> bool:
        """Start the webcam capture thread. Returns True on success."""
        if not CV2_AVAILABLE:
            logger.error("OpenCV not available")
            return False
        if self._running:
            return True

        self._cap = cv2.VideoCapture(camera_index)
        if not self._cap.isOpened():
            logger.error("Cannot open camera index %d", camera_index)
            return False

        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        logger.info("Face engine started on camera %d", camera_index)
        return True

    def stop(self) -> None:
        """Stop the webcam capture thread."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=3)
        if self._cap:
            self._cap.release()
            self._cap = None
        logger.info("Face engine stopped")

    @property
    def is_running(self) -> bool:
        return self._running

    # ── Internal loop ─────────────────────────────────────────────────────

    def _loop(self):
        _unknowns_frame = 0
        UNKNOWN_DEBOUNCE = 15  # frames before re-firing unknown callback

        while self._running:
            ret, frame = self._cap.read()
            if not ret:
                time.sleep(0.05)
                continue

            self._frame_count += 1
            annotated = frame.copy()

            # Process every Nth frame for recognition
            if FACE_RECOGNITION_AVAILABLE and self._frame_count % self.PROCESS_EVERY_N == 0:
                small = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
                rgb_small = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)

                locations = face_recognition.face_locations(rgb_small)
                encodings = face_recognition.face_encodings(rgb_small, locations)

                with self._lock:
                    known_enc = list(self._known_encodings)
                    known_ids = list(self._known_ids)

                for enc, loc in zip(encodings, locations):
                    top, right, bottom, left = [v * 2 for v in loc]

                    matched_id = None
                    if known_enc:
                        distances = face_recognition.face_distance(known_enc, enc)
                        best = int(np.argmin(distances))
                        if distances[best] < self.TOLERANCE:
                            matched_id = known_ids[best]

                    if matched_id is not None:
                        color = (0, 220, 80)
                        if self.on_recognized:
                            elapsed = (time.time() - self.lecture_start_time
                                       if self.lecture_start_time else 0)
                            status = "Late" if elapsed > self.LATE_THRESHOLD_SEC else "Present"
                            self.on_recognized(matched_id, status)
                        _unknowns_frame = 0
                    else:
                        color = (0, 60, 220)
                        _unknowns_frame += 1
                        if _unknowns_frame >= UNKNOWN_DEBOUNCE:
                            if self.on_unknown:
                                self.on_unknown()
                            _unknowns_frame = 0

                    # Draw bounding box
                    cv2.rectangle(annotated, (left, top), (right, bottom), color, 2)
                    label = "Recognised" if matched_id else "Unknown"
                    cv2.rectangle(annotated, (left, bottom - 22), (right, bottom), color, cv2.FILLED)
                    cv2.putText(annotated, label, (left + 4, bottom - 6),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)

            # Convert frame to JPEG bytes for GUI
            if self.on_frame:
                _, buf = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 75])
                self.on_frame(buf.tobytes())

            time.sleep(0.033)  # ~30 fps cap


def encode_photo(photo_path: str):
    """
    Load an image file and return its face encoding, or None if no face found.
    """
    if not FACE_RECOGNITION_AVAILABLE or not CV2_AVAILABLE:
        logger.warning("face_recognition / OpenCV not available – skipping encoding")
        return None

    try:
        import cv2 as _cv2
        img = _cv2.imread(photo_path)
        if img is None:
            logger.error("Cannot read image: %s", photo_path)
            return None
        rgb = _cv2.cvtColor(img, _cv2.COLOR_BGR2RGB)
        encodings = face_recognition.face_encodings(rgb)
        if not encodings:
            logger.warning("No face found in %s", photo_path)
            return None
        return encodings[0]
    except Exception as e:
        logger.exception("Error encoding photo %s: %s", photo_path, e)
        return None
