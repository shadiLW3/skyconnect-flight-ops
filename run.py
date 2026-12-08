"""Start the SkyConnect prototype:  python run.py"""
from app import create_app

app = create_app()

if __name__ == "__main__":
    # Local only. Port 8000 because macOS uses 5000 for AirPlay Receiver.
    app.run(host="127.0.0.1", port=8000, debug=False)
