import logging
from telegram.ext import (
    Application, CommandHandler, MessageHandler, filters,
    ConversationHandler, CallbackQueryHandler, JobQueue
)

from config import Config
from database import init_db
from handlers import (
    start, view_alerts, delete_alert,
    go_back, cancel_conversation, position_start, range_start,
    ticker_received, entry_received, tp_received, sl_received,
    range_start_received, range_end_received, comment_received,
    skip_comment
)
from handlers.conversation_handlers import (
    TICKER, ENTRY, TAKE_PROFIT, STOP_LOSS, COMMENT,
    RANGE_START, RANGE_END
)
from handlers.admin_handlers import (
    ADMIN_PANEL, SET_RELAY_USER, SET_RELAY_CHANNEL, MANAGE_ADMINS, CONFIRM_DISABLE_RELAY,
    set_relay_user, set_relay_channel,
    manage_admins_process, admin_back,
    admin_back_text, admin_panel, admin_callback_handler,
    handle_admin_command  # Новый импорт
)
from monitoring import monitor_prices

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

def main() -> None:
    """Запуск бота"""
    # Инициализация базы данных
    init_db()
    
    # Создание приложения
    application = Application.builder().token(Config.TELEGRAM_TOKEN).build()
    
    # Обработчик для создания уведомлений
    conv_handler = ConversationHandler(
        entry_points=[
            MessageHandler(filters.Text(["Позиция"]), position_start),
            MessageHandler(filters.Text(["Диапазон"]), range_start)
        ],
        states={
            TICKER: [
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex('^« Назад$') & ~filters.Regex('^✖ Отмена$'), ticker_received),
                MessageHandler(filters.Regex('^« Назад$'), go_back),
                MessageHandler(filters.Regex('^✖ Отмена$'), cancel_conversation)
            ],
            ENTRY: [
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex('^« Назад$') & ~filters.Regex('^✖ Отмена$'), entry_received),
                MessageHandler(filters.Regex('^« Назад$'), go_back),
                MessageHandler(filters.Regex('^✖ Отмена$'), cancel_conversation)
            ],
            TAKE_PROFIT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex('^« Назад$') & ~filters.Regex('^✖ Отмена$'), tp_received),
                MessageHandler(filters.Regex('^« Назад$'), go_back),
                MessageHandler(filters.Regex('^✖ Отмена$'), cancel_conversation)
            ],
            STOP_LOSS: [
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex('^« Назад$') & ~filters.Regex('^✖ Отмена$'), sl_received),
                MessageHandler(filters.Regex('^« Назад$'), go_back),
                MessageHandler(filters.Regex('^✖ Отмена$'), cancel_conversation)
            ],
            COMMENT: [
                MessageHandler(filters.Regex('^/skip$'), skip_comment),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex('^« Назад$') & ~filters.Regex('^✖ Отмена$'), comment_received),
                MessageHandler(filters.Regex('^« Назад$'), go_back),
                MessageHandler(filters.Regex('^✖ Отмена$'), cancel_conversation)
            ],
            RANGE_START: [
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex('^« Назад$') & ~filters.Regex('^✖ Отмена$'), range_start_received),
                MessageHandler(filters.Regex('^« Назад$'), go_back),
                MessageHandler(filters.Regex('^✖ Отмена$'), cancel_conversation)
            ],
            RANGE_END: [
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex('^« Назад$') & ~filters.Regex('^✖ Отмена$'), range_end_received),
                MessageHandler(filters.Regex('^« Назад$'), go_back),
                MessageHandler(filters.Regex('^✖ Отмена$'), cancel_conversation)
            ],
        },
        fallbacks=[
            CommandHandler('cancel', cancel_conversation),
            MessageHandler(filters.Regex('^✖ Отмена$'), cancel_conversation),
            MessageHandler(filters.Regex('^« Назад$'), go_back)
        ],
    )
    
    # Админский ConversationHandler (без per_message=True)
    admin_conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler('admin', admin_panel),
            CallbackQueryHandler(admin_callback_handler, pattern='^admin_'),
            CallbackQueryHandler(admin_callback_handler, pattern='^relay_user_'),
            CallbackQueryHandler(admin_callback_handler, pattern='^change_relay_channel$'),
            CallbackQueryHandler(admin_callback_handler, pattern='^disable_relay$'),
            CallbackQueryHandler(admin_callback_handler, pattern='^confirm_disable$')
        ],
        states={
            ADMIN_PANEL: [
                CallbackQueryHandler(admin_callback_handler, pattern='^admin_'),
                CallbackQueryHandler(admin_callback_handler, pattern='^relay_user_'),
                CallbackQueryHandler(admin_callback_handler, pattern='^change_relay_channel$'),
                CallbackQueryHandler(admin_callback_handler, pattern='^disable_relay$'),
                CallbackQueryHandler(admin_callback_handler, pattern='^confirm_disable$'),
                MessageHandler(filters.Regex('^« Назад$'), admin_back_text)
            ],
            SET_RELAY_USER: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, set_relay_user),
                MessageHandler(filters.Regex('^« Назад$'), admin_back_text),
                CallbackQueryHandler(admin_back, pattern='^admin_back$')
            ],
            SET_RELAY_CHANNEL: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, set_relay_channel),
                MessageHandler(filters.Regex('^« Назад$'), admin_back_text),
                CallbackQueryHandler(admin_back, pattern='^admin_back$')
            ],
            MANAGE_ADMINS: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, manage_admins_process),
                MessageHandler(filters.Regex('^« Назад$'), admin_back_text),
                CallbackQueryHandler(admin_back, pattern='^admin_back$')
            ],
            CONFIRM_DISABLE_RELAY: [
                CallbackQueryHandler(admin_callback_handler, pattern='^confirm_disable$'),
                MessageHandler(filters.Regex('^« Назад$'), admin_back_text),
                CallbackQueryHandler(admin_back, pattern='^admin_back$')
            ]
        },
        fallbacks=[
            MessageHandler(filters.Regex('^« Назад$'), admin_back_text),
            CallbackQueryHandler(admin_back, pattern='^admin_back$'),
            CommandHandler('cancel', cancel_conversation)
        ],
        map_to_parent={
            ConversationHandler.END: ConversationHandler.END
        }
    )
    
    # Добавляем обработчики
    application.add_handler(CommandHandler("start", start))
    application.add_handler(conv_handler)
    application.add_handler(MessageHandler(filters.Text(["Мои уведомления"]), view_alerts))
    application.add_handler(CallbackQueryHandler(delete_alert, pattern='^delete_'))
    
    # Добавляем обработчик команды /admin как отдельный CommandHandler
    application.add_handler(CommandHandler("admin", handle_admin_command))
    
    # Админские обработчики
    application.add_handler(admin_conv_handler)
    
    # Запускаем фоновую задачу
    application.job_queue.run_repeating(
        monitor_prices, 
        interval=5,  # интервал в секундах
        first=1,     # первая проверка через 1 секунду после запуска
        name='price_monitor'
    )
    
    # Запуск бота
    print("Бот запущен. Нажмите Ctrl+C для остановки.")
    application.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()