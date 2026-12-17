"""Application runner for SEI-SDIS (development & Windows production server)."""
from __future__ import annotations

import os
from waitress import serve

from sei_sdis import create_app

app = create_app()

if __name__ == "__main__":
    host = app.config.get("HOST", "127.0.0.1")
    port = int(app.config.get("PORT", 5000))
    debug = os.environ.get("FLASK_ENV", "production").lower() == "development"
    if debug:
        app.run(host=host, port=port, debug=True)
    else:
        print(f"Starting SEI-SDIS production server at http://{host}:{port}")
        serve(app, host=host, port=port, threads=8)
