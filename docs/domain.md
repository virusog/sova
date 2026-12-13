# Домен 143.su

2026-12-13: по просьбе Татьяны подключён custom domain `143.su` в GitHub Pages.
GitHub создал CNAME в main (f2726f9). Публикация остаётся бесплатной демоверсией;
backend и персональные данные не размещены.

В REG.RU Татьяна выбрала ns1.reg.ru/ns2.reg.ru и четыре A-записи @:
185.199.108.153, 185.199.109.153, 185.199.110.153, 185.199.111.153.
Авторитетный ns1.reg.ru подтверждает все четыре адреса. Публичный резолвер пока
возвращает прежние Cloudflare NS. HTTP с принудительным разрешением на GitHub
возвращает приложение (200); обычный HTTPS ещё не подтверждён.

Остаётся заменить старую A www 95.163.244.138 на CNAME www virusog.github.io
(без https и /sova). После распространения DNS проверить сертификат и включить
https_enforced через Pages API. Не менять адрес Mini App до проверки HTTPS.
Прежняя ссылка GitHub Pages после назначения домена может перенаправлять на
143.su, поэтому в переходный период доступность приложения ограничена.

Проверки: 41 Django-тест и 3 теста Telegram-оболочки проходят.

Документация: https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site
