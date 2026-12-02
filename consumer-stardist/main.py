import sys
from pathlib import Path

from settings import settings

_installed = Path(settings.plugins_installed_dir)
_installed.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(_installed))

import asyncio
import contextlib
import logging
import logging.handlers
from contextlib import asynccontextmanager

from fastapi import FastAPI

from consumer import start_consumer
from model_loader import load_model_async
import model_loader

# create logs directory if it doesn't exist
Path("logs").mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),                        # ← console (what you have now)
        logging.handlers.RotatingFileHandler(
            filename="logs/consumer-stardist.log",
            maxBytes=5 * 1024 * 1024,                  # 5 MB per file
            backupCount=3,                              # keep 3 rotated files
            encoding="utf-8",
        )
    ]
)

logger = logging.getLogger(__name__)

async def _run_consumer_forever() -> None:
    while True:
        try:
            await start_consumer()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.error("Consumer loop exited unexpectedly: %s — retrying in 5s", e)
            await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.info("Starting consumer-stardist")
    load_model_async()
    consumer_task = asyncio.create_task(_run_consumer_forever())
    app.state.consumer_task = consumer_task
    logger.info("Lifespan yield reached")
    yield
    consumer_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await consumer_task
    logger.info("Stopping consumer-stardist")

app = FastAPI(lifespan=lifespan)

@app.get("/health")
async def health():
    return {
        "status": "up",
        "model_ready": model_loader.model_ready
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=False)




