import easyocr
import re
import cv2
import time
import sqlite3
from datetime import datetime

# -------------------------------
# ✅ Authorized Bus List
# -------------------------------
authorized_buses = [
    "HR67A9100",
    "TN10AB1234",
    "KA05MN4321"
]

# -------------------------------
# ✅ Database Setup
# -------------------------------
conn = sqlite3.connect("bus_database.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS bus_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bus_number TEXT,
    status TEXT,
    entry_time TEXT,
    exit_time TEXT
)
""")
conn.commit()

# -------------------------------
# ✅ EasyOCR Setup
# -------------------------------
reader = easyocr.Reader(['en'])
pattern = r'[A-Z]{2}[0-9]{1,2}[A-Z]{1,2}[0-9]{4}'

# -------------------------------
# ✅ Camera Setup
# -------------------------------
cap = cv2.VideoCapture(0)

last_detected_time = 0
cooldown = 5   # seconds

while True:
    ret, frame = cap.read()
    if not ret:
        break

    results = reader.readtext(frame)

    for (bbox, text, prob) in results:

        # 🔎 Ignore low confidence detection
        if prob < 0.3:
            continue

        text = text.upper()
        cleaned_text = text.replace(" ", "")

        match = re.search(pattern, cleaned_text)

        if match and time.time() - last_detected_time > cooldown:

            bus_number = match.group()
            last_detected_time = time.time()

            top_left = tuple(map(int, bbox[0]))
            bottom_right = tuple(map(int, bbox[2]))

            # -------------------------------
            # ✅ Check if bus already inside
            # -------------------------------
            cursor.execute("""
            SELECT * FROM bus_logs 
            WHERE bus_number = ? AND exit_time IS NULL
            """, (bus_number,))
            record = cursor.fetchone()

            # -------------------------------
            # 🟢 ENTRY
            # -------------------------------
            if record is None:

                entry_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                status = "AUTHORIZED" if bus_number in authorized_buses else "UNAUTHORIZED"

                cursor.execute("""
                INSERT INTO bus_logs (bus_number, status, entry_time, exit_time)
                VALUES (?, ?, ?, NULL)
                """, (bus_number, status, entry_time))
                conn.commit()

                print(f"{status} ENTRY: {bus_number} at {entry_time}")

                # Draw Box
                color = (0, 255, 0) if status == "AUTHORIZED" else (0, 0, 255)
                label = f"{status} ENTRY"

                cv2.rectangle(frame, top_left, bottom_right, color, 2)
                cv2.putText(frame, label,
                            (top_left[0], top_left[1] - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)

            # -------------------------------
            # 🔵 EXIT
            # -------------------------------
            else:

                exit_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                cursor.execute("""
                UPDATE bus_logs
                SET exit_time = ?
                WHERE bus_number = ? AND exit_time IS NULL
                """, (exit_time, bus_number))
                conn.commit()

                print(f"EXIT: {bus_number} at {exit_time}")
                cv2.rectangle(frame, top_left, bottom_right, (255, 0, 0), 2)
                cv2.putText(frame, "EXIT",
                            (top_left[0], top_left[1] - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 0), 2)

    cv2.imshow("AI Bus Monitoring System", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
conn.close()