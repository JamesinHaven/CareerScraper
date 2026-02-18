import sys
import asyncio
import uvicorn

if __name__ == "__main__":
    # Force ProactorEventLoopPolicy on Windows for Playwright subprocess support
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    
    # Run Uvicorn without reload to avoid subprocess loop policy issues on Windows
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=False)
