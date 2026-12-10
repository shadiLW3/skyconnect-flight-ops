import sys

from app import create_app, db
from app.security import QuietRequestHandler

if __name__ == "__main__":
    try:
        app = create_app()
    except db.SchemaMismatch as problem:
        sys.exit(str(problem))
    app.run(host="127.0.0.1", port=8000, debug=False, request_handler=QuietRequestHandler)
