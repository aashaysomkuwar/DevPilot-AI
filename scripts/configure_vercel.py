"""Generate a same-origin streaming proxy configuration for a specific Render service."""

import json
import re
import sys
from pathlib import Path


def config(origin):
    origin = origin.rstrip("/")
    if not re.fullmatch(r"https://[a-z0-9-]+\.(onrender\.com|up\.railway\.app)", origin):
        raise ValueError("Expected the HTTPS origin of your Render or Railway service")
    return {
        "framework": "vite",
        "buildCommand": "npm run build",
        "outputDirectory": "dist",
        "rewrites": [{"source": "/api/:path*", "destination": origin + "/api/:path*"}],
        "headers": [
            {
                "source": "/(.*)",
                "headers": [
                    {"key": "X-Frame-Options", "value": "DENY"},
                    {"key": "X-Content-Type-Options", "value": "nosniff"},
                    {"key": "Referrer-Policy", "value": "no-referrer"},
                ],
            }
        ],
    }


if __name__ == "__main__":
    dest = Path(__file__).resolve().parents[1] / "frontend" / "vercel.json"
    dest.write_text(json.dumps(config(sys.argv[1]), indent=2) + "\n", encoding="utf8")
    print("Prepared", dest.name)
