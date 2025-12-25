import sys
import os

# Add Bot directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'Bot'))

# Import and run the bot
from Bot.main import main
import asyncio

if __name__ == "__main__":
    asyncio.run(main())
