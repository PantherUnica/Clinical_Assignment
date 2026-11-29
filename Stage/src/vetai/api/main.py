"""Entry point for `uvicorn vetai.api.main:app` and `python -m vetai.api.main`."""

from __future__ import annotations

import uvicorn

from vetai.api.app import create_app
from vetai.config import get_settings
from vetai.logs import configure

settings = get_settings()
configure(settings.log_level)
app = create_app(settings)


def run() -> None:
    # Host comes from settings, which only accept loopback addresses until login exists.
    uvicorn.run(app, host=settings.api_host, port=settings.api_port, log_config=None)


if __name__ == "__main__":
    run()
