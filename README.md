# NY Retro · установка для DeepSeek

Серверная HTML-презентация с пультом, QR, прямым показом ответов и голосованиями. Один процесс Python обслуживает экран и телефоны. Статический хостинг не подойдёт.

## Что потребуется

Ubuntu 22.04 или 24.04, Python 3.10+, systemd, свободный локальный порт 8080, отдельный поддомен с DNS на сервер. Участники должны иметь доступ к этому домену. Код приложения открыт. Материалы встречи зашифрованы. Отдельно получите у организатора файл nyretro.key и скопируйте на сервер в /root/nyretro.key. Не выводите ключ в чат или логи. Не добавляйте его в Git. Все команды ниже выполняются от root в Bash.

Если на хосте уже есть другой прокси, исключите nginx, certbot и python3-certbot-nginx из команды установки ниже.
## 1. Установить приложение

Для первой установки замените retro.example.org на фактическое имя хоста. Не перезаписывайте другие виртуальные хосты и уже занятые каталоги.

```bash
DOMAIN=retro.example.org
umask 022
apt-get update
apt-get install -y git python3-venv gnupg nginx certbot python3-certbot-nginx openssl
chmod 600 /root/nyretro.key
id nyretro >/dev/null 2>&1 || useradd --system --user-group --no-create-home --shell /usr/sbin/nologin nyretro
git clone https://github.com/ker4anin-arch/nyretro.git /opt/nyretro
cd /opt/nyretro
bash prepare.sh /root/nyretro.key
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
chgrp -R nyretro runtime
chmod -R u=rwX,g=rX,o= runtime
chmod 755 /opt/nyretro
umask 077
if [ ! -e /etc/nyretro.env ]; then
  printf 'PUBLIC_URL=https://%s\nADMIN_PIN=%s\nBIND=127.0.0.1\nSTATE=/var/lib/nyretro/session.json\n' "$DOMAIN" "$(openssl rand -hex 8)" > /etc/nyretro.env
fi
umask 022
install -m 644 nyretro.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now nyretro
systemctl status nyretro --no-pager
curl -fsS http://127.0.0.1:8080/screen | grep -q 'name=pin' && echo OK
```

Дождитесь сообщения о проверке 43 сцен и 35 медиафайлов. Если скрипт завершился ошибкой, остановитесь и устраните её. Для диагностики используйте `journalctl -u nyretro -n 50 --no-pager`. Если сервер уже использует другой reverse proxy, пропустите установку nginx и certbot и настройте аналогичный маршрут через действующий прокси.

## 2. Подключить HTTPS

Проверьте DNS, доступность портов 80 и 443 и переменную DOMAIN в этой же оболочке. При существующей конфигурации домена добавьте только проксирование к приложению. Не открывайте порт 8080 наружу.

```bash
cat > /etc/nginx/sites-available/nyretro <<NGINX
server {
    listen 80;
    server_name ${DOMAIN};
    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host \$host;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_set_header X-Real-IP \$remote_addr;
        access_log off;
    }
}
NGINX
ln -s /etc/nginx/sites-available/nyretro /etc/nginx/sites-enabled/nyretro
nginx -t && systemctl reload nginx
certbot --nginx --redirect -d "$DOMAIN"
curl -fsS "https://$DOMAIN/screen" | grep -q 'name=pin' && echo OK
```

Обслуживайте только приложение через прокси. Запрещено раздавать каталог проекта как статику. PUBLIC_URL должен совпадать с HTTPS-адресом без завершающего слеша, иначе QR будет вести не туда. После изменения файла окружения выполните `systemctl restart nyretro`. Пароль ведущего находится в ADMIN_PIN в /etc/nyretro.env. Передайте его организатору приватно.

## 3. Проверка перед встречей

1. На ноутбуке откройте /screen. Введите код и нажмите «Включить звук и открыть заставку». F включает полный экран. На телефоне ведущего войдите в /admin.
2. Нажмите «Старт» один раз. После первого видео откроется книга. Остальные мемы стартуют автоматически. В пульте есть повтор и пропуск.
3. На сцене 8 отсканируйте QR другим телефоном и введите имя. На сцене 10 отправьте фичу, убедитесь, что она сразу появилась на экране. На сцене 11 проголосуйте и проверьте результат на сцене 12.
Все новые ответы публикуются автоматически. Ведущий может скрыть сообщение и вернуть его на экран. При первом обновлении старые предложения фич попадут в голосование, включая ранее скрытые. Другие скрытые сообщения останутся скрытыми. Для анонимных вопросов учитывается число сообщений без идентификации авторов.

4. На пульте выгрузите итоги. JSON содержит скрытые ответы, не распространяйте его целиком. Подробные инструкции ведущего находятся в runtime/README.md.
5. Внизу /admin нажмите «Начать заново». Проверьте предупреждение и подтвердите «Сохранить архив и начать заново». Отмена ничего не меняет. Сервер сначала сохраняет полную копию данных в /var/lib/nyretro/archives/ рядом с файлом состояния. Если запись завершится ошибкой, сброс отменится. Архив содержит и скрытые ответы, не публикуйте его.
6. Экран вернётся к заставке. Участники, ответы, голоса и закрытые опросы сбросятся. Участникам нужно снова отсканировать QR на восьмой сцене. Код ведущего сохраняется. QR формируется на сервере из PUBLIC_URL и /join?key= с новым ключом. Укажите адрес, доступный с телефонов, включая внешний порт, если он нестандартный.

### Обновление работающей установки без повторной расшифровки

Если использована структура из этой инструкции, выполните от root до встречи. Перезапуск обновит ссылку для входа. Ответы останутся до явного сброса. Если локально меняли файлы приложения, сначала сравните изменения.

```bash
set -e
cd /opt/nyretro
git pull --ff-only
install -o root -g nyretro -m 640 server.py screen.html phone.html runtime/
systemctl restart nyretro
systemctl is-active nyretro
```

Перезагрузите экран и пульт. При нестандартной установке сначала проверьте WorkingDirectory через systemctl cat nyretro. Сохраните имеющиеся настройки прокси, порта, PUBLIC_URL и STATE.

После мероприятия остановите сервис, если постоянный доступ не нужен. При обновлении сохраните /etc/nyretro.env и /var/lib/nyretro. Обновите репозиторий через git pull --ff-only, повторите подготовку runtime, права и установку зависимостей, затем перезапустите сервис. Не меняйте порядок слайдов внутри активной сессии.
