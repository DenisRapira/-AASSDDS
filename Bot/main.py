import asyncio
from common import bot
from dispatcher import dp
import user
import admin

async def main():
    # Передаём bot в start_polling
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
