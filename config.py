import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    TELEGRAM_TOKEN = os.getenv('TELEGRAM_TOKEN')
    ADMIN_IDS = list(map(int, os.getenv('ADMIN_IDS', '').split(','))) if os.getenv('ADMIN_IDS') else []
    DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///price_alerts.db')
    
    @classmethod
    def is_admin(cls, user_id: int) -> bool:
        return user_id in cls.ADMIN_IDS
    
    @classmethod
    def debug_admins(cls):
        """Вспомогательная функция для отладки"""
        return f"Текущие администраторы: {cls.ADMIN_IDS}"

# Добавим отладочный вывод
if __name__ == "__main__":
    print(Config.debug_admins())