import cv2
import time
import serial

# ----------- Settings -----------
SCALE_FACTOR = 1.1
MIN_NEIGHBORS = 3
MIN_FACE_SIZE = (30, 30)
FRAME_WIDTH = 640
FRAME_HEIGHT = 480

MOVEMENT_THRESHOLD = 10  # px
LEFT_ROTATION = -25
RIGHT_ROTATION = 25
BAUD_RATE = 9600
COMMAND_COOLDOWN = 0.3  # seconds

# ----------- Load Haar Cascade -----------
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

# ----------- Arduino Serial (COM10) -----------
def init_serial():
    port = "COM11"  # Fixed COM port
    try:
        ser = serial.Serial(port, BAUD_RATE, timeout=1)
        time.sleep(3)  # Allow Arduino reset
        ser.reset_input_buffer()
        print(f"[INFO] Connected to Arduino on {port}")
        return ser
    except Exception as e:
        print(f"[ERROR] Could not open {port}: {e}")
        print("[WARNING] Running in simulation mode (no serial connection).")
        return None

def send_rotation(ser, angle):
    """Send rotation command to Arduino"""
    if ser is None:
        print(f"[SIMULATION] rotate {angle}°")
        return
    try:
        command = f"rotate {angle}\n"
        ser.write(command.encode('utf-8'))
        ser.flush()
        print(f"[SENT] {command.strip()}")
    except Exception as e:
        print(f"[ERROR] Failed to send: {e}")

# ----------- Initialize Camera -----------
cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)

arduino = init_serial()
prev_center = None
last_command = "Center"
last_command_time = 0

print("[INFO] Starting Face Direction Tracker...")
print("[INFO] Press 'q' to quit")

while True:
    ret, frame = cap.read()
    if not ret:
        print("[ERROR] Cannot capture frame.")
        break

    frame = cv2.flip(frame, 1)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)

    faces = face_cascade.detectMultiScale(
        gray, scaleFactor=SCALE_FACTOR,
        minNeighbors=MIN_NEIGHBORS,
        minSize=MIN_FACE_SIZE,
        flags=cv2.CASCADE_SCALE_IMAGE
    )

    motor_command = "Center"
    rotation_angle = 0
    movement_direction = "None"

    if len(faces) > 0:
        face = max(faces, key=lambda rect: rect[2]*rect[3])
        x, y, w, h = face
        cx, cy = x + w // 2, y + h // 2
        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
        cv2.circle(frame, (cx, cy), 5, (255, 0, 0), -1)

        if prev_center:
            dx = cx - prev_center[0]
            if abs(dx) > MOVEMENT_THRESHOLD:
                if dx > 0:
                    motor_command = "Right"
                    rotation_angle = RIGHT_ROTATION
                    movement_direction = f"Right ({int(dx)}px)"
                else:
                    motor_command = "Left"
                    rotation_angle = LEFT_ROTATION
                    movement_direction = f"Left ({int(abs(dx))}px)"
            else:
                movement_direction = "Stationary"

        prev_center = (cx, cy)

        current_time = time.time()
        if motor_command != last_command or (current_time - last_command_time) > COMMAND_COOLDOWN:
            if rotation_angle != 0:
                send_rotation(arduino, rotation_angle)
            last_command = motor_command
            last_command_time = current_time

        cv2.putText(frame, f"Motor: {motor_command} ({rotation_angle}°)", (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.putText(frame, f"Movement: {movement_direction}", (20, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (100, 255, 255), 2)
    else:
        prev_center = None
        cv2.putText(frame, "No Face Detected", (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)

    fps = 1.0 / max(time.time() - last_command_time, 0.001)
    cv2.putText(frame, f"FPS: {fps:.1f}", (FRAME_WIDTH - 120, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

    status_color = (0, 255, 0) if arduino else (0, 0, 255)
    status_text = "Connected" if arduino else "Simulation"
    cv2.putText(frame, status_text, (FRAME_WIDTH - 150, 60),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, status_color, 2)

    cv2.imshow("Face Direction Tracker", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        print("[INFO] Exiting...")
        break

cap.release()
cv2.destroyAllWindows()
if arduino:
    arduino.close()
    print("[INFO] Serial connection closed")
