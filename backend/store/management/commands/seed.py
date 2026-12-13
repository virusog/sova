from django.core.management.base import BaseCommand
from store.models import BotSettings, BotText
TEXTS = {
'greeting':('Привет! Я помогу подобрать украшения под твои предпочтения. Перед началом ознакомься с документами ниже. Нажимая «Принимаю», ты даёшь согласие на обработку данных.','Новому пользователю перед согласием.'),
'privacy_policy':('Политика конфиденциальности','Ссылка на политику.'),
'personal_data_consent':('Согласие на обработку персональных данных','Ссылка на согласие.'),
'accept_reminder':('Чтобы продолжить, отправь /start и нажми «Принимаю».','Сообщение до согласия.'),
'selection_explanation':('Я буду показывать стили, интерьеры, цвета и текстуры. Отмечай, что нравится: по этим ответам подберём украшения.','После согласия.'),
'selection_options':('Как будем подбирать украшения?','Повторный /start.'),
'free_request_stub':('Открой приложение и опиши украшение своими словами.','Описание доступно в нашем приложении, у исходного бота — заглушка.'),
'error':('Не получилось ответить. Попробуй ещё раз или напиши менеджеру.','Ошибка бота.'),
'accept_button':('Принимаю','Под документами.'),
'know_what_i_want_button':('Я знаю, чего хочу','Открывает приложение с mode=query.'),
'go_to_selection_button':('Перейти к подбору украшений','Открывает Mini App с mode=swipe.'),
'write_to_manager_button':('Написать менеджеру','Ссылка на менеджера.')}
class Command(BaseCommand):
    def handle(self,*args,**kwargs):
        BotSettings.objects.get_or_create(pk=1)
        for key,(text,usage) in TEXTS.items():
            BotText.objects.get_or_create(key=key,defaults={'text':text,'usage':usage,'kind':'кнопка' if key.endswith('button') else 'сообщение'})
        self.stdout.write('12 текстов готовы; существующие правки сохранены.')
