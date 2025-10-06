from flask import Flask, request, jsonify, render_template, redirect
from flask_cors import CORS
import sqlite3
import datetime
import pytz # Thư viện để xử lý múi giờ
import traceback

app = Flask(__name__)
CORS(app) # Kích hoạt CORS cho phép truy cập từ các origin khác nhau

DATABASE = 'database.db'
# Định nghĩa múi giờ của server (nơi SQLite đang ghi CURRENT_TIMESTAMP)
# Giả sử server của bạn (máy Mac) đang ở múi giờ Asia/Ho_Chi_Minh (GMT+7)
SERVER_TIMEZONE_STR = 'Asia/Ho_Chi_Minh' 
try:
    SERVER_TIMEZONE = pytz.timezone(SERVER_TIMEZONE_STR)
except pytz.exceptions.UnknownTimeZoneError:
    print(f"!!! LOI: Khong tim thay múi giờ '{SERVER_TIMEZONE_STR}'. Su dung UTC lam mac dinh.")
    SERVER_TIMEZONE = pytz.utc


def create_table_if_not_exists():
    conn = None
    try:
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS locations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT DEFAULT 'SmartCane01',
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                timestamp_server DATETIME DEFAULT CURRENT_TIMESTAMP 
            )
        ''')
        conn.commit()
        print("Table 'locations' checked/created successfully.")
    except Exception as e:
        print(f"Error creating table 'locations': {e}")
        print(traceback.format_exc())
    finally:
        if conn:
            conn.close()

create_table_if_not_exists()

@app.route('/save_location', methods=['GET', 'POST'])
def save_location():
    conn = None
    try:
        if request.method == 'POST':
            data = request.get_json()
            if not data:
                return jsonify({"status": "error", "message": "Invalid JSON"}), 400
            latitude = data.get('latitude')
            longitude = data.get('longitude')
            device_id = data.get('deviceId', 'SmartCane01')
        else: # GET request
            latitude = request.args.get('latitude', type=float)
            longitude = request.args.get('longitude', type=float)
            device_id = request.args.get('deviceId', default='SmartCane01', type=str)

        if latitude is None or longitude is None:
            print("Error in /save_location: Missing latitude or longitude parameters.")
            return jsonify({"status": "error", "message": "Missing latitude or longitude"}), 400

        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        # SQLite sẽ tự động dùng CURRENT_TIMESTAMP (giờ địa phương của server)
        cursor.execute(
            "INSERT INTO locations (device_id, latitude, longitude) VALUES (?, ?, ?)",
            (device_id, latitude, longitude)
        )
        conn.commit()
        print(f"Data saved: Device={device_id}, Lat={latitude}, Lon={longitude}")
        return jsonify({"status": "success", "message": "Location saved"}), 200
    except Exception as e:
        print(f"!!! Error in /save_location route: {e}")
        print(traceback.format_exc())
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        if conn:
            conn.close()

@app.route('/api/get_latest_location', methods=['GET'])
def get_latest_location_api():
    conn = None
    try:
        device_id = request.args.get('deviceId', default='SmartCane01', type=str)
        conn = sqlite3.connect(DATABASE)
        conn.row_factory = sqlite3.Row 
        cursor = conn.cursor()
        
        # Lấy timestamp_server dưới dạng chuỗi nguyên bản từ DB
        cursor.execute(
            "SELECT latitude, longitude, timestamp_server " 
            "FROM locations WHERE device_id = ? ORDER BY id DESC LIMIT 1",
            (device_id,)
        )
        location_row_sqlite = cursor.fetchone()
        
        if location_row_sqlite:
            db_timestamp_str = location_row_sqlite['timestamp_server'] # This is UTC time from DB, e.g. "2025-10-01 04:30:05"
            
            # Parse the naive datetime string from the database
            naive_dt = datetime.datetime.strptime(db_timestamp_str, '%Y-%m-%d %H:%M:%S')
            
            # CORRECT WAY: Assume the time from DB is UTC, make it aware, then convert to local time
            # 1. Make the naive datetime aware, specifying that it's in UTC
            utc_dt_aware = pytz.utc.localize(naive_dt)
            
            # 2. Convert the UTC-aware datetime to the server's local timezone for display
            local_dt_aware = utc_dt_aware.astimezone(SERVER_TIMEZONE)

            # Format for API response
            utc_iso_string = utc_dt_aware.strftime('%Y-%m-%dT%H:%M:%SZ')

            data_to_return = {
                "latitude": location_row_sqlite['latitude'],
                "longitude": location_row_sqlite['longitude'],
                "timestamp_server": utc_iso_string, # Keep sending standard UTC string
                "date_local": local_dt_aware.strftime('%d/%m/%Y'),
                "time_local": local_dt_aware.strftime('%H:%M:%S')
            }
            print(f"API /api/get_latest_location returning data: {data_to_return}")
            return jsonify(data_to_return)
        else:
            print(f"API /api/get_latest_location: No data found for device_id: {device_id}")
            return jsonify(None)
    except Exception as e:
        print(f"!!! Error in /api/get_latest_location route: {e}")
        print(traceback.format_exc())
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        if conn:
            conn.close()

@app.route('/')
def home():
    """Root route that redirects to the map page"""
    print(f"--- Request received for root route (/) ---")
    return redirect('/map')

@app.route('/map')
def map_page():
    print(f"--- Request received for /map route ---")
    try:
        return render_template('map_display.html', device_id='SmartCane01')
    except Exception as e:
        print(f"!!! CRITICAL ERROR rendering template for /map: {e}")
        print(traceback.format_exc())
        return "<h1>Server Error</h1><p>Sorry, there was an error rendering this page. Please check server logs for more details.</p>", 500

if __name__ == '__main__':
    print(f"Starting Flask server on host 0.0.0.0, port 8080...")
    print(f"Server timezone configured as: {SERVER_TIMEZONE_STR}")
    app.run(host='0.0.0.0', port=8080, debug=True)

#   source venv/bin/activate

