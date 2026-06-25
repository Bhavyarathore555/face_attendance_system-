# FaceAttend 🎓
## Face Recognition Attendance Management System

A modern, production-ready desktop application for colleges and schools. Uses AI face recognition to automatically manage lecture-wise attendance — no manual roll calls.

---

## 📁 Project Structure

```
FaceAttend/
├── main.py          # Main application (entry point)
├── database.py      # SQLite database abstraction layer
├── face_engine.py   # Face recognition & webcam engine
├── theme.py         # UI design tokens (colors, fonts, spacing)
├── reports_gen.py   # CSV / Excel / PDF report generation
├── setup.py         # One-time setup / dependency installer
├── seed_demo.py     # Populate demo data for testing
├── requirements.txt # Python dependencies
│
├── data/            # SQLite database stored here
├── photos/          # Student photos stored here
├── logs/            # Application logs
└── reports/         # Generated reports (CSV, Excel, PDF)
```

---

## 🚀 Quick Start

### 1. Install System Dependencies

**Windows:** No extra steps needed.

**macOS:**
```bash
brew install cmake dlib
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get install cmake libdlib-dev python3-tk
```

### 2. Install Python Dependencies

```bash
pip install -r requirements.txt
```

Or run the guided setup:
```bash
python setup.py
```

### 3. Seed Demo Data (optional)

```bash
python seed_demo.py
```

### 4. Launch the App

```bash
python main.py
```

---

## 🎓 How to Use

### Registering a Student
1. Go to **Register Student** in the sidebar
2. Fill in Name, Roll Number, Department, Year
3. Click **Browse Photo** and select a clear face photo
4. Click **Register Student** — face encoding is generated automatically

### Starting a Lecture
1. Go to **Start Lecture**
2. Enter Subject Name, Faculty Name, Start Time, and Duration
3. Set the attendance window (default: 15 minutes)
4. Click **▶ Start Attendance**
5. The webcam activates — students scan their faces
6. Attendance is automatically marked Present/Late/Absent
7. After the window expires (or you click ■ End), all unscanned students are marked Absent

### Viewing Records
- **Attendance Records** — filter by lecture, status, or search by name/roll
- **Reports** — preview and export to CSV, Excel, or PDF

---

## 🎯 Attendance Logic

| Time of Scan | Status |
|---|---|
| 0 – 5 minutes | **Present** |
| 5 – 15 minutes | **Late** |
| Not scanned | **Absent** (auto-marked at window close) |

---

## 🛠 Technical Details

| Component | Technology |
|---|---|
| UI Framework | CustomTkinter (modern dark/light Tkinter) |
| Face Recognition | `face_recognition` (dlib-based) |
| Webcam | OpenCV (`cv2`) |
| Database | SQLite (via `sqlite3`) |
| Reports | `pandas`, `openpyxl`, `reportlab` |

### Database Schema

```
students    → student_id, roll_no, name, department, year, photo_path, encoding
lectures    → lecture_id, subject, faculty, start_time, duration, attendance_window, status
attendance  → attendance_id, lecture_id, student_id, timestamp, status
```

---

## ⚠️ Notes

- **face_recognition** requires `dlib` which needs CMake and a C++ compiler.
  On Windows, install Visual C++ Build Tools first.
- The webcam feed requires a physical camera (index 0 by default; change in Settings).
- Face recognition accuracy improves with clear, well-lit photos. Use a neutral background for registration photos.
- The `face_recognition` library is optional — the app runs without it (webcam shows but no recognition).

---

## 📦 Dependencies

```
customtkinter    ≥ 5.2.0   — Modern Tkinter UI framework
Pillow           ≥ 10.0.0  — Image processing
opencv-python    ≥ 4.8.0   — Webcam and video
face-recognition ≥ 1.3.0   — Face detection and recognition
numpy            ≥ 1.24.0  — Array operations
pandas           ≥ 2.0.0   — Data handling for reports
openpyxl         ≥ 3.1.0   — Excel export
reportlab        ≥ 4.0.0   — PDF generation
```

---

*Built with Python · CustomTkinter · OpenCV · face_recognition*
