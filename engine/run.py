from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / '.env')

from app import create_app
from app.extensions import socketio

app = create_app()

if __name__ == '__main__':
    # Development server only. Production deployment is a later stage.
    socketio.run(app, host='0.0.0.0', port=5000,
                 debug=False, allow_unsafe_werkzeug=True)
